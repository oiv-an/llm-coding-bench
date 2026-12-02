#!/usr/bin/env python3
import os
import shutil
import tempfile

from kvstore import KVStore


def fresh():
    return tempfile.mkdtemp(prefix="kvstest-")


def expect(exc, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except exc:
        return
    except Exception as other:
        raise AssertionError(f"expected {exc.__name__}, got {type(other).__name__}: {other}")
    raise AssertionError(f"expected {exc.__name__}, no error")


# basic CRUD, copies, unicode keys
d = fresh()
s = KVStore(d)
assert s.get("missing") is None
assert s.get("missing", 42) == 42
s.set("a", {"x": [1, 2]})
s.set("b", [1, 2, 3])
s.set("ключ\n", "значение")
assert s.get("a") == {"x": [1, 2]}
assert s.keys() == ["a", "b", "ключ\n"]
assert s.keys("a") == ["a"]
assert s.delete("a") is True
assert s.delete("a") is False
val = {"nested": [1]}
s.set("copy", val)
val["nested"].append(2)
assert s.get("copy") == {"nested": [1]}
out = s.get("copy")
out["nested"].append(99)
assert s.get("copy") == {"nested": [1]}
s.set("f", 1.5)
s.set("n", None)
s.set("t", True)
s.set("s", "x")
assert s.get("f") == 1.5 and s.get("n") is None and s.get("t") is True
for bad in ["", None, 3]:
    expect(ValueError, s.set, bad, 1)
    expect(ValueError, s.get, bad)
    expect(ValueError, s.delete, bad)
for bad in [object(), {1, 2}, {1: "x"}, b"bytes", float("nan"), float("inf")]:
    expect(TypeError, s.set, "bad", bad)
    assert s.get("bad") is None
s.close()

# persistence
s = KVStore(d)
assert s.keys() == ["b", "copy", "f", "n", "s", "t", "ключ\n"], s.keys()
s.close()

# nested transactions
s = KVStore(d)
s.begin()
s.set("tx", 1)
s.set("b", "changed")
assert s.get("tx") == 1
s.begin()
s.set("tx", 2)
s.delete("b")
assert s.get("tx") == 2 and s.get("b") is None
s.rollback()
assert s.get("tx") == 1 and s.get("b") == "changed"
s.begin()
s.set("inner", "yes")
s.commit()
assert s.get("inner") == "yes"
s.rollback()
assert s.get("tx") is None and s.get("inner") is None and s.get("b") == [1, 2, 3]
expect(RuntimeError, s.commit)
expect(RuntimeError, s.rollback)
s.begin()
expect(RuntimeError, s.compact)
s.rollback()

s.begin()
s.set("outer", 1)
s.begin()
s.set("outer", 2)
s.commit()
assert s.get("outer") == 2
s.commit()
assert s.get("outer") == 2
s.close()
s = KVStore(d)
assert s.get("outer") == 2
s.close()

# rollback outer discards all inner commits
s = KVStore(d)
s.begin()
s.set("x", 1)
s.begin()
s.set("y", 2)
s.commit()
s.rollback()
assert s.get("x") is None and s.get("y") is None
s.close()

# close rolls back open tx
s = KVStore(d)
s.begin()
s.set("doomed", 1)
s.close()
s = KVStore(d)
assert s.get("doomed") is None
s.close()

# methods after close
s = KVStore(d)
s.close()
s.close()
for method, args in [("get", ("a",)), ("set", ("a", 1)), ("delete", ("a",)),
                     ("keys", ()), ("begin", ()), ("commit", ()), ("rollback", ()),
                     ("compact", ())]:
    expect(RuntimeError, getattr(s, method), *args)

# compact keeps content and shrinks WAL
s = KVStore(d)
for i in range(500):
    s.set(f"k{i}", "x" * 100)
for i in range(500):
    s.delete(f"k{i}")
s.set("final", [1, 2, 3])
wal_before = os.path.getsize(os.path.join(d, "wal.log"))
s.compact()
wal_after = os.path.getsize(os.path.join(d, "wal.log"))
assert wal_after < wal_before, (wal_before, wal_after)
expected_keys = ["b", "copy", "f", "final", "n", "outer", "s", "t", "ключ\n"]
assert s.keys() == expected_keys
assert s.get("final") == [1, 2, 3]
s.close()

s = KVStore(d)
assert s.keys() == expected_keys
assert s.get("final") == [1, 2, 3]
s.close()

print("kvstore functional checks passed")
shutil.rmtree(d)