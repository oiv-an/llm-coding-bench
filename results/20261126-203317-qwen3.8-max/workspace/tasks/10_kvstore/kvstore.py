import copy
import json
import os

_DEL = object()


def _valid_value(v, seen=None):
    if seen is None:
        seen = set()
    if v is None or isinstance(v, bool) or isinstance(v, (int, float, str)):
        return True
    if isinstance(v, list):
        return all(_valid_value(x) for x in v)
    if isinstance(v, dict):
        return all(isinstance(k, str) and _valid_value(val) for k, val in v.items())
    return False


def _deep(o):
    return copy.deepcopy(o)


class KVStore:
    def __init__(self, directory):
        self.directory = directory
        os.makedirs(directory, exist_ok=True)
        self.snapshot_path = os.path.join(directory, "snapshot.json")
        self.wal_path = os.path.join(directory, "wal.log")
        self.closed = False
        self.committed = {}
        self.tx = []  # list of dict changes
        self._load()

    def _ensure_open(self):
        if self.closed:
            raise RuntimeError("store is closed")

    def _check_key(self, key):
        if not isinstance(key, str) or key == "":
            raise ValueError("invalid key")

    def _load(self):
        self.committed = {}
        # snapshot
        if os.path.exists(self.snapshot_path):
            try:
                with open(self.snapshot_path, encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self.committed = {k: _deep(v) for k, v in data.items()}
            except (OSError, json.JSONDecodeError):
                self.committed = {}
        # replay wal
        if os.path.exists(self.wal_path):
            try:
                with open(self.wal_path, encoding="utf-8") as f:
                    for line in f:
                        line = line.rstrip("\n")
                        if line.strip() == "":
                            continue
                        try:
                            rec = json.loads(line)
                        except json.JSONDecodeError:
                            break
                        changes = rec.get("changes", {}) if isinstance(rec, dict) else {}
                        if not isinstance(changes, dict):
                            continue
                        for k, v in changes.items():
                            if isinstance(v, dict) and v.get("a") == "d":
                                self.committed.pop(k, None)
                            elif isinstance(v, dict) and v.get("a") == "s":
                                self.committed[k] = _deep(v.get("v"))
            except OSError:
                pass

    def _visible_keys_set(self):
        keys = set(self.committed.keys())
        for changes in self.tx:
            for k, v in changes.items():
                if v is _DEL:
                    keys.discard(k)
                else:
                    keys.add(k)
        return keys

    def get(self, key, default=None):
        self._ensure_open()
        self._check_key(key)
        # search transactions
        for changes in reversed(self.tx):
            if key in changes:
                v = changes[key]
                if v is _DEL:
                    return _deep(default)
                return _deep(v)
        if key in self.committed:
            return _deep(self.committed[key])
        return _deep(default)

    def set(self, key, value):
        self._ensure_open()
        self._check_key(key)
        if not _valid_value(value):
            raise TypeError("invalid value")
        value = _deep(value)
        if not self.tx:
            self.committed[key] = value
            self._wal_append({"changes": {key: {"a": "s", "v": value}}})
        else:
            self.tx[-1][key] = value

    def delete(self, key):
        self._ensure_open()
        self._check_key(key)
        existed = key in self._visible_keys_set()
        if not self.tx:
            if key in self.committed:
                del self.committed[key]
                self._wal_append({"changes": {key: {"a": "d"}}})
        else:
            self.tx[-1][key] = _DEL
        return existed

    def keys(self, prefix=""):
        self._ensure_open()
        if not isinstance(prefix, str):
            prefix = str(prefix)
        ks = self._visible_keys_set()
        out = [k for k in ks if k.startswith(prefix)]
        out.sort()
        return out

    def begin(self):
        self._ensure_open()
        self.tx.append({})

    def commit(self):
        self._ensure_open()
        if not self.tx:
            raise RuntimeError("no transaction")
        changes = self.tx.pop()
        if self.tx:
            parent = self.tx[-1]
            for k, v in changes.items():
                parent[k] = v
        else:
            # apply to committed
            rec_changes = {}
            for k, v in changes.items():
                if v is _DEL:
                    rec_changes[k] = {"a": "d"}
                    self.committed.pop(k, None)
                else:
                    vv = _deep(v)
                    rec_changes[k] = {"a": "s", "v": vv}
                    self.committed[k] = vv
            if rec_changes:
                self._wal_append({"changes": rec_changes})

    def rollback(self):
        self._ensure_open()
        if not self.tx:
            raise RuntimeError("no transaction")
        self.tx.pop()

    def compact(self):
        self._ensure_open()
        if self.tx:
            raise RuntimeError("transaction open")
        # write snapshot
        tmp = self.snapshot_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.committed, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.snapshot_path)
        # truncate wal
        with open(self.wal_path, "w", encoding="utf-8") as f:
            f.truncate(0)
            f.flush()
            os.fsync(f.fileno())

    def close(self):
        if self.closed:
            return
        # rollback all
        self.tx = []
        self.closed = True

    def _wal_append(self, rec):
        with open(self.wal_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
