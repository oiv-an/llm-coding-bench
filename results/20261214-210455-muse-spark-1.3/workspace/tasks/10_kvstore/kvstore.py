"""Task 10: KV store with nested transactions and crash recovery (WAL).

class KVStore:
    get, set, delete, keys, begin, commit, rollback, compact, close
"""

import json
import os


class KVStore:
    def __init__(self, directory):
        self.directory = directory
        os.makedirs(directory, exist_ok=True)
        self.wal_path = os.path.join(directory, "wal.log")
        self.data = {}
        self.closed = False
        self.tx_stack = []  # list of {"puts": {}, "deletes": set()}
        self._recover()

    def _recover(self):
        """Rebuild in-memory state from WAL, ignoring a torn last record."""
        self.data = {}
        if not os.path.exists(self.wal_path):
            return
        with open(self.wal_path, "rb") as f:
            raw = f.read()
        # process line by line; stop at first invalid/partial line
        lines = raw.split(b"\n")
        # if file ends with newline, last element is b"" -> ignore
        for line in lines:
            if not line:
                continue
            try:
                rec = json.loads(line.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                break  # torn or garbage record: stop here
            op = rec.get("op")
            key = rec.get("key")
            if op == "set":
                self.data[key] = rec.get("value")
            elif op == "delete":
                self.data.pop(key, None)

    def _append(self, rec):
        line = (json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8")
        with open(self.wal_path, "ab") as f:
            f.write(line)
            f.flush()
            os.fsync(f.fileno())

    def _top(self):
        return self.tx_stack[-1] if self.tx_stack else None

    def _visible(self, key):
        """Return (present, value) considering current transaction stack."""
        # innermost transaction wins
        for tx in reversed(self.tx_stack):
            if key in tx["deletes"]:
                return (False, None)
            if key in tx["puts"]:
                return (True, tx["puts"][key])
        if key in self.data:
            return (True, self.data[key])
        return (False, None)

    def _validate_key(self, key):
        if not isinstance(key, str) or key == "":
            raise ValueError("invalid key")

    def _validate_value(self, value):
        if value is None or isinstance(value, bool):
            return
        if isinstance(value, (int, float, str)):
            return
        if isinstance(value, (list, dict)):
            return
        raise TypeError("unsupported value type")

    def _deep_copy(self, value):
        return json.loads(json.dumps(value))

    def get(self, key, default=None):
        if self.closed:
            raise RuntimeError("store is closed")
        self._validate_key(key)
        present, value = self._visible(key)
        if not present:
            return default
        return self._deep_copy(value)

    def set(self, key, value):
        if self.closed:
            raise RuntimeError("store is closed")
        self._validate_key(key)
        self._validate_value(value)
        copy = self._deep_copy(value)
        if self.tx_stack:
            self.tx_stack[-1]["puts"][key] = copy
            self.tx_stack[-1]["deletes"].discard(key)
        else:
            self.data[key] = copy
            self._append({"op": "set", "key": key, "value": copy})

    def delete(self, key):
        if self.closed:
            raise RuntimeError("store is closed")
        self._validate_key(key)
        present, _ = self._visible(key)
        if self.tx_stack:
            self.tx_stack[-1]["puts"].pop(key, None)
            self.tx_stack[-1]["deletes"].add(key)
        else:
            if present:
                del self.data[key]
                self._append({"op": "delete", "key": key})
        return present

    def keys(self, prefix=""):
        if self.closed:
            raise RuntimeError("store is closed")
        result = set()
        # transactions
        for tx in self.tx_stack:
            for k in tx["puts"]:
                if k.startswith(prefix):
                    result.add(k)
        for k, v in self.data.items():
            if k.startswith(prefix):
                # check if deleted in any transaction
                deleted = any(k in tx["deletes"] for tx in self.tx_stack)
                if not deleted:
                    result.add(k)
        return sorted(result)

    def begin(self):
        if self.closed:
            raise RuntimeError("store is closed")
        self.tx_stack.append({"puts": {}, "deletes": set()})

    def commit(self):
        if self.closed:
            raise RuntimeError("store is closed")
        if not self.tx_stack:
            raise RuntimeError("no transaction open")
        tx = self.tx_stack.pop()
        if self.tx_stack:
            # nested: merge into outer transaction
            outer = self.tx_stack[-1]
            for k, v in tx["puts"].items():
                outer["puts"][k] = v
                outer["deletes"].discard(k)
            for k in tx["deletes"]:
                outer["deletes"].add(k)
                outer["puts"].pop(k, None)
        else:
            # outermost: persist atomically
            for k, v in tx["puts"].items():
                self.data[k] = v
                self._append({"op": "set", "key": k, "value": v})
            for k in tx["deletes"]:
                self.data.pop(k, None)
                self._append({"op": "delete", "key": k})

    def rollback(self):
        if self.closed:
            raise RuntimeError("store is closed")
        if not self.tx_stack:
            raise RuntimeError("no transaction open")
        self.tx_stack.pop()

    def compact(self):
        if self.closed:
            raise RuntimeError("store is closed")
        if self.tx_stack:
            raise RuntimeError("cannot compact inside transaction")
        # Build new WAL with current state, atomically replace
        tmp_path = self.wal_path + ".tmp"
        records = []
        for k, v in self.data.items():
            records.append(json.dumps({"op": "set", "key": k, "value": v}, ensure_ascii=False))
        with open(tmp_path, "wb") as f:
            for rec in records:
                f.write((rec + "\n").encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, self.wal_path)

    def close(self):
        if self.closed:
            return
        # rollback all open transactions
        self.tx_stack = []
        self.closed = True

    # context manager
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
