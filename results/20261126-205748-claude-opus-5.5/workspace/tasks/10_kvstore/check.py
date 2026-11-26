import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from kvstore import KVStore

bad = 0


def expect(cond, msg):
    global bad
    if not cond:
        bad += 1
        print("FAIL", msg)


def raises(exc, fn, *a):
    try:
        fn(*a)
    except exc:
        return True
    return False


root = tempfile.mkdtemp()
d = os.path.join(root, "db")

# ---- basic API
s = KVStore(d)
s.set("a", {"x": [1, 2]})
v = s.get("a")
v["x"].append(3)
expect(s.get("a") == {"x": [1, 2]}, "get copy")
obj = [1]
s.set("b", obj)
obj.append(2)
expect(s.get("b") == [1], "set copy")
expect(raises(ValueError, s.set, "", 1), "empty key")
expect(raises(ValueError, s.get, 5), "non-str key")
expect(raises(TypeError, s.set, "c", {1: 2}), "int dict key")
expect(raises(TypeError, s.set, "c", object()), "object")
expect(raises(TypeError, s.set, "c", float("nan")), "nan")
cyc = []
cyc.append(cyc)
expect(raises(TypeError, s.set, "c", cyc), "cycle")
expect(s.get("c", "dflt") == "dflt", "unchanged after TypeError")
expect(s.delete("a") is True and s.delete("a") is False, "delete")
s.set("k\nnl", "ünïcödé ✓")
s.set("pre:1", 1); s.set("pre:2", 2); s.set("pz", 3)
expect(s.keys("pre:") == ["pre:1", "pre:2"], "keys prefix")
expect(raises(RuntimeError, s.commit) and raises(RuntimeError, s.rollback), "commit w/o tx")

# ---- transactions
s.begin()
s.set("t", 1)
s.begin()
s.set("t", 2); s.delete("pz")
expect(s.get("t") == 2 and s.get("pz") is None and "pz" not in s.keys(), "inner view")
s.rollback()
expect(s.get("t") == 1 and s.get("pz") == 3, "rollback inner")
s.begin(); s.set("u", 5); s.delete("pz"); s.commit()
expect(s.get("u") == 5 and s.get("pz") is None, "inner commit visible")
expect(raises(RuntimeError, s.compact), "compact in tx")
s.commit()
s.begin(); s.set("lost", 1)
s.close()
s.close()
expect(raises(RuntimeError, s.get, "a"), "closed")

s = KVStore(d)
expect(s.get("t") == 1 and s.get("u") == 5 and s.get("pz") is None and s.get("lost") is None, "persist tx")
expect(s.get("k\nnl") == "ünïcödé ✓", "unicode key")
s.close()

# ---- random ops vs model, reopen, truncation and garbage
random.seed(5)
d2 = os.path.join(root, "db2")
model = {}
s = KVStore(d2)
for i in range(3000):
    k = f"k{random.randint(0, 50)}"
    r = random.random()
    if r < 0.6:
        val = random.choice([i, str(i), [i, {"z": i}], None, True, 1.5])
        s.set(k, val); model[k] = val
    elif r < 0.8:
        expect(s.delete(k) == (k in model), "del ret")
        model.pop(k, None)
    elif r < 0.9:
        s.begin(); local = dict(model)
        for _ in range(random.randint(1, 5)):
            kk = f"k{random.randint(0, 50)}"
            if random.random() < 0.7:
                s.set(kk, i); local[kk] = i
            else:
                s.delete(kk); local.pop(kk, None)
        if random.random() < 0.5:
            s.commit(); model = local
        else:
            s.rollback()
    elif r < 0.91:
        s.compact()
s.close()
s = KVStore(d2)
expect({k: s.get(k) for k in s.keys()} == model, "replay matches model")
s.close()

log = os.path.join(d2, "kv.log")
full = open(log, "rb").read()
# snapshot states after each complete record
states = []
for cut in sorted(random.sample(range(len(full) + 1), 60)) + [len(full)]:
    dd = os.path.join(root, f"cut{cut}")
    os.makedirs(dd)
    with open(os.path.join(dd, "kv.log"), "wb") as f:
        f.write(full[:cut] + (b"\x00garbage\xff" if cut % 2 else b""))
    st = KVStore(dd)
    snap = {k: st.get(k) for k in st.keys()}
    st.set("after", 1)
    st.close()
    st = KVStore(dd)
    expect(st.get("after") == 1, f"append after torn tail cut={cut}")
    st.close()
    states.append(snap)
expect(states[-1] == model, "full file state")

# compaction shrinks file
s = KVStore(d2)
before = os.path.getsize(log)
s.compact()
after = os.path.getsize(log)
expect(after < before, f"compact shrinks {before}->{after}")
s.close()
s = KVStore(d2)
expect({k: s.get(k) for k in s.keys()} == model, "after compact")
s.close()

# ---- kill during compact
d3 = os.path.join(root, "db3")
child = r'''
import sys, random
sys.path.insert(0, sys.argv[2])
from kvstore import KVStore
s = KVStore(sys.argv[1])
for i in range(200):
    s.set(f"key{i}", "v" * 2000)
print("ready", flush=True)
while True:
    s.compact()
'''
for attempt in range(8):
    shutil.rmtree(d3, ignore_errors=True)
    p = subprocess.Popen([sys.executable, "-c", child, d3, os.path.dirname(os.path.abspath(__file__))],
                         stdout=subprocess.PIPE, text=True)
    p.stdout.readline()
    time.sleep(random.uniform(0.0, 0.3))
    p.send_signal(signal.SIGKILL)
    p.wait()
    s = KVStore(d3)
    expect(len(s.keys()) == 200 and s.get("key199") == "v" * 2000, f"kill during compact {attempt}")
    s.close()

shutil.rmtree(root)
print("ok" if not bad else f"{bad} failed")
