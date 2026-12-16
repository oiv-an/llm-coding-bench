import json
import os
import struct
import zlib

MAGIC = b"KVL1"
HEADER_STRUCT = struct.Struct(">4sQI")
HEADER_SIZE = HEADER_STRUCT.size

_DELETED = object()


def _validate_value(value, path=None):
    if value is None or isinstance(value, (bool, int, float, str)):
        return
    if path is None:
        path = set()
    if isinstance(value, list):
        marker = id(value)
        if marker in path:
            raise TypeError("cyclic value")
        path.add(marker)
        try:
            for item in value:
                _validate_value(item, path)
        finally:
            path.remove(marker)
        return
    if isinstance(value, dict):
        marker = id(value)
        if marker in path:
            raise TypeError("cyclic value")
        path.add(marker)
        try:
            for key, item in value.items():
                if not isinstance(key, str):
                    raise TypeError("dict keys must be strings")
                _validate_value(item, path)
        finally:
            path.remove(marker)
        return
    raise TypeError("value is not JSON-serializable: %s" % type(value).__name__)


def _serialize(value):
    _validate_value(value)
    try:
        return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError) as exc:
        raise TypeError("value is not JSON-serializable") from exc


def _encode_record(record):
    payload = json.dumps(record, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("utf-8")
    crc = zlib.crc32(payload) & 0xFFFFFFFF
    return HEADER_STRUCT.pack(MAGIC, len(payload), crc) + payload


def _read_records(f, file_size):
    records = []
    offset = 0
    while True:
        if offset + HEADER_SIZE > file_size:
            break
        f.seek(offset)
        header = f.read(HEADER_SIZE)
        if len(header) != HEADER_SIZE:
            break
        magic, length, crc = HEADER_STRUCT.unpack(header)
        if magic != MAGIC:
            break
        end = offset + HEADER_SIZE + length
        if length > file_size - offset - HEADER_SIZE:
            break
        payload = f.read(length)
        if len(payload) != length:
            break
        if (zlib.crc32(payload) & 0xFFFFFFFF) != crc:
            break
        try:
            record = json.loads(payload.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            break
        if not isinstance(record, dict):
            break
        records.append(record)
        offset = end
    return records, offset


def _apply_record(data, record):
    op = record.get("op")
    if op == "set":
        data[record["key"]] = _serialize(record.get("value"))
    elif op == "delete":
        data.pop(record["key"], None)
    elif op == "snapshot":
        new_data = {}
        for key, value in record.get("entries", []):
            new_data[key] = _serialize(value)
        data.clear()
        data.update(new_data)
    elif op == "tx":
        for change in record.get("changes", []):
            if not change:
                continue
            if change[0] == "set":
                data[change[1]] = _serialize(change[2])
            elif change[0] == "del":
                data.pop(change[1], None)


class KVStore:
    def __init__(self, directory: str):
        self._directory = os.fspath(directory)
        os.makedirs(self._directory, exist_ok=True)
        self._wal_path = os.path.join(self._directory, "wal.log")
        self._tmp_path = os.path.join(self._directory, "wal.tmp")
        self._data = {}
        self._tx_stack = []
        self._closed = False
        self._file = None
        self._open_and_recover()

    def _open_and_recover(self):
        if os.path.exists(self._tmp_path):
            try:
                os.remove(self._tmp_path)
            except OSError:
                pass
        existed = os.path.exists(self._wal_path)
        f = open(self._wal_path, "r+b" if existed else "w+b")
        try:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            records, valid_offset = _read_records(f, size)
            for record in records:
                _apply_record(self._data, record)
            if valid_offset < size:
                f.truncate(valid_offset)
                f.flush()
                os.fsync(f.fileno())
            f.seek(0, os.SEEK_END)
        except Exception:
            f.close()
            raise
        self._file = f

    def _check_open(self):
        if self._closed:
            raise RuntimeError("store is closed")

    def _append(self, record):
        raw = _encode_record(record)
        self._file.seek(0, os.SEEK_END)
        self._file.write(raw)
        self._file.flush()
        os.fsync(self._file.fileno())

    @staticmethod
    def _check_key(key):
        if not isinstance(key, str) or key == "":
            raise ValueError("key must be a non-empty string")

    def _lookup(self, key):
        for level in reversed(self._tx_stack):
            if key in level:
                value = level[key]
                if value is _DELETED:
                    return False, None
                return True, value
        if key in self._data:
            return True, self._data[key]
        return False, None

    def get(self, key: str, default=None):
        self._check_open()
        self._check_key(key)
        found, text = self._lookup(key)
        if not found:
            return default
        return json.loads(text)

    def set(self, key: str, value) -> None:
        self._check_open()
        self._check_key(key)
        text = _serialize(value)
        if self._tx_stack:
            self._tx_stack[-1][key] = text
            return
        record = {"op": "set", "key": key, "value": json.loads(text)}
        self._append(record)
        self._data[key] = text

    def delete(self, key: str) -> bool:
        self._check_open()
        self._check_key(key)
        found, _ = self._lookup(key)
        if not found:
            return False
        if self._tx_stack:
            self._tx_stack[-1][key] = _DELETED
            return True
        self._append({"op": "delete", "key": key})
        self._data.pop(key, None)
        return True

    def keys(self, prefix: str = "") -> list:
        self._check_open()
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string")
        visible = set()
        for key in self._data:
            if key.startswith(prefix):
                visible.add(key)
        for level in self._tx_stack:
            for key, value in level.items():
                if not key.startswith(prefix):
                    continue
                if value is _DELETED:
                    visible.discard(key)
                else:
                    visible.add(key)
        return sorted(visible)

    def begin(self) -> None:
        self._check_open()
        self._tx_stack.append({})

    def commit(self) -> None:
        self._check_open()
        if not self._tx_stack:
            raise RuntimeError("no active transaction")
        changes = self._tx_stack[-1]
        if len(self._tx_stack) > 1:
            self._tx_stack.pop()
            outer = self._tx_stack[-1]
            for key, value in changes.items():
                outer[key] = value
            return
        if changes:
            operations = []
            for key, value in changes.items():
                if value is _DELETED:
                    operations.append(["del", key])
                else:
                    operations.append(["set", key, json.loads(value)])
            self._append({"op": "tx", "changes": operations})
            for key, value in changes.items():
                if value is _DELETED:
                    self._data.pop(key, None)
                else:
                    self._data[key] = value
        self._tx_stack.pop()

    def rollback(self) -> None:
        self._check_open()
        if not self._tx_stack:
            raise RuntimeError("no active transaction")
        self._tx_stack.pop()

    def compact(self) -> None:
        self._check_open()
        if self._tx_stack:
            raise RuntimeError("cannot compact inside a transaction")
        entries = [[key, json.loads(text)] for key, text in self._data.items()]
        raw = _encode_record({"op": "snapshot", "entries": entries})
        tmp = open(self._tmp_path, "wb")
        try:
            tmp.write(raw)
            tmp.flush()
            os.fsync(tmp.fileno())
        finally:
            tmp.close()
        self._file.close()
        self._file = None
        try:
            os.replace(self._tmp_path, self._wal_path)
        except Exception:
            self._file = open(self._wal_path, "r+b")
            self._file.seek(0, os.SEEK_END)
            raise
        try:
            dir_fd = os.open(self._directory, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            pass
        self._file = open(self._wal_path, "r+b")
        self._file.seek(0, os.SEEK_END)

    def close(self) -> None:
        if self._closed:
            return
        self._tx_stack.clear()
        if self._file is not None:
            try:
                self._file.close()
            finally:
                self._file = None
        self._closed = True

    def __del__(self):
        try:
            if not getattr(self, "_closed", True) and getattr(self, "_file", None) is not None:
                self._file.close()
        except Exception:
            pass
