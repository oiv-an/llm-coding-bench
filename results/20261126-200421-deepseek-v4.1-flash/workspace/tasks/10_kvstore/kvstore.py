import os
import json
import tempfile


def _encode(rec):
    line = json.dumps(rec, ensure_ascii=False, allow_nan=False) + "\n"
    return line.encode("utf-8")


def _fsync_dir(path):
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _validate_value(value):
    try:
        s = json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError):
        raise TypeError("value is not JSON-serializable")

    def check(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if not isinstance(k, str):
                    raise TypeError("dict keys must be str")
                check(v)
        elif isinstance(o, list):
            for v in o:
                check(v)
        elif o is None or isinstance(o, (bool, int, float, str)):
            return
        else:
            raise TypeError("unsupported value type")

    check(value)
    return json.loads(s)


class KVStore:
    def __init__(self, directory):
        self.dir = directory
        os.makedirs(self.dir, exist_ok=True)
        self.wal_path = os.path.join(self.dir, "wal.log")
        self.db_path = os.path.join(self.dir, "state.db")
        self.closed = False
        self.state = {}
        self.tx_stack = []
        self._load()

    # ---------- persistence ----------

    def _load(self):
        self.state = {}
        if os.path.exists(self.db_path):
            try:
                with open(self.db_path, "r", encoding="utf-8") as f:
                    base = json.load(f)
                if isinstance(base, dict):
                    self.state = base
            except (OSError, ValueError):
                self.state = {}
        if not os.path.exists(self.wal_path):
            return
        with open(self.wal_path, "rb") as f:
            raw = f.read()
        pos = 0
        n = len(raw)
        while pos < n:
            nl = raw.find(b"\n", pos)
            if nl == -1:
                break  # truncated tail: drop
            chunk = raw[pos:nl]
            pos = nl + 1
            try:
                rec = json.loads(chunk.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
                break  # garbage: drop everything from here
            if not isinstance(rec, dict):
                break
            op = rec.get("op")
            if op == "set":
                self.state[rec["key"]] = rec["value"]
            elif op == "delete":
                self.state.pop(rec["key"], None)
            elif op == "commit":
                changes = rec.get("changes")
                if not isinstance(changes, dict):
                    break
                ok = True
                for k, v in changes.items():
                    if not isinstance(v, list) or not v:
                        ok = False
                        break
                    if v[0] == "set":
                        self.state[k] = v[1] if len(v) > 1 else None
                    elif v[0] == "delete":
                        self.state.pop(k, None)
                    else:
                        ok = False
                        break
                if not ok:
                    break
            elif op == "compact":
                st = rec.get("state")
                if not isinstance(st, dict):
                    break
                self.state = dict(st)
            else:
                break

    def _append(self, rec):
        data = _encode(rec)
        with open(self.wal_path, "ab") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())

    # ---------- helpers ----------

    def _check_open(self):
        if self.closed:
            raise RuntimeError("store is closed")

    @staticmethod
    def _check_key(key):
        if not isinstance(key, str) or key == "":
            raise ValueError("key must be a non-empty str")

    def _lookup(self, key):
        """Return (present, value) using base state + transaction layers."""
        if key in self.state:
            present, value = True, self.state[key]
        else:
            present, value = False, None
        for layer in self.tx_stack:
            ch = layer["changes"]
            if key in ch:
                op, v = ch[key]
                if op == "set":
                    present, value = True, v
                else:
                    present, value = False, None
        return present, value

    # ---------- data api ----------

    def get(self, key, default=None):
        self._check_open()
        self._check_key(key)
        present, value = self._lookup(key)
        if not present:
            return default
        return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))

    def set(self, key, value):
        self._check_open()
        self._check_key(key)
        copy = _validate_value(value)
        if self.tx_stack:
            self.tx_stack[-1]["changes"][key] = ("set", copy)
            return
        self.state[key] = copy
        self._append({"op": "set", "key": key, "value": copy})

    def delete(self, key):
        self._check_open()
        self._check_key(key)
        present, _ = self._lookup(key)
        if self.tx_stack:
            self.tx_stack[-1]["changes"][key] = ("delete", None)
            return present
        if present:
            self.state.pop(key, None)
            self._append({"op": "delete", "key": key})
        return present

    def keys(self, prefix=""):
        self._check_open()
        if not isinstance(prefix, str):
            raise ValueError("prefix must be str")
        names = set(k for k in self.state if k.startswith(prefix))
        for layer in self.tx_stack:
            for k, (op, _v) in layer["changes"].items():
                if not k.startswith(prefix):
                    continue
                if op == "set":
                    names.add(k)
                else:
                    names.discard(k)
        return sorted(names)

    # ---------- transactions ----------

    def begin(self):
        self._check_open()
        self.tx_stack.append({"changes": {}})

    def commit(self):
        self._check_open()
        if not self.tx_stack:
            raise RuntimeError("no transaction")
        layer = self.tx_stack.pop()
        changes = layer["changes"]
        if self.tx_stack:
            parent = self.tx_stack[-1]["changes"]
            for k, v in changes.items():
                parent[k] = v
            return
        # outermost: single atomic WAL record
        rec_changes = {}
        for k, (op, v) in changes.items():
            rec_changes[k] = [op, v] if op == "set" else [op]
        self._append({"op": "commit", "changes": rec_changes})
        for k, (op, v) in changes.items():
            if op == "set":
                self.state[k] = v
            else:
                self.state.pop(k, None)

    def rollback(self):
        self._check_open()
        if not self.tx_stack:
            raise RuntimeError("no transaction")
        self.tx_stack.pop()

    # ---------- maintenance ----------

    def compact(self):
        self._check_open()
        if self.tx_stack:
            raise RuntimeError("cannot compact inside a transaction")
        payload = json.dumps(self.state, ensure_ascii=False, allow_nan=False)
        fd, tmp = tempfile.mkstemp(dir=self.dir, prefix=".db-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.db_path)
            try:
                os.remove(self.wal_path)
            except FileNotFoundError:
                pass
            _fsync_dir(self.dir)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise

    def close(self):
        if self.closed:
            return
        self.tx_stack = []
        self.closed = True
