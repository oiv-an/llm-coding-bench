import copy
import json
import os


def _valid_key(key):
    if not isinstance(key, str) or key == "":
        raise ValueError("invalid key")


def _valid_value(value):
    # returns deep copy if valid else raise TypeError
    def check(v):
        if v is None or isinstance(v, bool) or isinstance(v, (int, float, str)):
            return True
        if isinstance(v, list):
            for x in v:
                check(x)
            return True
        if isinstance(v, dict):
            for k, val in v.items():
                if not isinstance(k, str):
                    raise TypeError("bad key")
                check(val)
            return True
        raise TypeError("bad value")
    try:
        check(value)
    except TypeError:
        raise
    # ensure json serializable
    try:
        json.dumps(value, ensure_ascii=False)
    except Exception:
        raise TypeError("not json")
    return copy.deepcopy(value)


class KVStore:
    def __init__(self, directory):
        self._dir = directory
        os.makedirs(directory, exist_ok=True)
        self._wal_path = os.path.join(directory, "wal.log")
        self._state = {}
        self._txns = []  # each is dict of changes: key-> ("set", value) or ("del",)
        self._closed = False
        # recover
        self._recover()

    def _recover(self):
        self._state = {}
        if not os.path.exists(self._wal_path):
            return
        with open(self._wal_path, "rb") as f:
            data = f.read()
        # parse complete lines (JSON objects separated by newline)
        # Try parse records; discard trailing partial
        buf = data
        # split into lines; only full lines
        # We'll find record boundaries by newline
        lines = buf.split(b"\n")
        # last element may be partial; ignore
        records = []
        for line in lines[:-1]:
            line = line.strip()
            if line == b"":
                continue
            try:
                rec = json.loads(line.decode("utf-8"))
            except Exception:
                continue  # skip bad/corrupt
            records.append(rec)
        # Also try a final partial? No, discard incomplete line.
        # But snapshot may be huge multi-line? We store one record per line (compact JSON), so fine.
        # Replay
        for rec in records:
            op = rec.get("op")
            if op == "snapshot":
                self._state = copy.deepcopy(rec.get("data", {}))
            elif op == "set":
                self._state[rec["key"]] = copy.deepcopy(rec["value"])
            elif op == "delete":
                self._state.pop(rec["key"], None)
            elif op == "txn":
                # atomic batch
                for c in rec.get("changes", []):
                    cop = c.get("op")
                    if cop == "set":
                        self._state[c["key"]] = copy.deepcopy(c["value"])
                    elif cop == "delete":
                        self._state.pop(c["key"], None)
            # unknown ignore

    def _check_open(self):
        if self._closed:
            raise RuntimeError("closed")

    def _current_view(self):
        # merge base + txns outer->inner
        # build dict copy of state then apply txn changes
        view = dict(self._state)
        for txn in self._txns:
            for key, op in txn.items():
                if op[0] == "set":
                    view[key] = op[1]
                elif op[0] == "del":
                    view.pop(key, None)
        return view

    def get(self, key, default=None):
        self._check_open()
        _valid_key(key)
        view = self._current_view()
        if key in view:
            return copy.deepcopy(view[key])
        return copy.deepcopy(default)

    def set(self, key, value):
        self._check_open()
        _valid_key(key)
        v = _valid_value(value)
        if self._txns:
            self._txns[-1][key] = ("set", v)
            return
        # persistent
        self._state[key] = v
        self._append_wal({"op": "set", "key": key, "value": v})
        self._fsync_wal()

    def delete(self, key):
        self._check_open()
        _valid_key(key)
        if self._txns:
            self._txns[-1][key] = ("del",)
            # return? spec maybe reflects current; but tx not persisted. Return whether existed in view
            view = self._current_view()
            return key in view
        existed = key in self._state
        self._state.pop(key, None)
        self._append_wal({"op": "delete", "key": key})
        self._fsync_wal()
        return existed

    def keys(self, prefix=""):
        self._check_open()
        view = self._current_view()
        res = [k for k in view.keys() if k.startswith(prefix)]
        res.sort()
        return res

    def begin(self):
        self._check_open()
        self._txns.append({})

    def commit(self):
        self._check_open()
        if not self._txns:
            raise RuntimeError("no txn")
        txn = self._txns.pop()
        if self._txns:
            # merge into parent
            parent = self._txns[-1]
            for key, op in txn.items():
                parent[key] = op
            return
        # external commit: apply to state and persist atomically
        # collect changes
        changes = []
        for key, op in txn.items():
            if op[0] == "set":
                self._state[key] = op[1]
                changes.append({"op": "set", "key": key, "value": op[1]})
            elif op[0] == "del":
                self._state.pop(key, None)
                changes.append({"op": "delete", "key": key})
        # persist as one txn record
        rec = {"op": "txn", "changes": changes}
        self._append_wal(rec)
        self._fsync_wal()

    def rollback(self):
        self._check_open()
        if not self._txns:
            raise RuntimeError("no txn")
        self._txns.pop()

    def compact(self):
        self._check_open()
        if self._txns:
            raise RuntimeError("in txn")
        # atomic snapshot
        tmp = self._wal_path + ".tmp"
        snapshot_rec = {"op": "snapshot", "data": self._state}
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(snapshot_rec, ensure_ascii=False, separators=(",", ":")) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self._wal_path)
        # no need fsync dir maybe
        self._recover()  # state same

    def close(self):
        if self._closed:
            return
        if self._txns:
            # rollback all
            self._txns = []
        self._closed = True

    def _append_wal(self, rec):
        # append one JSON record + newline
        with open(self._wal_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
            f.flush()

    def _fsync_wal(self):
        # reopen? we already flushed; fsync fd
        # Need fsync the file. Reopen in append mode to fsync? Use os.open
        fd = os.open(self._wal_path, os.O_RDWR)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)