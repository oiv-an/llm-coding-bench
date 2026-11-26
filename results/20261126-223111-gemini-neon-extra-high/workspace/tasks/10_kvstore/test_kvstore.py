import os
import random
import signal
import struct
import subprocess
import sys
import tempfile
import time
from kvstore import KVStore


def dir_total_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for fn in files:
            total += os.path.getsize(os.path.join(root, fn))
    return total


def expect_exc(exc_type, fn):
    try:
        fn()
    except exc_type:
        return
    raise AssertionError(f"Expected {exc_type.__name__}")


def test_basic_crud_copy_and_validation():
    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "db")
        s = KVStore(d)

        # Unicode & newline & NUL keys
        weird_keys = ["a", "привет\nмир", "line1\r\nline2", "k\x00null", "🚀/emoji", "pref:1", "pref:2"]
        for i, k in enumerate(weird_keys):
            s.set(k, {"i": i, "ok": True, "nil": None, "f": 1.5, "arr": [1, "x", False]})

        assert s.keys() == sorted(weird_keys)
        assert s.keys("pref:") == ["pref:1", "pref:2"]
        assert s.get("missing") is None
        sentinel = object()
        assert s.get("missing", sentinel) is sentinel

        # Deep copy semantics on set & get
        orig = {"a": [1, 2, {"b": 3}]}
        s.set("nested", orig)
        orig["a"].append(999)
        orig["a"][2]["b"] = -1
        got = s.get("nested")
        assert got == {"a": [1, 2, {"b": 3}]}
        got["a"].append(888)
        assert s.get("nested") == {"a": [1, 2, {"b": 3}]}

        # Shared non-cyclic DAG allowed
        shared = [1, 2]
        s.set("dag", [shared, shared])
        shared.append(3)
        assert s.get("dag") == [[1, 2], [1, 2]]

        # Delete return value
        assert s.delete("a") is True
        assert s.delete("a") is False
        assert s.get("a") is None

        # Validation errors leave store unchanged
        before_keys = s.keys()
        expect_exc(ValueError, lambda: s.set("", 1))
        expect_exc(ValueError, lambda: s.set(123, 1))
        expect_exc(ValueError, lambda: s.get(""))
        expect_exc(ValueError, lambda: s.delete(""))
        expect_exc(TypeError, lambda: s.set("bad", (1, 2)))
        expect_exc(TypeError, lambda: s.set("bad", {1, 2}))
        expect_exc(TypeError, lambda: s.set("bad", b"bytes"))
        expect_exc(TypeError, lambda: s.set("bad", {1: "int_key"}))
        expect_exc(TypeError, lambda: s.set("bad", float("nan")))
        expect_exc(TypeError, lambda: s.set("bad", float("inf")))
        expect_exc(TypeError, lambda: s.set("bad", float("-inf")))
        cyc = []
        cyc.append(cyc)
        expect_exc(TypeError, lambda: s.set("bad", cyc))
        assert s.keys() == before_keys

        # bool vs int type fidelity across restart
        s.set("t_int", 1)
        s.set("t_bool", True)
        s.set("t_float", 1.0)
        s.set("t_int", True)  # overwrite 1 with True!
        s.close()

        # Closed store checks
        s.close()  # idempotent
        expect_exc(RuntimeError, lambda: s.get("nested"))
        expect_exc(RuntimeError, lambda: s.set("x", 1))
        expect_exc(RuntimeError, lambda: s.delete("nested"))
        expect_exc(RuntimeError, lambda: s.keys())
        expect_exc(RuntimeError, lambda: s.begin())
        expect_exc(RuntimeError, lambda: s.commit())
        expect_exc(RuntimeError, lambda: s.rollback())
        expect_exc(RuntimeError, lambda: s.compact())

        # Reopen and verify exact persistence
        s2 = KVStore(d)
        assert s2.get("nested") == {"a": [1, 2, {"b": 3}]}
        assert s2.get("привет\nмир")["i"] == 1
        assert type(s2.get("t_int")) is bool and s2.get("t_int") is True
        assert type(s2.get("t_bool")) is bool and s2.get("t_bool") is True
        assert type(s2.get("t_float")) is float and s2.get("t_float") == 1.0
        assert s2.get("a") is None
        s2.close()


def test_nested_transactions():
    with tempfile.TemporaryDirectory() as tmp:
        s = KVStore(tmp)
        expect_exc(RuntimeError, s.commit)
        expect_exc(RuntimeError, s.rollback)

        s.set("k1", "v1")
        s.set("k2", "v2")

        s.begin()
        expect_exc(RuntimeError, s.compact)
        s.set("k1", "tx1")
        s.set("k3", "tx1")
        assert s.delete("k2") is True
        assert s.delete("k2") is False
        assert s.keys() == ["k1", "k3"]

        # Nested tx 2: rollback
        s.begin()
        s.set("k1", "tx2")
        s.set("k4", "tx2")
        assert s.delete("k3") is True
        assert s.keys() == ["k1", "k4"]
        s.rollback()

        # Back to tx 1 state
        assert s.get("k1") == "tx1"
        assert s.get("k2") is None
        assert s.get("k3") == "tx1"
        assert s.get("k4") is None
        assert s.keys() == ["k1", "k3"]

        # Nested tx 2 -> tx 3: commit tx3 -> commit tx2 -> still not on disk!
        wal_size_before = os.path.getsize(os.path.join(tmp, "wal.log"))
        s.begin()
        s.begin()
        s.set("k5", "deep")
        s.set("k1", "deep_k1")
        s.commit()  # tx3 -> tx2
        s.commit()  # tx2 -> tx1
        assert os.path.getsize(os.path.join(tmp, "wal.log")) == wal_size_before
        assert s.get("k5") == "deep"
        assert s.get("k1") == "deep_k1"

        # Commit outer tx1 -> written atomically to disk
        s.commit()
        assert os.path.getsize(os.path.join(tmp, "wal.log")) > wal_size_before

        # Open tx and close() -> must roll back!
        s.begin()
        s.set("k1", "uncommitted")
        s.begin()
        s.set("k6", "uncommitted_nested")
        s.close()

        s2 = KVStore(tmp)
        assert s2.get("k1") == "deep_k1"
        assert s2.get("k2") is None
        assert s2.get("k3") == "tx1"
        assert s2.get("k5") == "deep"
        assert s2.get("k6") is None
        s2.close()


def test_byte_by_byte_truncation_and_garbage():
    with tempfile.TemporaryDirectory() as tmp:
        s = KVStore(tmp)
        s.set("base1", "ok")
        s.set("base2", [1, 2, 3])
        wal_path = os.path.join(tmp, "wal.log")
        size_after_base = os.path.getsize(wal_path)

        # Atomic outer transaction of 15 keys
        s.begin()
        for i in range(15):
            s.set(f"tx_{i:02d}", {"val": i})
        s.delete("base1")
        s.commit()
        s.close()

        full_bytes = open(wal_path, "rb").read()
        assert len(full_bytes) > size_after_base

        # Test EVERY SINGLE byte truncation inside the transaction record!
        for cut in range(size_after_base, len(full_bytes)):
            with tempfile.TemporaryDirectory() as tdir:
                with open(os.path.join(tdir, "wal.log"), "wb") as f:
                    f.write(full_bytes[:cut])
                r = KVStore(tdir)
                # Must see EXACTLY pre-tx state, NEVER partial tx!
                assert r.keys() == ["base1", "base2"], f"Partial state at cut={cut}: {r.keys()}"
                assert r.get("base1") == "ok"
                assert r.get("base2") == [1, 2, 3]
                # Verify subsequent writes survive reopen after auto-truncation of tail!
                r.set("after_recover", cut)
                r.close()
                r2 = KVStore(tdir)
                assert r2.get("after_recover") == cut
                assert r2.get("base1") == "ok"
                r2.close()

        # Full bytes -> ALL 15 tx keys applied and base1 deleted!
        with tempfile.TemporaryDirectory() as tdir:
            with open(os.path.join(tdir, "wal.log"), "wb") as f:
                f.write(full_bytes)
            r = KVStore(tdir)
            assert r.get("base1") is None
            assert r.get("base2") == [1, 2, 3]
            for i in range(15):
                assert r.get(f"tx_{i:02d}") == {"val": i}
            r.close()

        # Garbage appended to end (including fake magic + huge length + corrupted CRC)
        garbage_samples = [
            b"\xff\x00\xab\xcdgarbage",
            b"KVW1" + struct.pack(">II", 0xFFFFFFFF, 0x12345678) + b"short",
            b"KVW1" + struct.pack(">II", 5, 0xDEADBEEF) + b"hello",
            b"KVW1" + struct.pack(">II", 4, 0) + b"\xff\xfe\xfd\xfc",
        ]
        for g in garbage_samples:
            with tempfile.TemporaryDirectory() as tdir:
                with open(os.path.join(tdir, "wal.log"), "wb") as f:
                    f.write(full_bytes + g)
                r = KVStore(tdir)
                assert len(r.keys()) == 16  # base2 + 15 tx keys
                r.set("post_garbage", 42)
                r.close()
                r2 = KVStore(tdir)
                assert r2.get("post_garbage") == 42
                assert len(r2.keys()) == 17
                r2.close()


def test_compaction_size_and_thousands_of_ops():
    with tempfile.TemporaryDirectory() as tmp:
        s = KVStore(tmp)
        # 2000 overwrites in batched txs + standalone ops -> huge WAL, tiny live data
        for batch in range(100):
            s.begin()
            for i in range(20):
                s.set(f"k_{i % 5}", "x" * 200 + str(batch))
            s.commit()
        for i in range(200):
            s.set("hot", f"val_{i}")
        size_before = dir_total_size(tmp)
        assert size_before > 50_000

        s.compact()
        size_after = dir_total_size(tmp)
        assert size_after < 3_000, f"Expected small compacted size, got {size_after}"

        s.close()
        s2 = KVStore(tmp)
        assert s2.get("hot") == "val_199"
        assert len(s2.keys()) == 6
        # Delete everything and compact -> near-zero size
        for k in s2.keys():
            s2.delete(k)
        s2.compact()
        assert dir_total_size(tmp) == 0
        s2.close()
        s3 = KVStore(tmp)
        assert s3.keys() == []
        s3.close()


def test_sigkill_during_compact():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    with tempfile.TemporaryDirectory() as tmp:
        # Prepare a DB with 500 keys
        s = KVStore(tmp)
        s.begin()
        expected = {}
        for i in range(500):
            k = f"key_{i:04d}"
            v = {"idx": i, "payload": "data_" * 20}
            s.set(k, v)
            expected[k] = v
        s.commit()
        s.close()

        worker_code = """
import sys, time
sys.path.insert(0, sys.argv[1])
from kvstore import KVStore
s = KVStore(sys.argv[2])
print("READY", flush=True)
while True:
    s.compact()
"""
        for trial in range(10):
            proc = subprocess.Popen(
                [sys.executable, "-c", worker_code, base_dir, tmp],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            line = proc.stdout.readline()
            assert line.strip() == "READY"
            time.sleep(random.uniform(0.002, 0.02))
            proc.send_signal(signal.SIGKILL)
            proc.wait()

            # Reopen and verify ZERO data loss or corruption!
            check = KVStore(tmp)
            assert len(check.keys()) == 500, f"Trial {trial}: lost keys!"
            for k, v in expected.items():
                assert check.get(k) == v, f"Trial {trial}: corrupted {k}"
            check.close()


if __name__ == "__main__":
    test_basic_crud_copy_and_validation()
    test_nested_transactions()
    test_byte_by_byte_truncation_and_garbage()
    test_compaction_size_and_thousands_of_ops()
    test_sigkill_during_compact()
    print("Task 10: ALL TESTS PASSED")
