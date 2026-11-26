"""Durable key-value store: write-ahead log, nested transactions, crash recovery.

On-disk layout (inside `directory`):
    kv.log      append-only journal, one record per line
    kv.log.tmp  temporary file used only while compact() runs

Record line:  <crc32 of payload, 8 lowercase hex> <space> <payload: ASCII JSON> \n
Payload kinds:
    {"op":"set","k":KEY,"v":VALUE}
    {"op":"del","k":KEY}
    {"op":"batch","ops":[["s",KEY,VALUE],["d",KEY],...]}   one outer commit, atomic
    {"op":"snap","data":{KEY:VALUE,...}}                     full state (after compact)

A record counts only if it is complete (ends with "\\n"), its CRC matches and its JSON
is valid. Recovery stops at the first bad record and truncates the file there, so a
torn write or trailing garbage is discarded entirely and later appends stay readable.
compact() writes the snapshot to kv.log.tmp, fsyncs it and atomically renames it over
kv.log, so a crash leaves either the old or the new journal (same content).
"""
import json
import math
import os
import zlib

LOG_NAME = "kv.log"
TMP_NAME = "kv.log.tmp"

_TOMBSTONE = object()


def _dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def _validate(value, path_ids=None):
    """Raise TypeError unless value is a JSON-storable tree of allowed types."""
    if value is None or isinstance(value, (bool, str)):
        return
    if isinstance(value, int):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise TypeError("NaN and infinity cannot be stored")
        return
    if isinstance(value, (list, dict)):
        if path_ids is None:
            path_ids = set()
        vid = id(value)
        if vid in path_ids:
            raise TypeError("circular reference cannot be stored")
        path_ids.add(vid)
        try:
            if isinstance(value, list):
                for item in value:
                    _validate(item, path_ids)
            else:
                for k, v in value.items():
                    if not isinstance(k, str):
                        raise TypeError("dict keys must be strings")
                    _validate(v, path_ids)
        finally:
            path_ids.discard(vid)
        return
    raise TypeError(f"value of type {type(value).__name__} cannot be stored")


def _serialize_value(value) -> str:
    try:
        _validate(value)
        return _dumps(value)
    except TypeError:
        raise
    except (ValueError, RecursionError, OverflowError) as e:
        raise TypeError(f"value cannot be stored: {e}") from None


def _check_key(key):
    if not isinstance(key, str) or key == "":
        raise ValueError("key must be a non-empty string")


def _frame(payload: str) -> bytes:
    data = payload.encode("ascii")
    return b"%08x " % (zlib.crc32(data) & 0xFFFFFFFF) + data + b"\n"


def _fsync_dir(directory):
    try:
        fd = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


class KVStore:
    def __init__(self, directory: str):
        self._closed = True
        self._dir = os.path.abspath(directory)
        os.makedirs(self._dir, exist_ok=True)
        self._log_path = os.path.join(self._dir, LOG_NAME)
        self._tmp_path = os.path.join(self._dir, TMP_NAME)

        # an interrupted compact() leaves only an unused temp file behind
        if os.path.exists(self._tmp_path):
            os.unlink(self._tmp_path)

        self._data = {}  # key -> serialized JSON value (str)
        self._tx = []  # stack of {key: serialized value | _TOMBSTONE}
        valid_end = self._recover()

        self._fd = os.open(self._log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        size = os.fstat(self._fd).st_size
        if size != valid_end:
            os.ftruncate(self._fd, valid_end)
            os.fsync(self._fd)
        self._size = valid_end
        _fsync_dir(self._dir)
        self._closed = False

    # ------------------------------------------------------------------ recovery
    def _recover(self) -> int:
        try:
            with open(self._log_path, "rb") as f:
                raw = f.read()
        except FileNotFoundError:
            return 0
        pos = 0
        n = len(raw)
        while pos < n:
            nl = raw.find(b"\n", pos)
            if nl < 0:
                break  # torn tail
            line = raw[pos:nl]
            record = self._parse_line(line)
            if record is None or not self._apply_record(record):
                break
            pos = nl + 1
        return pos

    @staticmethod
    def _parse_line(line: bytes):
        if len(line) < 10 or line[8:9] != b" ":
            return None
        head = line[:8]
        try:
            text = head.decode("ascii")
        except UnicodeDecodeError:
            return None
        if any(c not in "0123456789abcdef" for c in text):
            return None
        payload = line[9:]
        if int(text, 16) != (zlib.crc32(payload) & 0xFFFFFFFF):
            return None
        try:
            obj = json.loads(payload.decode("ascii"))
        except (UnicodeDecodeError, ValueError, RecursionError):
            return None
        return obj if isinstance(obj, dict) else None

    def _apply_record(self, rec) -> bool:
        """Apply a decoded record to self._data; return False if it is malformed."""
        try:
            op = rec.get("op")
            if op == "set":
                key = rec["k"]
                if not isinstance(key, str) or not key or "v" not in rec:
                    return False
                self._data[key] = _dumps(rec["v"])
            elif op == "del":
                key = rec["k"]
                if not isinstance(key, str) or not key:
                    return False
                self._data.pop(key, None)
            elif op == "batch":
                ops = rec["ops"]
                if not isinstance(ops, list):
                    return False
                staged = []
                for item in ops:
                    if not isinstance(item, list) or not item:
                        return False
                    if item[0] == "s" and len(item) == 3 and isinstance(item[1], str) and item[1]:
                        staged.append((item[1], _dumps(item[2])))
                    elif item[0] == "d" and len(item) == 2 and isinstance(item[1], str) and item[1]:
                        staged.append((item[1], _TOMBSTONE))
                    else:
                        return False
                for key, val in staged:
                    if val is _TOMBSTONE:
                        self._data.pop(key, None)
                    else:
                        self._data[key] = val
            elif op == "snap":
                data = rec["data"]
                if not isinstance(data, dict):
                    return False
                new = {}
                for key, val in data.items():
                    if not key:
                        return False
                    new[key] = _dumps(val)
                self._data = new
            else:
                return False
        except (KeyError, TypeError, ValueError, RecursionError):
            return False
        return True

    # ------------------------------------------------------------------ writing
    def _append(self, payload: str):
        line = _frame(payload)
        try:
            view = memoryview(line)
            while view:
                written = os.write(self._fd, view)
                view = view[written:]
            os.fsync(self._fd)
        except BaseException:
            # drop a partially written record so later appends stay reachable
            try:
                os.ftruncate(self._fd, self._size)
            except OSError:
                pass
            raise
        self._size += len(line)

    # ------------------------------------------------------------------ helpers
    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("store is closed")

    def _lookup(self, key):
        """Serialized visible value or None."""
        for layer in reversed(self._tx):
            if key in layer:
                val = layer[key]
                return None if val is _TOMBSTONE else val
        return self._data.get(key)

    # ------------------------------------------------------------------ public API
    def get(self, key: str, default=None):
        self._ensure_open()
        _check_key(key)
        val = self._lookup(key)
        if val is None:
            return default
        return json.loads(val)

    def set(self, key: str, value) -> None:
        self._ensure_open()
        _check_key(key)
        serialized = _serialize_value(value)
        if self._tx:
            self._tx[-1][key] = serialized
            return
        self._append('{"op":"set","k":' + _dumps(key) + ',"v":' + serialized + "}")
        self._data[key] = serialized

    def delete(self, key: str) -> bool:
        self._ensure_open()
        _check_key(key)
        if self._tx:
            if self._lookup(key) is None:
                return False
            self._tx[-1][key] = _TOMBSTONE
            return True
        if key not in self._data:
            return False
        self._append('{"op":"del","k":' + _dumps(key) + "}")
        del self._data[key]
        return True

    def keys(self, prefix: str = "") -> list:
        self._ensure_open()
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string")
        visible = {k for k in self._data if k.startswith(prefix)}
        for layer in self._tx:
            for k, v in layer.items():
                if k.startswith(prefix):
                    if v is _TOMBSTONE:
                        visible.discard(k)
                    else:
                        visible.add(k)
        return sorted(visible)

    def begin(self) -> None:
        self._ensure_open()
        self._tx.append({})

    def commit(self) -> None:
        self._ensure_open()
        if not self._tx:
            raise RuntimeError("no open transaction")
        if len(self._tx) > 1:
            top = self._tx.pop()
            self._tx[-1].update(top)
            return
        layer = self._tx[0]
        parts = []
        changes = []
        for key, val in layer.items():
            if val is _TOMBSTONE:
                if key in self._data:
                    parts.append('["d",' + _dumps(key) + "]")
                    changes.append((key, val))
            else:
                parts.append('["s",' + _dumps(key) + "," + val + "]")
                changes.append((key, val))
        if parts:
            self._append('{"op":"batch","ops":[' + ",".join(parts) + "]}")
        self._tx.pop()
        for key, val in changes:
            if val is _TOMBSTONE:
                self._data.pop(key, None)
            else:
                self._data[key] = val

    def rollback(self) -> None:
        self._ensure_open()
        if not self._tx:
            raise RuntimeError("no open transaction")
        self._tx.pop()

    def compact(self) -> None:
        self._ensure_open()
        if self._tx:
            raise RuntimeError("cannot compact inside a transaction")
        body = ",".join(_dumps(k) + ":" + v for k, v in self._data.items())
        line = _frame('{"op":"snap","data":{' + body + "}}")
        tmp_fd = os.open(self._tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
        try:
            try:
                view = memoryview(line)
                while view:
                    written = os.write(tmp_fd, view)
                    view = view[written:]
                os.fsync(tmp_fd)
            finally:
                os.close(tmp_fd)
            os.replace(self._tmp_path, self._log_path)
        except BaseException:
            try:
                os.unlink(self._tmp_path)
            except OSError:
                pass
            raise
        _fsync_dir(self._dir)
        old_fd = self._fd
        self._fd = os.open(self._log_path, os.O_WRONLY | os.O_APPEND, 0o644)
        self._size = len(line)
        os.close(old_fd)

    def close(self) -> None:
        if self._closed:
            return
        self._tx.clear()
        self._closed = True
        try:
            os.close(self._fd)
        except OSError:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False
