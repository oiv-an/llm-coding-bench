#!/usr/bin/env python3
"""KV store with nested transactions and crash-safe WAL recovery (task 10).

Storage layout inside `directory` (created if missing):
  data.json  full snapshot; written ONLY by compact(), via tmp file + fsync + os.replace (atomic)
  wal.log    append-only journal, one JSON record per '\\n'-terminated line:
             {"ops": [["set", key, value] | ["del", key], ...]}

Crash safety:
- Every durable change is ONE complete line written with flush()+os.fsync() before the
  method returns. A kill mid-append leaves either no trailing newline or a partially
  serialized JSON object; json.dumps never emits literal newlines inside records, so
  recovery (line-scan + parse) discards such torn tails entirely and keeps everything
  before them. Garbage appended at EOF fails parsing the same way.
- An outer commit writes ALL of its changes as a single record, therefore applying it
  is all-or-nothing: never partially.
- compact(): (1) write new snapshot to data.json.tmp, fsync, os.replace onto data.json;
  (2) rewrite wal.log as ONE record describing the current state (tmp+fsync+replace).
  Kill anywhere between the steps leaves either the old pair or a mix whose replay is
  content-identical: WAL ops are absolute set/del per key, so re-applying the historical
  sequence on top of its own final snapshot reproduces exactly that snapshot. A kill
  before step (2)'s rename keeps the OLD wal paired with the NEW data.json (handled by
  the same argument) or both old files if even earlier.

No sqlite3/shelve/dbm/pickle: values are validated as JSON-safe and deep-copied with a
hand-written recursive copy; `get` returns copies so neither side can alias storage.
"""

from __future__ import annotations

import json
import math
import os


class _DeleteSentinel:
    """Marks 'key deleted' inside a transaction buffer (None is a legal value)."""
    __slots__ = ()

    def __repr__(self):
        return "<DELETE>"


_DELETE = _DeleteSentinel()


def _deep_copy(v):
    """Recursive deep copy of JSON-safe structures without pickle."""
    if isinstance(v, dict):
        return {k: _deep_copy(val) for k, val in v.items()}
    if isinstance(v, list):
        return [_deep_copy(x) for x in v]
    return v  # None/bool/int/float/str are immutable


def _is_json_safe(v) -> bool:
    """None, bool, int, finite float, str, list and dict with str keys only (recursive)."""
    if v is None or isinstance(v, bool):
        return True
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return math.isfinite(v)          # NaN/Infinity are not valid JSON values
    if isinstance(v, str):
        return True
    if isinstance(v, list):
        return all(_is_json_safe(x) for x in v)
    if isinstance(v, dict):
        return all(isinstance(k, str) and _is_json_safe(val) for k, val in v.items())
    return False


class KVStore:
    WAL_NAME = "wal.log"
    DATA_NAME = "data.json"

    def __init__(self, directory: str):
        self.dir = os.fspath(directory)
        os.makedirs(self.dir, exist_ok=True)            # create if it does not exist
        self.data_path = os.path.join(self.dir, self.DATA_NAME)
        self.wal_path = os.path.join(self.dir, self.WAL_NAME)

        self._data: dict = {}                           # committed state visible when no tx open
        self._tx_stack: list[dict] = []                 # one buffer per open transaction level
        self._closed = False

        self._load()                                    # crash-safe recovery

    # ------------------------------------------------------------------ guards

    def _require_open(self):
        if self._closed:
            raise RuntimeError("KVStore is closed")

    @staticmethod
    def _check_key(key) -> str:
        if not isinstance(key, str) or key == "":
            raise ValueError("key must be a non-empty string")
        return key

    # ------------------------------------------------------------------ loading

    def _load(self):
        """Recover committed state: snapshot base + replay of complete WAL records.

        The scan stops at the first line that is missing its terminating newline or fails
        to parse/validate as a record; everything from there on (torn write, garbage) is
        ignored completely while all earlier durable changes stay applied."""
        if os.path.exists(self.data_path):
            try:
                with open(self.data_path, "rb") as f:
                    raw = f.read()
                snap = json.loads(raw.decode("utf-8")) if raw.strip() else {}
                if isinstance(snap, dict):
                    self._data = {k: _deep_copy(v) for k, v in snap.items()
                                  if isinstance(k, str)}
            except Exception:
                # A half-written snapshot cannot normally exist (atomic rename), but an
                # already-corrupt file must never break opening: fall back to WAL-only.
                self._data = {}

        if not os.path.exists(self.wal_path):
            return
        try:
            with open(self.wal_path, "rb") as f:
                blob = f.read()
        except OSError:
            return
        pos, n = 0, len(blob)
        while pos < n:
            nl = blob.find(b"\n", pos)
            if nl == -1:                                # torn last line (kill mid-append) -> drop it all
                break
            try:
                rec = json.loads(blob[pos:nl].decode("utf-8"))
            except Exception:                           # garbage / truncated JSON at this offset
                break                                   # keep every record before this point
            pos = nl + 1
            self._apply_record(rec)

    def _apply_record(self, rec):
        """Validate an entire WAL record first (all-or-nothing), then apply it in order."""
        if not isinstance(rec, dict):
            return                                      # unexpected shape: skip this record
        ops = rec.get("ops")
        if not isinstance(ops, list):
            return
        for item in ops:                                # validation pass over the whole record
            if not isinstance(item, list) or len(item) == 0 or len(item) > 3:
                return                                  # malformed entry shape -> reject record
            op, key = item[0], item[1]
            value = item[2] if len(item) == 3 else None
            if op == "set":
                if not isinstance(key, str) or not key or not _is_json_safe(value):
                    return
            elif op == "del":
                if not isinstance(key, str) or not key:
                    return
            else:
                return                                  # unknown op kind -> reject the record
        for item in ops:                                # apply pass (single process; no interleaving)
            op, key = item[0], item[1]
            if op == "set":
                val = item[2]                           # per-item value (never reuse a stale variable)
                self._data[key] = _deep_copy(val)
            else:
                self._data.pop(key, None)

    # ------------------------------------------------------------------- views

    def _view(self) -> dict:
        """Effective state: committed data with all open transaction buffers overlaid.

        Buffers map key -> value or _DELETE (tombstone). Innermost level wins per key."""
        view = dict(self._data)
        for buf in self._tx_stack:                      # outermost .. innermost
            for k, v in buf.items():
                if isinstance(v, _DeleteSentinel):
                    view.pop(k, None)
                else:
                    view[k] = v
        return view

    def _visible_get(self, key):
        """Return the stored object (NOT a copy) or raise KeyError; tx-aware."""
        # Fast path for the overwhelmingly common case with no transactions.
        if not self._tx_stack:
            return self._data[key]
        view = self._view()
        return view[key]

    # -------------------------------------------------------- transaction context manager

    def _transaction(self):
        """Context manager around a single transaction (outer or nested)."""
        outer = self

        class _TxContext:
            def __enter__(self_inner):
                outer.begin()
                return outer

            def __exit__(self_inner, exc_type, exc, tb):
                if exc_type is None:
                    outer.commit()
                else:
                    try:
                        outer.rollback()                 # a failed block rolls its level back
                    except Exception:
                        pass                             # keep the original exception propagating
                return False

        return _TxContext()

    def transaction(self):
        """``with store.transaction():`` opens one tx, commits on clean exit, rolls back on error."""
        self._require_open()
        return self._transaction()

    # ---------------------------------------------------------------------- API

    def get(self, key: str, default=None):
        """Deep copy of the visible value for `key`, or `default` if absent."""
        self._require_open()
        k = self._check_key(key)
        try:
            val = self._visible_get(k)
        except KeyError:
            return default
        return _deep_copy(val)                          # callers may mutate the result freely

    def set(self, key: str, value) -> None:
        """Store `value` (JSON-safe only). Outside transactions it is durable on return;
        inside one it becomes visible immediately and hits disk at the outer commit."""
        self._require_open()
        k = self._check_key(key)
        if not _is_json_safe(value):
            raise TypeError("value must be JSON-serializable")

        copied = _deep_copy(value)                      # isolate storage from caller mutations
        if self._tx_stack:
            self._tx_stack[-1][k] = copied              # buffer for later commit/rollback
            return
        # No open transaction: durable immediately (record written + fsynced BEFORE memory update,
        # so a crash before durability leaves the old state intact on reopen).
        self._write_ops([("set", k, copied)])

    def delete(self, key: str) -> bool:
        """Delete `key`; True if it was visible (committed or through open txs), else False."""
        self._require_open()
        k = self._check_key(key)
        try:
            self._visible_get(k)                        # existence check honors tx overlays
            existed = True
        except KeyError:
            existed = False

        if self._tx_stack:
            self._tx_stack[-1][k] = _DELETE             # tombstone inside the buffer
            return existed
        if existed:
            self._write_ops([("del", k)])               # durable delete on return
        else:
            pass                                        # nothing to write; still returns False
        return existed

    def keys(self, prefix: str = "") -> list[str]:
        """Sorted visible keys starting with `prefix` (transaction-aware)."""
        self._require_open()
        if not isinstance(prefix, str):
            raise ValueError("prefix must be a string")
        out = [k for k in self._view() if k.startswith(prefix)]
        out.sort()
        return out

    # ------------------------------------------------------------- transactions

    def begin(self) -> None:
        """Open another transaction level (nesting to any depth is allowed)."""
        self._require_open()
        self._tx_stack.append({})

    def commit(self) -> None:
        """Commit the innermost open transaction.

        Nested commit moves its changes into the parent buffer — no disk I/O. Committing
        the outermost level writes ALL of its accumulated changes as ONE WAL record and
        fsyncs before returning, making them permanent atomically. RuntimeError without
        an open transaction."""
        self._require_open()
        if not self._tx_stack:
            raise RuntimeError("commit() with no open transaction")

        level = self._tx_stack.pop()                    # innermost buffer being committed
        if not level:
            return                                      # empty tx: nothing to merge or persist

        if self._tx_stack:                              # parent exists -> pure memory merge up
            parent = self._tx_stack[-1]
            for k, v in level.items():
                parent[k] = v                           # values and tombstones propagate as-is
            return

        # Outermost commit: materialize exactly this buffer's net changes as one atomic record.
        ops = []
        for k, v in level.items():                      # dict keeps last-write-per-key semantics
            if isinstance(v, _DeleteSentinel):
                ops.append(("del", k))
            else:
                ops.append(("set", k, v))               # already an isolated copy made at set() time
        self._write_ops(ops)                            # single record + fsync => all-or-nothing

    def rollback(self) -> None:
        """Discard only the current (innermost) transaction; parent buffers are untouched.

        RuntimeError without an open transaction."""
        self._require_open()
        if not self._tx_stack:
            raise RuntimeError("rollback() with no open transaction")
        self._tx_stack.pop()                            # dropping the buffer loses its changes only

    def compact(self) -> None:
        """Rewrite storage so disk usage is proportional to CURRENT data, not history.

        Forbidden inside any transaction (RuntimeError). Ordered for crash safety:
        snapshot first (atomic rename), journal second; see module docstring for why a kill
        between the two steps still recovers content-identical state."""
        self._require_open()
        if self._tx_stack:
            raise RuntimeError("compact() is not allowed inside a transaction")

        # 1) New snapshot via temp file + fsync + atomic replace. Old data.json stays fully
        #    valid until the instant of os.replace, so readers never see a partial snapshot.
        tmp = self.data_path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(json.dumps(self._data, ensure_ascii=False).encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.data_path)

        # 2) Journal reduced to a single record describing the current state. Before this
        #    rename completes an old-WAL/new-snapshot pairing may exist on disk; replaying
        #    absolute set/del history over its own final snapshot reproduces that snapshot
        #    exactly (see module docstring), so no data is lost or corrupted either way.
        wal_tmp = self.wal_path + ".tmp"
        record = {"ops": [["set", k, _deep_copy(v)] for k, v in sorted(self._data.items())]}
        with open(wal_tmp, "wb") as f:
            f.write((json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(wal_tmp, self.wal_path)

    def close(self) -> None:
        """Roll back all open transactions (nothing of theirs was ever persisted) and mark
        the store closed. Repeated calls are allowed; every other method then raises
        RuntimeError."""
        if self._closed:
            return                                      # idempotent per spec ("кроме повторного close")
        self._tx_stack.clear()                          # equivalent to rolling back each level outward-in
        self._closed = True

    # ------------------------------------------------------------ persistence core

    def _write_ops(self, ops):
        """Append one atomic record and fsync BEFORE updating in-memory state."""
        if not ops:
            return
        # 'del' entries may be 2-tuples (no value) or 3-tuples; serialize uniformly as triples.
        norm_ops = [(item[0], item[1], None if len(item) == 2 else item[2]) for item in ops]
        rec = {"ops": [[op, k, None if op == "del" else _deep_copy(v)] for op, k, v in norm_ops]}
        line = (json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8")

        with open(self.wal_path, "ab") as f:            # append-only; existing content untouched
            f.write(line)
            f.flush()                                   # user space -> kernel
            os.fsync(f.fileno())                        # kernel -> stable storage before we return

        for op, k, v in norm_ops:                       # memory reflects durability only after fsync
            if op == "set":
                self._data[k] = _deep_copy(v)
            else:
                self._data.pop(k, None)


# ------------------------------------------------------------------------ smoke test

if __name__ == "__main__":
    import sys
    import tempfile
    d = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="kvdemo_")
    store = KVStore(d)
    store.set("a", {"x": [1, 2]})
    store.begin()
    store.set("b", 5)                                   # visible inside tx only so far
    assert sorted(store.keys()) == ["a", "b"] and store.get("b") == 5
    store.commit()                                      # outermost -> one WAL record + fsync
    print("after commit:", {k: store.get(k) for k in store.keys()})
    store.close()

    reopened = KVStore(d)                               # recovery sees exactly committed state
    print("reopened keys:", reopened.keys())
    assert reopened.get("a") == {"x": [1, 2]} and reopened.get("b") == 5
    reopened.close()
    print("smoke test OK;", d)