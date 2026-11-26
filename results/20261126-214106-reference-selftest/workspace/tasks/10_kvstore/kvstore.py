import copy
import json
import math
import os
import zlib

_DEL = object()


def _check_value(v):
    if v is None or isinstance(v, (bool, int, str)):
        return
    if isinstance(v, float):
        if not math.isfinite(v):
            raise TypeError("non-finite float")
        return
    if isinstance(v, list):
        for x in v:
            _check_value(x)
        return
    if isinstance(v, dict):
        for k, x in v.items():
            if not isinstance(k, str):
                raise TypeError("dict keys must be str")
            _check_value(x)
        return
    raise TypeError(f"unsupported type {type(v).__name__}")


def _check_key(k):
    if not isinstance(k, str) or not k:
        raise ValueError("key must be a non-empty string")


def _encode(ops):
    payload = json.dumps(ops, ensure_ascii=True, separators=(",", ":")).encode()
    crc = zlib.crc32(payload)
    return f"{len(payload)} {crc:08x} ".encode() + payload + b"\n"


def _read_records(path):
    """Yield (ops, end_offset) for each valid record; stop at first broken one."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        return
    pos = 0
    n = len(data)
    while pos < n:
        sp1 = data.find(b" ", pos, pos + 21)
        if sp1 < 0:
            return
        try:
            ln = int(data[pos:sp1])
        except ValueError:
            return
        sp2 = sp1 + 9
        if sp2 >= n or data[sp2:sp2 + 1] != b" ":
            return
        try:
            crc = int(data[sp1 + 1:sp2], 16)
        except ValueError:
            return
        start = sp2 + 1
        end = start + ln
        if end + 1 > n or data[end:end + 1] != b"\n":
            return
        payload = data[start:end]
        if zlib.crc32(payload) != crc:
            return
        try:
            ops = json.loads(payload)
        except ValueError:
            return
        pos = end + 1
        yield ops, pos


def _fsync_dir(d):
    try:
        fd = os.open(d, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


class KVStore:
    """Layout: snapshot file `data.snap` (single record: full state) + `wal.log`.
    compact(): write `data.snap.tmp`, fsync, rename over `data.snap`, then truncate WAL.
    Replaying WAL over a newer snapshot is idempotent (set/delete records), so a crash
    between rename and truncate is safe."""

    def __init__(self, directory):
        self.dir = directory
        os.makedirs(directory, exist_ok=True)
        self.snap = os.path.join(directory, "data.snap")
        self.wal = os.path.join(directory, "wal.log")
        tmp = self.snap + ".tmp"
        if os.path.exists(tmp):
            os.remove(tmp)
        self.data = {}
        for ops, _ in _read_records(self.snap):
            self.data = {}
            self._apply(ops)
            break
        good = 0
        for ops, end in _read_records(self.wal):
            self._apply(ops)
            good = end
        if os.path.exists(self.wal) and os.path.getsize(self.wal) != good:
            with open(self.wal, "r+b") as f:
                f.truncate(good)
                f.flush()
                os.fsync(f.fileno())
        self.f = open(self.wal, "ab")
        self.tx = []
        self.closed = False

    def _apply(self, ops):
        for op in ops:
            if op[0] == "s":
                self.data[op[1]] = op[2]
            else:
                self.data.pop(op[1], None)

    def _alive(self):
        if self.closed:
            raise RuntimeError("store is closed")

    def _write(self, ops):
        if not ops:
            return
        self.f.write(_encode(ops))
        self.f.flush()
        os.fsync(self.f.fileno())
        self._apply(ops)

    def _lookup(self, key):
        for layer in reversed(self.tx):
            if key in layer:
                return layer[key]
        return self.data.get(key, _DEL)

    def get(self, key, default=None):
        self._alive()
        _check_key(key)
        v = self._lookup(key)
        return default if v is _DEL else copy.deepcopy(v)

    def set(self, key, value):
        self._alive()
        _check_key(key)
        _check_value(value)
        value = json.loads(json.dumps(value))
        if self.tx:
            self.tx[-1][key] = value
        else:
            self._write([["s", key, value]])

    def delete(self, key):
        self._alive()
        _check_key(key)
        existed = self._lookup(key) is not _DEL
        if existed:
            if self.tx:
                self.tx[-1][key] = _DEL
            else:
                self._write([["d", key]])
        return existed

    def keys(self, prefix=""):
        self._alive()
        view = dict(self.data)
        for layer in self.tx:
            for k, v in layer.items():
                if v is _DEL:
                    view.pop(k, None)
                else:
                    view[k] = v
        return sorted(k for k in view if k.startswith(prefix))

    def begin(self):
        self._alive()
        self.tx.append({})

    def commit(self):
        self._alive()
        if not self.tx:
            raise RuntimeError("no transaction")
        layer = self.tx.pop()
        if self.tx:
            self.tx[-1].update(layer)
        else:
            self._write([["d", k] if v is _DEL else ["s", k, v] for k, v in layer.items()])

    def rollback(self):
        self._alive()
        if not self.tx:
            raise RuntimeError("no transaction")
        self.tx.pop()

    def compact(self):
        self._alive()
        if self.tx:
            raise RuntimeError("compact inside transaction")
        tmp = self.snap + ".tmp"
        with open(tmp, "wb") as f:
            f.write(_encode([["s", k, v] for k, v in self.data.items()]))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.snap)
        _fsync_dir(self.dir)
        self.f.close()
        with open(self.wal, "wb") as f:
            f.flush()
            os.fsync(f.fileno())
        _fsync_dir(self.dir)
        self.f = open(self.wal, "ab")

    def close(self):
        if self.closed:
            return
        self.tx = []
        self.f.close()
        self.closed = True
