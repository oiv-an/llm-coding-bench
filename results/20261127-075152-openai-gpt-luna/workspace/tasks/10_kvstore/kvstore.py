#!/usr/bin/env python3
"""Crash-tolerant JSON key/value store with nested transactions."""

import copy
import json
import os
import tempfile


class KVStore:
    def __init__(self, directory: str):
        self.directory = os.path.abspath(directory)
        os.makedirs(self.directory, exist_ok=True)
        self._snapshot = os.path.join(self.directory, "snapshot.json")
        self._wal = os.path.join(self.directory, "journal.wal")
        self._closed = False
        self._data = self._read_snapshot()
        self._recover_wal()
        self._transactions = []
        self._wal_file = open(self._wal, "a+b")

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("store is closed")

    @staticmethod
    def _validate_value(value):
        def check(item):
            if item is None or type(item) in (str, bool, int):
                return
            if type(item) is float:
                if item != item or item in (float("inf"), float("-inf")):
                    raise TypeError("non-finite floats are unsupported")
                return
            if type(item) is list:
                for child in item:
                    check(child)
                return
            if type(item) is dict:
                if any(type(key) is not str for key in item):
                    raise TypeError("dict keys must be strings")
                for child in item.values():
                    check(child)
                return
            raise TypeError("unsupported value type")
        check(value)
        try:
            encoded = json.dumps(value, ensure_ascii=False, allow_nan=False)
            return json.loads(encoded)
        except (TypeError, ValueError, OverflowError, RecursionError) as exc:
            raise TypeError("value is not JSON serializable") from exc

    def _read_snapshot(self):
        try:
            with open(self._snapshot, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or any(not isinstance(k, str) for k in data):
                return {}
            return data
        except FileNotFoundError:
            return {}

    def _recover_wal(self):
        try:
            with open(self._wal, "rb") as f:
                raw = f.read()
        except FileNotFoundError:
            return
        pos = 0
        good_end = 0
        while pos < len(raw):
            newline = raw.find(b"\n", pos)
            if newline < 0:
                break
            record = raw[pos:newline]
            try:
                envelope = json.loads(record.decode("utf-8"))
                payload = envelope["payload"]
                checksum = envelope["checksum"]
                canonical = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                import hashlib
                if hashlib.sha256(canonical).hexdigest() != checksum:
                    break
                if not isinstance(payload, dict) or not isinstance(payload.get("ops"), list):
                    break
                self._apply_ops(self._data, payload["ops"])
            except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError):
                break
            good_end = newline + 1
            pos = good_end
        if good_end != len(raw):
            with open(self._wal, "r+b") as f:
                f.truncate(good_end)
                f.flush(); os.fsync(f.fileno())

    @staticmethod
    def _apply_ops(data, ops):
        for op in ops:
            if op["action"] == "set": data[op["key"]] = op["value"]
            elif op["action"] == "delete": data.pop(op["key"], None)
            else: raise ValueError("unknown WAL operation")

    def _visible(self):
        view = copy.deepcopy(self._data)
        for layer in self._transactions:
            for key, value in layer.items():
                if value is _DELETED: view.pop(key, None)
                else: view[key] = value
        return view

    def _record(self, key, value):
        if self._transactions:
            self._transactions[-1][key] = value
        else:
            op = {"action": "delete", "key": key} if value is _DELETED else {"action": "set", "key": key, "value": value}
            self._persist([op])
            self._apply_ops(self._data, [op])

    def _persist(self, ops):
        import hashlib
        payload = {"ops": ops}
        canonical = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        envelope = {"payload": payload, "checksum": hashlib.sha256(canonical).hexdigest()}
        record = json.dumps(envelope, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
        self._wal_file.seek(0, os.SEEK_END)
        self._wal_file.write(record)
        self._wal_file.flush()
        os.fsync(self._wal_file.fileno())

    def get(self, key: str, default=None):
        self._ensure_open()
        self._validate_key(key)
        return copy.deepcopy(self._visible().get(key, default))

    def set(self, key: str, value) -> None:
        self._ensure_open()
        self._validate_key(key)
        self._record(key, self._validate_value(value))

    def delete(self, key: str) -> bool:
        self._ensure_open()
        self._validate_key(key)
        if key not in self._visible(): return False
        self._record(key, _DELETED)
        return True

    def keys(self, prefix: str = "") -> list[str]:
        self._ensure_open()
        if not isinstance(prefix, str): raise TypeError("prefix must be str")
        return sorted(key for key in self._visible() if key.startswith(prefix))

    def begin(self) -> None:
        self._ensure_open()
        self._transactions.append({})

    def commit(self) -> None:
        self._ensure_open()
        if not self._transactions: raise RuntimeError("no transaction")
        changes = self._transactions.pop()
        if self._transactions:
            self._transactions[-1].update(changes)
            return
        ops = [{"action": "delete", "key": key} if value is _DELETED else {"action": "set", "key": key, "value": value} for key, value in changes.items()]
        if ops:
            self._persist(ops)
            self._apply_ops(self._data, ops)

    def rollback(self) -> None:
        self._ensure_open()
        if not self._transactions: raise RuntimeError("no transaction")
        self._transactions.pop()

    def compact(self) -> None:
        self._ensure_open()
        if self._transactions: raise RuntimeError("cannot compact during a transaction")
        fd, temp_path = tempfile.mkstemp(prefix=".snapshot-", dir=self.directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
                f.flush(); os.fsync(f.fileno())
            os.replace(temp_path, self._snapshot)
            directory_fd = os.open(self.directory, os.O_RDONLY)
            try: os.fsync(directory_fd)
            finally: os.close(directory_fd)
            self._wal_file.close()
            fd = os.open(self._wal, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            os.fsync(fd); os.close(fd)
            self._wal_file = open(self._wal, "a+b")
        finally:
            if os.path.exists(temp_path): os.unlink(temp_path)

    def close(self) -> None:
        if self._closed: return
        self._transactions.clear()
        self._wal_file.close()
        self._closed = True

    @staticmethod
    def _validate_key(key):
        if not isinstance(key, str) or key == "": raise ValueError("key must be a non-empty string")


class _Deleted:
    pass


_DELETED = _Deleted()
