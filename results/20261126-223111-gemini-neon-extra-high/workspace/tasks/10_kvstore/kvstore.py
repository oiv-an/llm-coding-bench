from __future__ import annotations

import json
import math
import os
import struct
import zlib
from typing import Any

_WAL_NAME = "wal.log"
_TMP_NAME = "wal.log.tmp"
_MAGIC = b"KVW1"
_HEADER_STRUCT = struct.Struct(">4sII")
_HEADER_SIZE = _HEADER_STRUCT.size

_DELETED = object()


def _validate_key(key: Any) -> str:
    if type(key) is not str or len(key) == 0:
        raise ValueError("Key must be a non-empty string")
    return key


def _validate_and_clone(value: Any, _seen: set[int] | None = None) -> Any:
    t = type(value)
    if value is None or t is bool or t is int or t is str:
        return value
    if t is float:
        if not math.isfinite(value):
            raise TypeError("Non-finite float is not valid JSON")
        return value
    if t is list:
        if _seen is None:
            _seen = set()
        obj_id = id(value)
        if obj_id in _seen:
            raise TypeError("Circular reference is not valid JSON")
        _seen.add(obj_id)
        try:
            return [_validate_and_clone(item, _seen) for item in value]
        finally:
            _seen.remove(obj_id)
    if t is dict:
        if _seen is None:
            _seen = set()
        obj_id = id(value)
        if obj_id in _seen:
            raise TypeError("Circular reference is not valid JSON")
        _seen.add(obj_id)
        try:
            out: dict[str, Any] = {}
            for k, v in value.items():
                if type(k) is not str:
                    raise TypeError("JSON object keys must be strings")
                out[k] = _validate_and_clone(v, _seen)
            return out
        finally:
            _seen.remove(obj_id)
    raise TypeError(f"Value of type {t.__name__} is not valid JSON")


def _clone_valid(value: Any) -> Any:
    t = type(value)
    if value is None or t is bool or t is int or t is float or t is str:
        return value
    if t is list:
        return [_clone_valid(item) for item in value]
    if t is dict:
        return {k: _clone_valid(v) for k, v in value.items()}
    return value


def _encode_record(ops: list[list[Any]]) -> bytes:
    payload = json.dumps(
        ops, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    crc = zlib.crc32(payload) & 0xFFFFFFFF
    return _HEADER_STRUCT.pack(_MAGIC, len(payload), crc) + payload


def _fsync_dir(directory: str) -> None:
    try:
        dir_fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        pass


class KVStore:
    def __init__(self, directory: str) -> None:
        self._dir = os.fspath(directory)
        os.makedirs(self._dir, exist_ok=True)
        self._wal_path = os.path.join(self._dir, _WAL_NAME)
        self._tmp_path = os.path.join(self._dir, _TMP_NAME)
        self._data: dict[str, Any] = {}
        self._tx_stack: list[dict[str, Any]] = []
        self._closed = False
        self._wal = None

        # Remove leftover temporary file from an interrupted compact()
        if os.path.exists(self._tmp_path):
            try:
                os.remove(self._tmp_path)
            except OSError:
                pass

        self._recover()
        self._wal = open(self._wal_path, "ab")

    def _recover(self) -> None:
        if not os.path.exists(self._wal_path):
            return

        file_size = os.path.getsize(self._wal_path)
        valid_offset = 0

        with open(self._wal_path, "rb") as f:
            while valid_offset < file_size:
                header = f.read(_HEADER_SIZE)
                if len(header) < _HEADER_SIZE:
                    break
                magic, length, expected_crc = _HEADER_STRUCT.unpack(header)
                if magic != _MAGIC:
                    break
                if length > file_size - (valid_offset + _HEADER_SIZE):
                    break
                payload = f.read(length)
                if len(payload) < length:
                    break
                if (zlib.crc32(payload) & 0xFFFFFFFF) != expected_crc:
                    break
                try:
                    ops = json.loads(payload.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    break
                if not isinstance(ops, list):
                    break

                # Validate whole batch before applying anything
                parsed_ops: list[tuple[str, str, Any]] = []
                valid_batch = True
                for op in ops:
                    if not isinstance(op, list) or not op:
                        valid_batch = False
                        break
                    kind = op[0]
                    if kind == "S" and len(op) == 3 and isinstance(op[1], str) and op[1]:
                        parsed_ops.append(("S", op[1], op[2]))
                    elif kind == "D" and len(op) == 2 and isinstance(op[1], str) and op[1]:
                        parsed_ops.append(("D", op[1], None))
                    else:
                        valid_batch = False
                        break
                if not valid_batch:
                    break

                for kind, key, val in parsed_ops:
                    if kind == "S":
                        self._data[key] = val
                    else:
                        self._data.pop(key, None)

                valid_offset += _HEADER_SIZE + length

        if valid_offset < file_size:
            with open(self._wal_path, "r+b") as f:
                f.truncate(valid_offset)
                f.flush()
                os.fsync(f.fileno())

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("KVStore is closed")

    def _append_wal(self, ops: list[list[Any]]) -> None:
        record = _encode_record(ops)
        assert self._wal is not None
        self._wal.write(record)
        self._wal.flush()
        os.fsync(self._wal.fileno())

    def _lookup_raw(self, key: str) -> tuple[bool, Any]:
        for overlay in reversed(self._tx_stack):
            if key in overlay:
                val = overlay[key]
                if val is _DELETED:
                    return False, None
                return True, val
        if key in self._data:
            return True, self._data[key]
        return False, None

    def get(self, key: str, default: Any = None) -> Any:
        self._ensure_open()
        _validate_key(key)
        found, val = self._lookup_raw(key)
        if not found:
            return default
        return _clone_valid(val)

    def set(self, key: str, value: Any) -> None:
        self._ensure_open()
        _validate_key(key)
        cloned = _validate_and_clone(value)
        if self._tx_stack:
            self._tx_stack[-1][key] = cloned
        else:
            self._append_wal([["S", key, cloned]])
            self._data[key] = cloned

    def delete(self, key: str) -> bool:
        self._ensure_open()
        _validate_key(key)
        found, _ = self._lookup_raw(key)
        if not found:
            return False
        if self._tx_stack:
            self._tx_stack[-1][key] = _DELETED
        else:
            self._append_wal([["D", key]])
            self._data.pop(key, None)
        return True

    def keys(self, prefix: str = "") -> list[str]:
        self._ensure_open()
        if type(prefix) is not str:
            raise ValueError("Prefix must be a string")
        if not self._tx_stack:
            if not prefix:
                return sorted(self._data.keys())
            return sorted(k for k in self._data if k.startswith(prefix))

        if not prefix:
            result_keys = set(self._data.keys())
            for overlay in self._tx_stack:
                for k, v in overlay.items():
                    if v is _DELETED:
                        result_keys.discard(k)
                    else:
                        result_keys.add(k)
        else:
            result_keys = {k for k in self._data if k.startswith(prefix)}
            for overlay in self._tx_stack:
                for k, v in overlay.items():
                    if not k.startswith(prefix):
                        continue
                    if v is _DELETED:
                        result_keys.discard(k)
                    else:
                        result_keys.add(k)
        return sorted(result_keys)

    def begin(self) -> None:
        self._ensure_open()
        self._tx_stack.append({})

    def commit(self) -> None:
        self._ensure_open()
        if not self._tx_stack:
            raise RuntimeError("No active transaction to commit")
        top = self._tx_stack.pop()
        if self._tx_stack:
            self._tx_stack[-1].update(top)
            return

        ops: list[list[Any]] = []
        for k, v in top.items():
            if v is _DELETED:
                if k in self._data:
                    ops.append(["D", k])
            else:
                ops.append(["S", k, v])

        if ops:
            self._append_wal(ops)
            for k, v in top.items():
                if v is _DELETED:
                    self._data.pop(k, None)
                else:
                    self._data[k] = v

    def rollback(self) -> None:
        self._ensure_open()
        if not self._tx_stack:
            raise RuntimeError("No active transaction to rollback")
        self._tx_stack.pop()

    def compact(self) -> None:
        self._ensure_open()
        if self._tx_stack:
            raise RuntimeError("Cannot compact inside an active transaction")

        ops = [["S", k, v] for k, v in self._data.items()]
        record = _encode_record(ops) if ops else b""

        with open(self._tmp_path, "wb") as tmp_f:
            if record:
                tmp_f.write(record)
            tmp_f.flush()
            os.fsync(tmp_f.fileno())

        if self._wal is not None:
            self._wal.close()
            self._wal = None

        try:
            os.replace(self._tmp_path, self._wal_path)
            _fsync_dir(self._dir)
        finally:
            if not self._closed and self._wal is None:
                self._wal = open(self._wal_path, "ab")

    def close(self) -> None:
        if self._closed:
            return
        self._tx_stack.clear()
        self._closed = True
        if self._wal is not None:
            try:
                self._wal.close()
            finally:
                self._wal = None

    def __del__(self) -> None:
        wal = getattr(self, "_wal", None)
        if wal is not None:
            try:
                wal.close()
            except Exception:
                pass
            self._wal = None
