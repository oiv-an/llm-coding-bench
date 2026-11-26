"""Checks for KVStore: semantics, nested txns, crash recovery, compaction."""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile

from kvstore import KVStore

HERE = os.path.dirname(os.path.abspath(__file__))
root = tempfile.mkdtemp()


def store(name):
    return KVStore(os.path.join(root, name))


def raises(exc, fn, *a, **kw):
    try:
        fn(*a, **kw)
    except exc:
        return
    raise AssertionError(f"expected {exc.__name__} from {fn}")


# --- basic semantics ---
d = os.path.join(root, "basic")
s = KVStore(d)
assert s.get("x") is None
assert s.get("x", 42) == 42
assert s.delete("x") is False
s.set("x", [1, {"a": [2]}])
v = s.get("x")
v[1]["a"].append(99)
assert s.get("x") == [1, {"a": [2]}]  # get returns copy
src = [1, 2]
s.set("y", src)
src.append(3)
assert s.get("y") == [1, 2]  # set copies input
assert s.delete("x") is True
assert s.delete("x") is False
s.set("aa", 1); s.set("ab", 2); s.set("b", 3)
assert s.keys() == ["aa", "ab", "b", "y"]
assert s.keys("a") == ["aa", "ab"]
assert s.keys("zz") == []
# unicode keys incl newline
s.set("ключ\nвторая строка", "значение")
assert s.get("ключ\nвторая строка") == "значение"
# validation
raises(ValueError, s.set, "", 1)
raises(ValueError, s.set, None, 1)
raises(ValueError, s.get, "")
raises(TypeError, s.set, "t", {1: "x"})
raises(TypeError, s.set, "t", object())
raises(TypeError, s.set, "t", float("nan"))
raises(TypeError, s.set, "t", float("inf"))
assert s.get("t") is None  # failed sets change nothing
s.set("ok", {"nested": [None, True, 1, 2.5, "s", {"k": []}]})
s.close()
s.close()  # idempotent
raises(RuntimeError, s.get, "ok")
raises(RuntimeError, s.set, "a", 1)
raises(RuntimeError, s.begin)
raises(RuntimeError, s.keys)
raises(RuntimeError, s.compact)

# reopen: durable state survives
s = KVStore(d)
assert s.get("y") == [1, 2]
assert s.get("ok") == {"nested": [None, True, 1, 2.5, "s", {"k": []}]}
assert s.get("x") is None

# --- nested transactions ---
s.begin()
s.set("t", 1)
s.begin()
s.set("t", 2)
s.set("u", 3)
assert s.get("t") == 2
s.rollback()
assert s.get("t") == 1 and s.get("u") is None
s.begin()
s.set("t", 5)
s.commit()
assert s.get("t") == 5
s.begin()
s.delete("t")
assert s.get("t") is None
assert s.keys() == ["aa", "ab", "b", "ok", "y", "ключ\nвторая строка"]
s.commit()
assert s.get("t") is None
s.commit()
raises(RuntimeError, s.commit)
raises(RuntimeError, s.rollback)
s.begin()
raises(RuntimeError, s.compact)
s.set("never", 1)
s.close()  # open txn rolls back
s = KVStore(d)
assert s.get("never") is None
assert s.get("t") is None

# deep nesting
s.begin()
for i in range(50):
    s.begin()
    s.set("deep", i)
for i in range(50):
    s.commit()
assert s.get("deep") == 49
s.rollback()
assert s.get("deep") is None
s.close()

# --- randomized ops vs reference dict, with restarts ---
rng = random.Random(1)
d2 = os.path.join(root, "rand")
s = KVStore(d2)
ref = {}
for step in range(3000):
    op = rng.random()
    k = f"k{rng.randint(0, 50)}"
    if op < 0.45:
        val = {"n": rng.randint(0, 10**6), "l": [rng.random(), None, True]}
        s.set(k, val)
        ref[k] = json.loads(json.dumps(val))
    elif op < 0.65:
        existed = k in ref
        assert s.delete(k) == existed
        ref.pop(k, None)
    elif op < 0.8:
        assert s.get(k) == ref.get(k)
    elif op < 0.9:
        assert s.keys("k1") == sorted(x for x in ref if x.startswith("k1"))
    else:
        s.close()
        s = KVStore(d2)
        assert s.keys() == sorted(ref)
s.close()
s = KVStore(d2)
assert s.keys() == sorted(ref)
for k, v in ref.items():
    assert s.get(k) == v
s.close()

# --- torn tail / garbage recovery ---
d3 = os.path.join(root, "torn")
s = KVStore(d3)
for i in range(20):
    s.set(f"key{i}", {"i": i})
s.close()
wal = os.path.join(d3, "wal")
full = open(wal, "rb").read()
# cut at EVERY byte position: state must be a prefix of committed ops
for cut in range(len(full) + 1):
    with open(wal, "wb") as f:
        f.write(full[:cut])
    s = KVStore(d3)
    ks = s.keys()
    n = len(ks)
    assert ks == sorted(f"key{i}" for i in range(n)), (cut, ks)
    for i in range(n):
        assert s.get(f"key{i}") == {"i": i}
    s.close()
# garbage appended
with open(wal, "wb") as f:
    f.write(full + b"\x00\xffgarbageKV01not-a-record")
s = KVStore(d3)
assert len(s.keys()) == 20
s.set("after", 1)  # store still writable after recovery
s.close()
s = KVStore(d3)
assert s.get("after") == 1 and len(s.keys()) == 21
s.close()

# atomic outer commit: torn batch record applies NOTHING
d4 = os.path.join(root, "atomic")
s = KVStore(d4)
s.set("base", 0)
s.begin()
s.set("a", 1)
s.set("b", 2)
s.delete("base")
s.commit()
s.close()
wal4 = os.path.join(d4, "wal")
full4 = open(wal4, "rb").read()
# find where second record starts: first record is small; cut inside second
first_len = 12 + len(json.dumps({"ops": [["set", "base", 0]]},
                                ensure_ascii=False, separators=(",", ":")).encode())
for cut in range(first_len, len(full4)):
    with open(wal4, "wb") as f:
        f.write(full4[:cut])
    s = KVStore(d4)
    assert s.get("base") == 0 and s.get("a") is None and s.get("b") is None, cut
    s.close()
with open(wal4, "wb") as f:
    f.write(full4)
s = KVStore(d4)
assert s.get("a") == 1 and s.get("b") == 2 and s.get("base") is None
s.close()

# --- compaction: size proportional to current data ---
d5 = os.path.join(root, "compact")
s = KVStore(d5)
for i in range(2000):
    s.set("counter", i)
s.set("keep", [1, 2, 3])
before = sum(os.path.getsize(os.path.join(d5, f)) for f in os.listdir(d5))
s.compact()
after = sum(os.path.getsize(os.path.join(d5, f)) for f in os.listdir(d5))
assert after < before / 10, (before, after)
assert s.get("counter") == 1999 and s.get("keep") == [1, 2, 3]
s.set("post", 1)
s.close()
s = KVStore(d5)
assert s.get("counter") == 1999 and s.get("post") == 1
assert s.keys() == ["counter", "keep", "post"]
s.compact()
s.compact()  # repeated compaction fine
s.close()
s = KVStore(d5)
assert s.keys() == ["counter", "keep", "post"]
s.close()

# --- kill process during compact() ---
killer = os.path.join(HERE, "kill_helper.py")
d6 = os.path.join(root, "killcompact")
s = KVStore(d6)
for i in range(500):
    s.set(f"x{i}", i)
s.set("counter", 0)
s.close()
for trial in range(15):
    r = subprocess.run([sys.executable, killer, d6], capture_output=True,
                       text=True, timeout=30, cwd=HERE)
    # helper is killed by SIGKILL mid-compact; then we reopen and verify
    s = KVStore(d6)
    ks = s.keys()
    assert len(ks) == 501, (trial, len(ks))
    for i in range(500):
        assert s.get(f"x{i}") == i
    c = s.get("counter")
    s.set("counter", c + 1)
    s.close()

shutil.rmtree(root)
print("kvstore checks OK")
