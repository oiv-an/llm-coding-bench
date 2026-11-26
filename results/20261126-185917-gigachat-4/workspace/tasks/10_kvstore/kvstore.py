import json
import os
import shutil


class KVStore:
    def __init__(self, directory):
        self.directory = directory
        os.makedirs(directory, exist_ok=True)
        self.data = {}
        self._load()
        self.tx_stack = []

    def _wal_path(self):
        return os.path.join(self.directory, "wal.jsonl")

    def _snap_path(self):
        return os.path.join(self.directory, "snap.json")

    def _load(self):
        snap = self._snap_path()
        if os.path.exists(snap):
            try:
                with open(snap, encoding="utf-8") as f:
                    self.data = json.load(f)
            except Exception:
                self.data = {}
        else:
            self.data = {}
        wal = self._wal_path()
        if not os.path.exists(wal):
            return
        with open(wal, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    op = json.loads(line)
                except Exception:
                    continue
                kind = op.get("op")
                if kind == "set":
                    self.data[op["key"]] = op["value"]
                elif kind == "del":
                    self.data.pop(op["key"], None)
                elif kind == "begin":
                    pass
                elif kind == "commit":
                    pass
                elif kind == "rollback":
                    pass

    def _wal_append(self, op):
        line = json.dumps(op, ensure_ascii=False) + "\n"
        with open(self._wal_path(), "a", encoding="utf-8") as f:
            f.write(line)
            f.flush()
            os.fsync(f.fileno())

    def _check_closed(self):
        if self.data is None:
            raise RuntimeError("store is closed")

    def _check_key(self, key):
        if not isinstance(key, str) or key == "":
            raise ValueError("invalid key")

    def _check_value(self, value):
        try:
            json.dumps(value)
        except (TypeError, ValueError):
            raise TypeError("invalid value")

    def get(self, key, default=None):
        self._check_closed()
        self._check_key(key)
        val = self.data.get(key, default)
        if isinstance(val, (list, dict)):
            return json.loads(json.dumps(val))
        return val

    def set(self, key, value):
        self._check_closed()
        self._check_key(key)
        self._check_value(value)
        self.data[key] = value
        self._wal_append({"op": "set", "key": key, "value": value})

    def delete(self, key):
        self._check_closed()
        self._check_key(key)
        if key in self.data:
            del self.data[key]
            self._wal_append({"op": "del", "key": key})
            return True
        return False

    def keys(self, prefix=""):
        self._check_closed()
        return sorted(k for k in self.data if k.startswith(prefix))

    def begin(self):
        self._check_closed()
        self.tx_stack.append({})
        self._wal_append({"op": "begin"})

    def commit(self):
        self._check_closed()
        if not self.tx_stack:
            raise RuntimeError("no transaction")
        self.tx_stack.pop()
        self._wal_append({"op": "commit"})

    def rollback(self):
        self._check_closed()
        if not self.tx_stack:
            raise RuntimeError("no transaction")
        self.tx_stack.pop()
        self._wal_append({"op": "rollback"})

    def compact(self):
        self._check_closed()
        if self.tx_stack:
            raise RuntimeError("cannot compact inside transaction")
        snap = self._snap_path()
        tmp = snap + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, snap)
        wal = self._wal_path()
        if os.path.exists(wal):
            os.remove(wal)

    def close(self):
        if self.data is None:
            return
        self.tx_stack = []
        self.data = None
