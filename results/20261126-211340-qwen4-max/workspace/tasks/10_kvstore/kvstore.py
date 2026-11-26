"""Task 10: KV store with nested transactions, WAL and crash recovery.

Stdlib only (json, os, zlib). Storage layout inside `directory`:
  - data  : snapshot file, one JSON line {"data": {key: value}}
  - wal   : append-only journal; each durable change is one framed record:
            magic(4) + length(4, big endian) + crc32(4) + payload(JSON ops list)
            payload for a batch is {"ops": [["set", k, v] | ["del", k], ...]}

Recovery: apply snapshot, then replay only complete, CRC-valid WAL records;
the first torn/garbage record stops replay and the tail is truncated.
A batch (outer commit or single autocommit op) is one record -> all or nothing.

Compaction: write new snapshot to data.tmp (fsync), atomically os.replace over
data, fsync dir, then truncate WAL. Crash at any point yields either the old
snapshot + old WAL or the new snapshot + empty/old WAL — same content.
"""

import copy
import json
import os
import struct
import zlib

_MAGIC = b"KV01"
_HEADER = struct.Struct(">4sII")  # magic, payload length, crc32


def _validate_key(key):
    if not isinstance(key, str) or key == "":
        raise ValueError("key must be a non-empty string")


def _copy_value(value):
    """Deep-copy and validate JSON-serializability (strict: no NaN/Infinity,
    no non-string dict keys, no foreign types)."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise TypeError("value must be JSON-serializable")
        return value
    if isinstance(value, list):
        return [_copy_value(v) for v in value]
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if not isinstance(k, str):
                raise TypeError("dict keys must be strings")
            out[k] = _copy_value(v)
        return out
    raise TypeError("value must be JSON-serializable")


def _encode_record(ops):
    payload = json.dumps({"ops": ops}, ensure_ascii=False,
                         separators=(",", ":")).encode("utf-8")
    crc = zlib.crc32(payload) & 0xFFFFFFFF
    return _HEADER.pack(_MAGIC, len(payload), crc) + payload


def _read_snapshot(path):
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        return {}
    if not raw.strip():
        return {}
    obj = json.loads(raw.decode("utf-8"))
    return dict(obj["data"])


class KVStore:
    def __init__(self, directory: str):
        self._dir = directory
        os.makedirs(directory, exist_ok=True)
        self._data_path = os.path.join(directory, "data")
        self._tmp_path = os.path.join(directory, "data.tmp")
        self._wal_path = os.path.join(directory, "wal")
        self._closed = False
        self._txns = []  # stack of dicts: key -> value or _TOMBSTONE

        self._data = _read_snapshot(self._data_path)
        # leftover temp snapshot from a crashed compact is simply ignored
        try:
            os.unlink(self._tmp_path)
        except FileNotFoundError:
            pass
        self._recover_wal()
        self._wal = open(self._wal_path, "ab")

    # ---------- recovery ----------

    def _recover_wal(self):
        try:
            with open(self._wal_path, "rb") as f:
                blob = f.read()
        except FileNotFoundError:
            return
        pos = 0
        good_end = 0
        n = len(blob)
        pending = []  # replayed ops after the last compact marker
        while pos + _HEADER.size <= n:
            magic, length, crc = _HEADER.unpack_from(blob, pos)
            if magic != _MAGIC:
                break
            end = pos + _HEADER.size + length
            if end > n:
                break
            payload = blob[pos + _HEADER.size:end]
            if (zlib.crc32(payload) & 0xFFFFFFFF) != crc:
                break
            try:
                rec = json.loads(payload.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                break
            if "compact" in rec:
                # WAL was reset at this point; ops before the marker are
                # already in the snapshot. Only replay what came after.
                for op in pending:
                    if op[0] == "set":
                        self._data[op[1]] = op[2]
                    else:
                        self._data.pop(op[1], None)
                pending = []
            else:
                try:
                    ops = rec["ops"]
                except KeyError:
                    break
                pending.extend(ops)
            pos = end
            good_end = end
        for op in pending:
            if op[0] == "set":
                self._data[op[1]] = op[2]
            else:
                self._data.pop(op[1], None)
        if good_end < n:
            # drop torn/garbage tail so future appends stay parseable
            with open(self._wal_path, "r+b") as f:
                f.truncate(good_end)
                f.flush()
                os.fsync(f.fileno())

    # ---------- internals ----------

    _TOMBSTONE = object()

    def _check_open(self):
        if self._closed:
            raise RuntimeError("store is closed")

    def _append(self, ops):
        record = _encode_record(ops)
        self._wal.write(record)
        self._wal.flush()
        os.fsync(self._wal.fileno())

    def _lookup(self, key):
        """Return value or _TOMBSTONE or None-if-absent sentinel _MISSING."""
        for layer in reversed(self._txns):
            if key in layer:
                return layer[key]
        return self._data.get(key, _MISSING)

    def _write(self, key, entry):
        if self._txns:
            self._txns[-1][key] = entry
        else:
            if entry is _TOMBSTONE:
                self._data.pop(key, None)
                self._append([["del", key]])
            else:
                self._data[key] = entry
                self._append([["set", key, entry]])

    def _visible_keys(self):
        keys = set(self._data)
        for layer in self._txns:
            for k, entry in layer.items():
                if entry is _TOMBSTONE:
                    keys.discard(k)
                else:
                    keys.add(k)
        return keys

    # ---------- public API ----------

    def get(self, key: str, default=None):
        self._check_open()
        _validate_key(key)
        entry = self._lookup(key)
        if entry is _MISSING or entry is _TOMBSTONE:
            return copy.deepcopy(default)
        return copy.deepcopy(entry)

    def set(self, key: str, value) -> None:
        self._check_open()
        _validate_key(key)
        stored = _copy_value(value)  # validates before any mutation
        self._write(key, stored)

    def delete(self, key: str) -> bool:
        self._check_open()
        _validate_key(key)
        entry = self._lookup(key)
        existed = entry is not _MISSING and entry is not _TOMBSTONE
        if existed:
            self._write(key, _TOMBSTONE)
        return existed

    def keys(self, prefix: str = "") -> list:
        self._check_open()
        if not isinstance(prefix, str):
            raise ValueError("prefix must be a string")
        return sorted(k for k in self._visible_keys() if k.startswith(prefix))

    def begin(self) -> None:
        self._check_open()
        self._txns.append({})

    def commit(self) -> None:
        self._check_open()
        if not self._txns:
            raise RuntimeError("no open transaction")
        layer = self._txns.pop()
        if self._txns:
            self._txns[-1].update(layer)
            return
        # outermost commit: apply atomically as one WAL record
        ops = []
        for k, entry in layer.items():
            if entry is _TOMBSTONE:
                self._data.pop(k, None)
                ops.append(["del", k])
            else:
                self._data[k] = entry
                ops.append(["set", k, entry])
        if ops:
            self._append(ops)

    def rollback(self) -> None:
        self._check_open()
        if not self._txns:
            raise RuntimeError("no open transaction")
        self._txns.pop()

    def compact(self) -> None:
        self._check_open()
        if self._txns:
            raise RuntimeError("cannot compact inside a transaction")
        blob = json.dumps({"data": self._data}, ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8")
        with open(self._tmp_path, "wb") as f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        os.replace(self._tmp_path, self._data_path)
        dir_fd = os.open(self._dir, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
        # WAL now redundant: reset it, but keep a compact marker so that a
        # crash before the truncate replays nothing twice on the old WAL.
        self._wal.close()
        self._wal = open(self._wal_path, "wb")
        marker = json.dumps({"compact": 1}, separators=(",", ":")).encode("utf-8")
        crc = zlib.crc32(marker) & 0xFFFFFFFF
        self._wal.write(_HEADER.pack(_MAGIC, len(marker), crc) + marker)
        self._wal.flush()
        os.fsync(self._wal.fileno())

    def close(self) -> None:
        if self._closed:
            return
        self._txns.clear()  # open transactions roll back
        self._wal.close()
        self._closed = True


_MISSING = object()
_TOMBSTONE = KVStore._TOMBSTONE
