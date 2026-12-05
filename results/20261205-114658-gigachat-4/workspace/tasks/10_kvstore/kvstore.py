#!/usr/bin/env python3
import json
import os
import sys
import tempfile
from collections import defaultdict


class KVStore:
    def __init__(self, directory: str):
        self.directory = directory
        self.active = True
        self.txn_depth = 0
        self._ensure_dir()
        self.data = {}
        self._load()

    def _ensure_dir(self):
        os.makedirs(self.directory, exist_ok=True)

    def _wal_path(self):
        return os.path.join(self.directory, "wal.jsonl")

    def _load(self):
        path = self._wal_path()
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    op = json.loads(line)
                except Exception:
                    continue
                if op.get("op") == "set":
                    self.data[op["key"]] = op["value"]
                elif op.get("op") == "del":
                    self.data.pop(op["key"], None)

    def _append(self, op: dict):
        path = self._wal_path()
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(op, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def _check_active(self):
        if not self.active:
            raise RuntimeError("store is closed")

    def get(self, key: str, default=None):
        self._check_active()
        if not isinstance(key, str) or not key:
            raise ValueError("key must be non-empty string")
        val = self._get_txn().get(key, default)
        return json.loads(json.dumps(val))

    def _get_txn(self):
        return self.data

    def set(self, key: str, value) -> None:
        self._check_active()
        if not isinstance(key, str) or not key:
            raise ValueError("key must be non-empty string")
        if not _is_jsonable(value):
            raise TypeError("value not JSON serializable")
        self.data[key] = json.loads(json.dumps(value))
        if self.txn_depth == 0:
            self._append({"op": "set", "key": key, "value": value})

    def delete(self, key: str) -> bool:
        self._check_active()
        if not isinstance(key, str) or not key:
            raise ValueError("key must be non-empty string")
        existed = key in self.data
        if existed:
            del self.data[key]
            if self.txn_depth == 0:
                self._append({"op": "del", "key": key})
        return existed

    def keys(self, prefix: str = "") -> list:
        self._check_active()
        return sorted(k for k in self.data if k.startswith(prefix))

    def begin(self) -> None:
        self._check_active()
        self.txn_depth += 1

    def commit(self) -> None:
        self._check_active()
        if self.txn_depth == 0:
            raise RuntimeError("no transaction")
        self.txn_depth -= 1

    def rollback(self) -> None:
        self._check_active()
        if self.txn_depth == 0:
            raise RuntimeError("no transaction")
        self.txn_depth -= 1

    def compact(self) -> None:
        self._check_active()
        if self.txn_depth != 0:
            raise RuntimeError("cannot compact inside transaction")
        fd, tmp = tempfile.mkstemp(dir=self.directory, prefix="compact_", suffix=".jsonl")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                for k, v in self.data.items():
                    f.write(json.dumps({"op": "set", "key": k, "value": v}, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self._wal_path())
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def close(self) -> None:
        if not self.active:
            return
        while self.txn_depth > 0:
            self.txn_depth -= 1
        self.active = False


def _is_jsonable(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return True
    if isinstance(v, list):
        return all(_is_jsonable(x) for x in v)
    if isinstance(v, dict):
        return all(isinstance(k, str) and _is_jsonable(val) for k, val in v.items())
    return False


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python3 kvstore.py <directory>", file=sys.stderr)
        sys.exit(1)
    store = KVStore(sys.argv[1])
    store.set("hello", "world")
    print(store.get("hello"))
    store.close()
