import os, shutil
from kvstore import KVStore

shutil.rmtree("/tmp/kv1", ignore_errors=True)
s = KVStore("/tmp/kv1")
s.set("a", 1); s.set("b", {"x": [1, 2]}); s.set("key\nwith newline", "v")
assert s.get("a") == 1
assert s.get("missing", "d") == "d"
assert s.keys() == sorted(["a", "b", "key\nwith newline"])
v = s.get("b"); v["x"].append(99); assert s.get("b") == {"x": [1, 2]}, "get copy failed"
lst = [1, 2]; s.set("lst", lst); lst.append(3); assert s.get("lst") == [1, 2], "set copy failed"
s.begin(); s.set("a", 2)
s.begin(); s.set("a", 3); s.set("c", 9)
assert s.get("a") == 3 and s.get("c") == 9
s.rollback(); assert s.get("a") == 2 and s.get("c") is None
s.commit(); assert s.get("a") == 2
s.begin(); s.delete("a"); assert s.get("a") is None
s.rollback(); assert s.get("a") == 2
assert s.delete("nope") == False and s.delete("a") == True
for bad_call in (lambda: s.set("", 1), lambda: s.set("k", object()), lambda: s.set("k", {1: "x"}), lambda: s.commit()):
    try:
        bad_call(); assert False
    except (ValueError, TypeError, RuntimeError):
        pass
s.close(); s.close()
try:
    s.get("a"); assert False
except RuntimeError:
    pass
s = KVStore("/tmp/kv1")
assert s.get("b") == {"x": [1, 2]} and s.get("lst") == [1, 2] and s.get("a") is None
s.begin(); s.set("tx", "yes"); s.commit()
s.close()
s = KVStore("/tmp/kv1")
assert s.get("tx") == "yes"
s.begin(); s.set("tx", "no"); s.close()
s = KVStore("/tmp/kv1")
assert s.get("tx") == "yes"
s.set("big", list(range(50)))
s.compact()
assert s.get("big") == list(range(50))
s.close()
s = KVStore("/tmp/kv1")
assert s.get("tx") == "yes" and s.get("big") == list(range(50))
try:
    s.begin(); s.compact(); assert False
except RuntimeError:
    pass
s.rollback()
s.close()
print("10 basic ok")

for cut in [0, 1, 5, 12, 20, 30, 50, 100]:
    shutil.rmtree("/tmp/kv2", ignore_errors=True)
    s = KVStore("/tmp/kv2")
    s.set("a", 1); s.set("b", 2); s.set("c", 3)
    s.close()
    path = "/tmp/kv2/wal.log"
    size = os.path.getsize(path)
    with open(path, "r+b") as f:
        f.truncate(max(0, size - cut))
    s = KVStore("/tmp/kv2")
    # Surviving keys must be a prefix of the write order a, b, c
    got = s.keys()
    assert got in ([], ["a"], ["a", "b"], ["a", "b", "c"]), (cut, got)
    print("cut", cut, "->", got)
    s.close()

shutil.rmtree("/tmp/kv3", ignore_errors=True)
s = KVStore("/tmp/kv3"); s.set("x", 42); s.close()
with open("/tmp/kv3/wal.log", "ab") as f:
    f.write(b"GARBAGE!!! not json")
s = KVStore("/tmp/kv3"); assert s.get("x") == 42
s.set("y", 1); s.close()
s = KVStore("/tmp/kv3"); assert s.get("x") == 42 and s.get("y") == 1
print("10 robustness ok")
