import copy
import json
import os
import struct
import zlib

MAGIC = b"KV1\n"
WAL_NAME = "wal.log"
SNAP_NAME = "snapshot.json"
TMP_NAME = "snapshot.tmp"
HEADER = struct.Struct(">QI")  # payload length, crc32


def _validate_key(key):
    if not isinstance(key, str) or key == "":
        raise ValueError("key must be a non-empty string")


def _validate_value(value, _seen=None):
    if _seen is None:
        _seen = set()
    if value is None or isinstance(value, (bool, int, float, str)):
        return
    if isinstance(value, list):
        if id(value) in _seen:
            raise TypeError("cyclic value")
        _seen.add(id(value))
        for item in value:
            _validate_value(item, _seen)
        _seen.discard(id(value))
        return
    if isinstance(value, dict):
        if id(value) in _seen:
            raise TypeError("cyclic value")
        _seen.add(id(value))
        for k, v in value.items():
            if not isinstance(k, str):
                raise TypeError("dict keys must be strings")
            _validate_value(v, _seen)
        _seen.discard(id(value))
        return
    raise TypeError(f"unsupported value type: {type(value).__name__}")


def _jsonable(value):
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise TypeError("non-finite float")
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    return value


class KVStore:
    def __init__(self, directory: str):
        self._closed = False
        self._dir = directory
        self._wal_path = os.path.join(directory, WAL_NAME)
        self._snap_path = os.path.join(directory, SNAP_NAME)
        self._tmp_path = os.path.join(directory, TMP_NAME)
        os.makedirs(directory, exist_ok=True)
        self._data = self._load_snapshot()
        self._replay_wal()
        # Remove leftover tmp from an interrupted compact
        try:
            os.remove(self._tmp_path)
        except FileNotFoundError:
            pass
        self._stack = []  # list of dict overlays (None = tombstone)
        self._wal = open(self._wal_path, "ab", buffering=0)

    # ---- recovery ----
    def _load_snapshot(self):
        if not os.path.exists(self._snap_path):
            return {}
        try:
            with open(self._snap_path, "rb") as f:
                raw = f.read()
            if not raw.startswith(MAGIC):
                return {}
            payload = raw[len(MAGIC):]
            obj = json.loads(payload.decode("utf-8"))
            if not isinstance(obj, dict):
                return {}
            result = {}
            for k, v in obj.items():
                _validate_value(v)
                result[k] = copy.deepcopy(v)
            return result
        except Exception:
            return {}

    def _replay_wal(self):
        if not os.path.exists(self._wal_path):
            return
        with open(self._wal_path, "rb") as f:
            raw = f.read()
        pos = 0
        good_end = 0
        while pos + HEADER.size <= len(raw):
            length, crc = HEADER.unpack_from(raw, pos)
            start = pos + HEADER.size
            end = start + length
            if end > len(raw) or length > 64 * 1024 * 1024:
                break
            payload = raw[start:end]
            if (zlib.crc32(payload) & 0xFFFFFFFF) != crc:
                break
            try:
                record = json.loads(payload.decode("utf-8"))
            except Exception:
                break
            if not self._apply_record(record):
                break
            pos = end
            good_end = end
        if good_end < len(raw):
            with open(self._wal_path, "r+b") as f:
                f.truncate(good_end)
                f.flush()
                os.fsync(f.fileno())

    def _apply_record(self, record):
        if not isinstance(record, dict):
            return False
        op = record.get("op")
        if op == "set":
            try:
                _validate_key(record["key"])
                _validate_value(record["value"])
            except Exception:
                return False
            self._data[record["key"]] = copy.deepcopy(record["value"])
            return True
        if op == "del":
            try:
                _validate_key(record["key"])
            except Exception:
                return False
            self._data.pop(record["key"], None)
            return True
        if op == "txn":
            ops = record.get("ops")
            if not isinstance(ops, list):
                return False
            # Validate all before applying anything
            for item in ops:
                if not isinstance(item, dict):
                    return False
                if item.get("op") == "set":
                    try:
                        _validate_key(item["key"])
                        _validate_value(item["value"])
                    except Exception:
                        return False
                elif item.get("op") == "del":
                    try:
                        _validate_key(item["key"])
                    except Exception:
                        return False
                else:
                    return False
            for item in ops:
                if item["op"] == "set":
                    self._data[item["key"]] = copy.deepcopy(item["value"])
                else:
                    self._data.pop(item["key"], None)
            return True
        return False

    # ---- persistence ----
    def _write_record(self, record):
        payload = json.dumps(record, ensure_ascii=False, separators=(",", ":"), sort_keys=False).encode("utf-8")
        frame = HEADER.pack(len(payload), zlib.crc32(payload) & 0xFFFFFFFF) + payload
        self._wal.write(frame)
        self._wal.flush()
        os.fsync(self._wal.fileno())

    # ---- helpers ----
    def _check_open(self):
        if self._closed:
            raise RuntimeError("store is closed")

    def _effective(self):
        result = dict(self._data)
        for overlay in self._stack:
            for k, v in overlay.items():
                if v is _TOMBSTONE:
                    result.pop(k, None)
                else:
                    result[k] = v
        return result

    def _visible_get(self, key, default):
        for overlay in reversed(self._stack):
            if key in overlay:
                value = overlay[key]
                return default if value is _TOMBSTONE else copy.deepcopy(value)
        if key in self._data:
            return copy.deepcopy(self._data[key])
        return default

    def _visible_exists(self, key):
        for overlay in reversed(self._stack):
            if key in overlay:
                return overlay[key] is not _TOMBSTONE
        return key in self._data

    # ---- public API ----
    def get(self, key, default=None):
        self._check_open()
        _validate_key(key)
        return self._visible_get(key, default)

    def set(self, key, value):
        self._check_open()
        _validate_key(key)
        _validate_value(value)
        value = _jsonable(copy.deepcopy(value))
        if self._stack:
            self._stack[-1][key] = value
        else:
            self._write_record({"op": "set", "key": key, "value": value})
            self._data[key] = copy.deepcopy(value)

    def delete(self, key):
        self._check_open()
        _validate_key(key)
        if not self._visible_exists(key):
            return False
        if self._stack:
            self._stack[-1][key] = _TOMBSTONE
        else:
            self._write_record({"op": "del", "key": key})
            self._data.pop(key, None)
        return True

    def keys(self, prefix: str = ""):
        self._check_open()
        return sorted(k for k in self._effective() if k.startswith(prefix))

    def begin(self):
        self._check_open()
        self._stack.append({})

    def commit(self):
        self._check_open()
        if not self._stack:
            raise RuntimeError("no open transaction")
        overlay = self._stack.pop()
        if self._stack:
            target = self._stack[-1]
            for k, v in overlay.items():
                target[k] = v
            return
        ops = []
        for k, v in overlay.items():
            if v is _TOMBSTONE:
                ops.append({"op": "del", "key": k})
            else:
                ops.append({"op": "set", "key": k, "value": v})
        if not ops:
            return
        self._write_record({"op": "txn", "ops": ops})
        for op in ops:
            if op["op"] == "set":
                self._data[op["key"]] = copy.deepcopy(op["value"])
            else:
                self._data.pop(op["key"], None)

    def rollback(self):
        self._check_open()
        if not self._stack:
            raise RuntimeError("no open transaction")
        self._stack.pop()

    def compact(self):
        self._check_open()
        if self._stack:
            raise RuntimeError("cannot compact inside a transaction")
        payload = json.dumps(self._data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        with open(self._tmp_path, "wb") as f:
            f.write(MAGIC + payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(self._tmp_path, self._snap_path)
        self._fsync_dir()
        # Truncate WAL; a crash here leaves snapshot + old WAL (idempotent replay)
        # or snapshot + empty WAL, both correct.
        self._wal.close()
        with open(self._wal_path, "wb") as f:
            f.flush()
            os.fsync(f.fileno())
        self._wal = open(self._wal_path, "ab", buffering=0)
        self._fsync_dir()

    def close(self):
        if self._closed:
            return
        self._stack = []
        try:
            self._wal.close()
        finally:
            self._closed = True

    def _fsync_dir(self):
        try:
            fd = os.open(self._dir, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError:
            pass


class _Tombstone:
    def __repr__(self):
        return "<tombstone>"


_TOMBSTONE = _Tombstone()
