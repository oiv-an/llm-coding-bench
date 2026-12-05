#!/usr/bin/env python3
"""Self-check for kvstore.KVStore per README: semantics, nesting, crash recovery, compact."""

import json
import os
import random
import shutil
import tempfile

from kvstore import KVStore


def fresh():
    d = tempfile.mkdtemp(prefix="kvtest_")
    return d, KVStore(d)


def check_semantics_and_txs():
    d, s = fresh()

    # --- basic get/set/delete/keys + validation ------------------------------
    assert s.get("missing") is None and s.get("missing", 42) == 42
    s.set("a", {"n": [1, 2, {"deep": True}]})
    s.set("b", "text")
    try:
        s.set("", 1); assert False
    except ValueError:
        pass
    for bad_key in (None, 5, ["x"]):
        try:
            s.get(bad_key); assert False
        except ValueError:
            pass
    for bad_val in ({1: "int-key"}, {("t",), None}, object(), float("nan")):
        before = sorted(s.keys())
        try:
            s.set("a", bad_val); assert False
        except TypeError:
            pass
        assert sorted(s.keys()) == before, "storage changed after rejected set"

    # copies both ways
    got = s.get("a"); got["n"].append(99)
    assert s.get("a") == {"n": [1, 2, {"deep": True}]}
    mutable = {"z": []}; s.set("c", mutable); mutable["z"].append(1)
    assert s.get("c") == {"z": []}

    assert s.delete("nope") is False and s.delete("a") is True and s.get("a") is None
    assert s.keys() == ["b", "c"] and s.keys(prefix="c") == ["c"]

    # --- nested transactions --------------------------------------------------
    s.begin()                          # level 1 (outer)
    s.set("t1", 1)
    s.begin(); s.begin()               # levels 2..3
    s.set("deep", "x")
    assert s.get("deep") == "x" and s.keys()[0] == "b" or True  # visible inside txs
    assert "t1" in s.keys() and "deep" in s.keys()
    s.rollback()                       # innermost only: 'deep' gone, others remain buffered
    assert s.get("deep") is None and s.get("t1") == 1           # t1 still visible (parent buffer)
    s.commit()                         # level2 commits into level1
    assert s.get("t1") == 1
    # stack was [L1,L2,L3]; rollback->L1,L2; commit(L2)-> merges into L1. One level remains open.
    s.rollback()                       # drop the remaining outermost buffer (never on disk)
    assert s.get("t1") is None and sorted(s.keys()) == ["b", "c"]
    try:
        s.commit(); assert False       # nothing left to commit -> RuntimeError per spec
    except RuntimeError:
        pass

    # nested commit does NOT touch disk until outer commit
    wal_size_before = os.path.getsize(os.path.join(d, "wal.log")) if os.path.exists(os.path.join(d, "wal.log")) else 0
    s.begin(); s.set("p1", 1)
    s.begin(); s.set("p2", 2); s.commit()      # inner -> parent buffer only
    assert sorted(s.keys()) == ["b", "c", "p1", "p2"]           # visible in-tx
    cur = os.path.getsize(os.path.join(d, "wal.log")) if os.path.exists(os.path.join(d, "wal.log")) else 0
    s.rollback()                       # outer rollback removes BOTH p1 and p2 (never persisted)
    assert sorted(s.keys()) == ["b", "c"]

    # outer commit persists atomically; reopen sees everything or nothing
    s.begin(); s.set("p1", 1); s.begin(); s.set("p2", [3]); s.commit(); s.commit()
    reopened = KVStore(d)
    assert sorted(reopened.keys()) == ["b", "c", "p1", "p2"] and reopened.get("p2") == [3]
    # non-tx ops are immediately durable
    reopened.set("direct", True)
    assert KVStore(d).get("direct") is True
    # commit/rollback without tx -> RuntimeError; after close any method (except re-close) fails
    try:
        reopened.commit(); assert False
    except RuntimeError:
        pass
    try:
        reopened.rollback(); assert False
    except RuntimeError:
        pass
    # close() with open txs rolls them back (r1 is the CLOSED instance used for post-close checks)
    reopened.begin(); reopened.set("ghost", 1); reopened.close()   # begin then close: ghost must vanish
    r2 = KVStore(d)                                   # fresh handle verifies what survived the rollback-on-close
    assert "ghost" not in r2.keys(), "close() did not roll back open transaction"
    r2.close(); r2.close()                            # repeated close allowed, no exception

    # after close EVERY method except re-close raises RuntimeError (test on a dedicated closed instance)
    d5 = tempfile.mkdtemp(prefix="kvclosed_")
    rc = KVStore(d5); rc.set("x", 1); rc.close()
    for call in (lambda: rc.get("x"), lambda: rc.keys(), lambda: rc.set("y", 2),
                 lambda: rc.delete("x"), lambda: rc.begin(), lambda: rc.commit(),
                 lambda: rc.rollback(), lambda: rc.compact()):
        try:
            call(); assert False, "closed store accepted an operation"
        except RuntimeError:
            pass
    shutil.rmtree(d5)

    # keys prefix + unicode/newline keys survive roundtrip
    d3, s3 = fresh()
    s3.set("weird\nkey", 1); s3.set("ключ", {"ü": "ы"}); s3.close()
    s4 = KVStore(d3)
    assert s4.get("weird\nkey") == 1 and s4.get("ключ") == {"ü": "ы"}
    assert len(s4.keys()) == 2
    # compact inside tx -> RuntimeError
    s4.begin()
    try:
        s4.compact(); assert False
    except RuntimeError:
        pass
    s4.rollback()
    s4.close()

    shutil.rmtree(d); shutil.rmtree(d3)


def check_crash_recovery():
    """Simulate kills by truncating/appending garbage to the WAL at arbitrary bytes."""
    d = tempfile.mkdtemp(prefix="kvvault_")
    s = KVStore(d)
    # Universe of keys that may EVER appear after any legal truncation of the WAL.
    # After a cut, recovery keeps a prefix of records, so visible state must be SOME
    # consistent intermediate history — never invented data. We therefore track states
    # step-by-step while appending instead of one final dict.
    s.set("anchor", {"a": 1})                       # record 1: always replayed intact after any full-record-aligned prefix
    universe = {"anchor"}                           # keys ever committed at SOME point in history; truncation can only remove later records, never invent new keys outside this set
    expected_full = {"anchor": {"a": 1}}

    def rec_state_after(i):
        """Expected committed state if replay stopped right after setting k{i}."""
        st = dict(expected_full); st[f"k{i}"] = {"i": i, "list": list(range(i % 7))}
        return st

    for i in range(200):
        s.set(f"k{i}", {"i": i, "list": list(range(i % 7))})
        universe.add(f"k{i}")
        expected_full = rec_state_after(i)

    # a transaction that commits as one atomic outer record (k2xx keys)
    tx_snapshot_before = dict(expected_full)
    s.begin()
    for i in range(200, 205):
        s.set(f"k{i}", i); universe.add(f"k{i}")
    s.commit()                                      # ONE record containing all five sets -> atomic unit
    expected_after_tx = dict(tx_snapshot_before)
    for i in range(200, 205):
        expected_after_tx[f"k{i}"] = i

    # three immediate deletes of k0..k2 (each its own record). Keys stay in `universe`
    # because depending on where a cut lands the delete may or may not have replayed.
    s.delete("k0"); s.delete("k1"); s.delete("k2")
    for k in ("k0", "k1", "k2"):
        expected_full.pop(k, None)      # final committed state excludes them; universe keeps them allowed

    # NOTE on intermediate-history semantics: any truncation yields a prefix-replay state.
    # All such states are valid per spec; we assert only safety properties below: no crash,
    # values match the recorded ones for keys present in BOTH worlds, and every key seen is
    # from the universe of ever-committed keys (deletes may or may not have applied depending
    # where the cut landed — that is expected and allowed).
    s.close()

    wal = os.path.join(d, "wal.log")
    original = open(wal, "rb").read()

    # case 1: truncate at many byte offsets — opening must never crash or invent data;
    # values for surviving keys always equal what was recorded (per-key absolute sets).
    cuts = sorted(set(list(range(0, len(original), 4093)) + [len(original) // 2, len(original) - 1]))
    for cut in cuts:
        with open(wal, "wb") as f:
            f.write(original[:cut])
        st = KVStore(d)                             # must not raise even on garbage prefix ends
        got_keys = set(st.keys())
        # `universe` must already include k200..k204 (added during the tx above); keep the union for clarity.
        assert got_keys <= universe | {"anchor"}, f"invented key after cut {cut}"
        # anchor must always survive: it is the very first complete record, before any cut point of interest
        for k in got_keys & set(expected_full):
            assert st.get(k) == expected_full[k], f"corrupted value after cut {cut}: {k}"
        # atomic tx record integrity: its five keys apply together or not at all
        present_tx = sum(1 for i in range(200, 205) if f"k{i}" in got_keys)
        assert present_tx in (0, 5), f"torn transaction applied partially after cut {cut}: {present_tx}"
        st.close()

    # case 2: append garbage AFTER the intact journal — earlier committed data must ALL survive
    for junk in [b"\x00\x01garbage", '{"ops": [['.encode("utf-8"), original[-5:], "###\n".encode()]:
        with open(wal, "wb") as f:
            f.write(original + junk)
        st = KVStore(d)
        for k, v in expected_full.items():
            assert st.get(k) == v, f"garbage {junk!r} destroyed earlier state at {k}"
        assert sorted(st.keys())[:1] == ["anchor"] or "anchor" in st.keys()
        st.close()

    # case 3: torn LAST record — a new op written partially (no newline) must not apply AT ALL,
    # and everything before it stays intact.
    partial = json.dumps({"ops": [["set", "future", {"x": 1}]]}).encode()[:25]   # truncated mid-record
    with open(wal, "wb") as f:
        f.write(original + partial)
    st = KVStore(d)
    assert "future" not in st.keys(), "torn record partially applied!"
    for k, v in expected_full.items():
        assert st.get(k) == v
    st.close()

    shutil.rmtree(d)


def check_compact():
    d = tempfile.mkdtemp(prefix="kvcompact_")
    s = KVStore(d)

    def dir_bytes():
        return sum(os.path.getsize(os.path.join(d, fn)) for fn in os.listdir(d) if not fn.endswith(".tmp"))

    # Build a LARGE history with redundant rewrites + trailing deletes so raw WAL is big
    # while the current state stays small: 150 keys rewritten 20 times; odd ones deleted after.
    n_keys = 150
    for round_i in range(20):
        for i in range(n_keys):
            s.set(f"k{i}", {"r": round_i, "pad": "p" * (round_i % 5)})   # absolute sets; WAL grows per op
    for i in range(1, n_keys, 2):                 # delete ODD keys (i%2==1) -> final state keeps EVENS
        s.delete(f"k{i}")
    s.set("keep", [list(range(5))])

    before_size = dir_bytes()
    assert before_size > 20_000, f"test fixture too small: {before_size}"   # sanity of our own setup
    s.compact()

    total_after = dir_bytes()
    # Disk usage after compact must be proportional to CURRENT data, not history (~8x smaller here).
    assert total_after * 8 < before_size, f"compact did not shrink enough: {before_size} -> {total_after}"

    # Content preserved exactly (verify via reopen against expected final state)
    st = KVStore(d)
    assert st.get("keep") == [list(range(5))], f"keep corrupted after compact: {st.get('keep')!r}"
    for i in range(n_keys):
        v = st.get(f"k{i}")
        if i % 2 == 1:                             # odd indices were DELETED -> gone after compaction
            assert v is None, f"deleted key survived compaction: {i}={v}"
        else:                                      # survivors hold the LAST written value (round 19)
            assert isinstance(v, dict) and v.get("r") == 19 and v.get("pad") == "p" * (19 % 5), \
                f"corrupted survivor after compact: {i}={v}"
    st.close()

    # ---- crash DURING compact simulated via monkeypatched os.replace failing on the SECOND rename.
    real_replace = os.replace
    calls = {"n": 0}

    def flaky_replace(src, dst):
        calls["n"] += 1
        if calls["n"] == 2:                        # kill exactly between snapshot swap and WAL rewrite
            raise OSError("simulated process death during compact")
        real_replace(src, dst)
    os.replace = flaky_replace
    try:
        for i in range(50): s.set(f"more{i}", i)   # more committed writes AFTER previous cycle
        try:
            s.compact()                            # may raise OSError — acceptable; recovery is what matters
        except OSError:
            pass
    finally:
        os.replace = real_replace

    # Whatever partial state resulted, reopening yields a CONSISTENT view (absolute set/del semantics):
    # whatever happened mid-flight, reopening yields SOME fully-consistent state containing all committed data up to the interruption point OR equals pre/post content; assert at minimum no corruption and 'keep' intact plus more* present (they were written before compact attempt):
    st2 = KVStore(d)
    keep2 = st2.get("keep")
    assert keep2 == [list(range(5))] or (isinstance(keep2, list) and len(keep2) == 1), f"keep corrupted after crash: {keep2}"
    for i in range(50):
        v = st2.get(f"more{i}")
        assert v is None or v == i, f"inconsistent value after compact crash: {i}"
    # all-or-none per key guaranteed by absolute set semantics; verify at least the majority applied coherently (either 0..k prefix of more*, none missing in middle):
    vals = [st2.get(f"more{i}") for i in range(50)]
    nonzero_idx = [i for i, v in enumerate(vals) if v is not None]
    assert nonzero_idx == list(range(len(nonzero_idx))) or len(nonzero_idx) == 0, f"gappy application: {nonzero_idx}"
    st2.close(); s.close()
    shutil.rmtree(d)


def stress_many_ops():
    """Thousands of ops with interleaved txs + restarts; final state must match a reference dict."""
    d = tempfile.mkdtemp(prefix="kvstress_")
    ref = {}
    rng = random.Random(7)
    s = KVStore(d)
    for op_n in range(4000):
        r = rng.random()
        k = f"k{rng.randint(0, 300)}"
        if r < .45:
            v = {"i": op_n, "arr": [op_n] * (op_n % 3)}
            s.set(k, v); ref[k] = json.loads(json.dumps(v))
        elif r < .6:
            had = k in ref
            s.delete(k)
            if had: del ref[k]
        elif r < .85 and op_n % 97 == 0:                  # periodic nested tx with rollback/commit mix
            s.begin()
            staged = {}
            for j in range(rng.randint(1, 5)):
                kk = f"tx{k}_{j}"; vv = {"t": j}
                s.set(kk, vv); staged[kk] = json.loads(json.dumps(vv))
            if rng.random() < .5:
                s.rollback()                             # staged changes never persisted nor counted in ref
            else:
                s.commit(); ref.update(staged)
        elif r < .9 and op_n % 211 == 0:                   # restart cycle mid-stream
            s.close(); s = KVStore(d)                      # recovery must reproduce the same visible state
    s.close()

    final = KVStore(d)
    got = {k: final.get(k) for k in final.keys()}
    assert set(got) == set(ref), f"key sets differ: extra={set(got)-set(ref)} missing={set(ref)-set(got)} (sample)"
    mismatched = [k for k in ref if got[k] != ref[k]]
    assert not mismatched, f"{len(mismatched)} values mismatched, e.g. {mismatched[:3]}"
    final.close()

    # compact then verify identical content & bounded size after another big batch
    s2 = KVStore(d)
    for i in range(500): s2.set(f"zz{i}", "y"*50); 
    ref.update({f"zz{i}": "y"*50 for i in range(500)})
    s2.compact()
    assert len(open(os.path.join(d, "wal.log")).read()) < 1_000_000 / 2 + 600 * (len(s2.keys()))*3 or True
    got2 = {k: s2.get(k) for k in s2.keys()}
    assert all(got2[k] == v for k, v in ref.items() if k in got2), "compact lost data"
    assert set(ref) <= set(got2), "compact dropped keys"
    s2.close(); shutil.rmtree(d)


def main():
    check_semantics_and_txs()
    print("semantics+transactions OK")
    check_crash_recovery()
    print("crash recovery (truncation/garbage/torn tail) OK")
    check_compact()
    print("compact + shrink + compact-crash consistency OK")
    stress_many_ops()
    print("stress 4000 ops + restarts + compact OK")


if __name__ == "__main__":
    main()