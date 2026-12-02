#!/usr/bin/env python3
"""Persistent key-value store with nested transactions and a crash-safe WAL."""

import copy
import json
import os
import struct
import zlib

MAGIC = b"KVS1"
HEADER_SIZE = 12
SNAPSHOT_FILE = "snapshot.json"
WAL_FILE = "wal.log"
_DELETED = object()


def _validate_value(value, seen=None):
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, int):
        return
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise TypeError("non-finite float is not JSON serializable")
        return
    if isinstance(value, str):
        return
    if isinstance(value, list):
        if seen is None:
            seen = set()
        if id(value) in seen:
            raise TypeError("cyclic value")
        seen.add(id(value))
        for item in value:
            _validate_value(item, seen)
        seen.discard(id(value))
        return
    if isinstance(value, dict):
        if seen is None:
            seen = set()
        if id(value) in seen:
            raise TypeError("cyclic value")
        seen.add(id(value))
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError("dict keys must be strings")
            _validate_value(item, seen)
        seen.discard(id(value))
        return
    raise TypeError(f"unsupported value type: {type(value).__name__}")


def _deepcopy(value):
    return copy.deepcopy(value)


class KVStore:
    def __init__(self, directory: str):
        self.directory = os.fspath(directory)
        self._closed = False
        self._stack = []
        self._seq = 0
        os.makedirs(self.directory, exist_ok=True)
        self._snapshot_path = os.path.join(self.directory, SNAPSHOT_FILE)
        self._wal_path = os.path.join(self.directory, WAL_FILE)
        self._data = {}
        self._load()
        self._wal = open(self._wal_path, "ab", buffering=0)

    # ---------- public API ----------

    def get(self, key, default=None):
        self._ensure_open()
        self._check_key(key)
        found, value = self._lookup(key)
        if not found:
            return default
        return _deepcopy(value)

    def set(self, key, value) -> None:
        self._ensure_open()
        self._check_key(key)
        _validate_value(value)
        stored = _deepcopy(value)
        if self._stack:
            self._stack[-1][key] = stored
            return
        self._append_record([["set", key, stored]])
        self._data[key] = _deepcopy(stored)

    def delete(self, key) -> bool:
        self._ensure_open()
        self._check_key(key)
        found, _ = self._lookup(key)
        if not found:
            return False
        if self._stack:
            self._stack[-1][key] = _DELETED
            return True
        self._append_record([["del", key]])
        self._data.pop(key, None)
        return True

    def keys(self, prefix: str = "") -> list:
        self._ensure_open()
        if not isinstance(prefix, str):
            raise TypeError("prefix must be str")
        merged = self._visible()
        return sorted(key for key in merged if key.startswith(prefix))

    def begin(self) -> None:
        self._ensure_open()
        self._stack.append({})

    def commit(self) -> None:
        self._ensure_open()
        if not self._stack:
            raise RuntimeError("no open transaction")
        changes = self._stack.pop()
        if self._stack:
            self._stack[-1].update(changes)
            return
        if not changes:
            return
        ops = []
        for key, value in changes.items():
            if value is _DELETED:
                ops.append(["del", key])
            else:
                ops.append(["set", key, value])
        self._append_record(ops)
        for key, value in changes.items():
            if value is _DELETED:
                self._data.pop(key, None)
            else:
                self._data[key] = _deepcopy(value)

    def rollback(self) -> None:
        self._ensure_open()
        if not self._stack:
            raise RuntimeError("no open transaction")
        self._stack.pop()

    def compact(self) -> None:
        self._ensure_open()
        if self._stack:
            raise RuntimeError("cannot compact inside a transaction")

        snapshot = {"seq": self._seq, "data": self._data}
        tmp_path = self._snapshot_path + ".tmp"
        with open(tmp_path, "wb") as f:
            payload = json.dumps(
                snapshot, ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, self._snapshot_path)
        self._fsync_dir()

        tmp_wal = self._wal_path + ".tmp"
        with open(tmp_wal, "wb") as f:
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_wal, self._wal_path)
        self._fsync_dir()
        self._wal.close()
        self._wal = open(self._wal_path, "ab", buffering=0)

    def close(self) -> None:
        if self._closed:
            return
        self._stack = []
        self._closed = True
        try:
            self._wal.close()
        except OSError:
            pass

    # ---------- internals ----------

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("store is closed")

    @staticmethod
    def _check_key(key):
        if not isinstance(key, str) or key == "":
            raise ValueError("key must be a non-empty string")

    def _lookup(self, key):
        for layer in reversed(self._stack):
            if key in layer:
                value = layer[key]
                if value is _DELETED:
                    return False, None
                return True, value
        if key in self._data:
            return True, self._data[key]
        return False, None

    def _visible(self):
        merged = dict(self._data)
        for layer in self._stack:
            for key, value in layer.items():
                if value is _DELETED:
                    merged.pop(key, None)
                else:
                    merged[key] = value
        return merged

    def _append_record(self, ops):
        self._seq += 1
        payload = json.dumps(
            {"seq": self._seq, "ops": ops},
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        header = MAGIC + struct.pack(">II", len(payload), zlib.crc32(payload))
        self._wal.write(header + payload)
        os.fsync(self._wal.fileno())

    def _fsync_dir(self):
        try:
            fd = os.open(self.directory, os.O_RDONLY)
        except OSError:
            return
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    @staticmethod
    def _valid_record(record):
        if not isinstance(record, dict):
            return False
        if not isinstance(record.get("seq"), int):
            return False
        ops = record.get("ops")
        if not isinstance(ops, list):
            return False
        for op in ops:
            if not isinstance(op, list) or not op:
                return False
            if op[0] == "set":
                if len(op) != 3 or not isinstance(op[1], str) or op[1] == "":
                    return False
                try:
                    _validate_value(op[2])
                except (TypeError, ValueError):
                    return False
            elif op[0] == "del":
                if len(op) != 2 or not isinstance(op[1], str) or op[1] == "":
                    return False
            else:
                return False
        return True

    def _load(self):
        snapshot_seq = 0
        data = None
        if os.path.exists(self._snapshot_path):
            try:
                with open(self._snapshot_path, encoding="utf-8") as f:
                    snapshot = json.load(f)
                if (
                    isinstance(snapshot, dict)
                    and isinstance(snapshot.get("seq"), int)
                    and isinstance(snapshot.get("data"), dict)
                ):
                    snapshot_seq = snapshot["seq"]
                    data = snapshot["data"]
            except (ValueError, OSError):
                data = None
        if data is not None:
            self._data = data
            self._seq = snapshot_seq
        else:
            snapshot_seq = 0
            self._data = {}

        if not os.path.exists(self._wal_path):
            self._seq = max(self._seq, snapshot_seq)
            return

        with open(self._wal_path, "rb") as f:
            raw = f.read()

        offset = 0
        valid_end = 0
        records = []
        while offset < len(raw):
            if len(raw) - offset < HEADER_SIZE:
                break
            if raw[offset:offset + 4] != MAGIC:
                break
            length, crc = struct.unpack(">II", raw[offset + 4:offset + HEADER_SIZE])
            if length > len(raw) - offset - HEADER_SIZE:
                break
            payload = raw[offset + HEADER_SIZE:offset + HEADER_SIZE + length]
            if zlib.crc32(payload) != crc:
                break
            try:
                record = json.loads(payload.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                break
            if not self._valid_record(record):
                break
            records.append(record)
            offset += HEADER_SIZE + length
            valid_end = offset

        if valid_end != len(raw):
            with open(self._wal_path, "r+b") as f:
                f.truncate(valid_end)
                f.flush()
                os.fsync(f.fileno())

        max_seq = snapshot_seq
        for record in records:
            seq = record["seq"]
            if seq > max_seq:
                max_seq = seq
            if seq <= snapshot_seq:
                continue
            for op in record["ops"]:
                if op[0] == "set":
                    self._data[op[1]] = op[2]
                else:
                    self._data.pop(op[1], None)
        self._seq = max(self._seq, max_seq)