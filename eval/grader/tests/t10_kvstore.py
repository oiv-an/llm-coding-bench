import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from _h import check, eq, fatal, finish, load_module, raises, task_dir

try:
    m = load_module("kvstore.py", "kvstore_under_test")
    KV = m.KVStore
except Exception as e:  # noqa: BLE001
    fatal(f"import kvstore.py failed: {e}", 1)


def tmpdir():
    return os.path.join(tempfile.mkdtemp(), "store")


def state(kv):
    return {k: kv.get(k) for k in kv.keys()}


def reopen_state(d):
    kv = KV(d)
    try:
        return state(kv)
    finally:
        kv.close()


def t_basic():
    d = tmpdir()
    kv = KV(d)
    kv.set("a", 1)
    kv.set("b", {"x": [1, 2, {"y": None}], "z": "текст"})
    kv.set("ab", True)
    kv.set("c\nd", 1.5)
    r = (kv.get("a"), kv.get("nope"), kv.get("nope", 7), kv.delete("a"), kv.delete("a"),
         kv.keys(), kv.keys("a"), kv.get("b"), kv.get("c\nd"))
    kv.close()
    return eq(r, (1, None, 7, True, False, ["ab", "b", "c\nd"], ["ab"],
                  {"x": [1, 2, {"y": None}], "z": "текст"}, 1.5))


def t_copies():
    kv = KV(tmpdir())
    v = {"l": [1]}
    kv.set("k", v)
    v["l"].append(2)
    g = kv.get("k")
    g["l"].append(3)
    r = kv.get("k")
    kv.close()
    return eq(r, {"l": [1]})


def t_validation():
    kv = KV(tmpdir())
    kv.set("ok", 1)
    errs = [raises(ValueError, kv.set, "", 1), raises(ValueError, kv.set, 5, 1),
            raises(TypeError, kv.set, "x", {1: 2}), raises(TypeError, kv.set, "x", {1, 2}),
            raises(TypeError, kv.set, "x", [1, object()]), raises(TypeError, kv.set, "x", b"bytes")]
    r = (errs, kv.keys())
    kv.close()
    return eq(r, ([True] * 6, ["ok"]))


def t_closed():
    kv = KV(tmpdir())
    kv.close()
    kv.close()
    return eq([raises(RuntimeError, f, *a) for f, a in
               [(kv.get, ("a",)), (kv.set, ("a", 1)), (kv.keys, ()), (kv.begin, ()), (kv.compact, ())]],
              [True] * 5)


def t_tx_nested():
    d = tmpdir()
    kv = KV(d)
    kv.set("a", 1)
    kv.set("b", 2)
    kv.begin()
    kv.set("a", 10)
    kv.delete("b")
    kv.begin()
    kv.set("c", 3)
    kv.delete("a")
    inner = (kv.get("a"), kv.get("b"), kv.get("c"), kv.keys())
    kv.rollback()
    mid = (kv.get("a"), kv.get("c"), kv.keys())
    kv.begin()
    kv.set("d", 4)
    kv.commit()
    outer_view = state(kv)
    on_disk_before = reopen_state_copy(d)
    kv.commit()
    after = state(kv)
    kv.close()
    return eq((inner, mid, outer_view, on_disk_before, after, reopen_state(d)),
              ((None, None, 3, ["c"]), (10, None, ["a"]), {"a": 10, "d": 4}, {"a": 1, "b": 2},
               {"a": 10, "d": 4}, {"a": 10, "d": 4}))


def reopen_state_copy(d):
    c = tempfile.mkdtemp() + "/s"
    shutil.copytree(d, c)
    return reopen_state(c)


def t_tx_errors():
    kv = KV(tmpdir())
    r = [raises(RuntimeError, kv.commit), raises(RuntimeError, kv.rollback)]
    kv.begin()
    r.append(raises(RuntimeError, kv.compact))
    kv.rollback()
    kv.close()
    return eq(r, [True] * 3)


def t_delete_in_tx_returns():
    kv = KV(tmpdir())
    kv.set("a", 1)
    kv.begin()
    r = [kv.delete("a"), kv.delete("a")]
    kv.set("a", 2)
    kv.begin()
    r.append(kv.delete("a"))
    kv.rollback()
    r.append(kv.get("a"))
    kv.rollback()
    r.append(kv.get("a"))
    kv.close()
    return eq(r, [True, False, True, 2, 1])


def t_close_rolls_back():
    d = tmpdir()
    kv = KV(d)
    kv.set("a", 1)
    kv.begin()
    kv.set("a", 2)
    kv.begin()
    kv.set("b", 3)
    kv.close()
    return eq(reopen_state(d), {"a": 1})


def t_persist_many():
    d = tmpdir()
    rnd = random.Random(1)
    kv = KV(d)
    model = {}
    for i in range(3000):
        k = f"k{rnd.randint(0, 300)}"
        op = rnd.random()
        if op < 0.6:
            v = rnd.choice([i, str(i), [i, {"n": i}], None, i / 7])
            kv.set(k, v)
            model[k] = v
        elif op < 0.8:
            kv.delete(k)
            model.pop(k, None)
        elif op < 0.9:
            kv.begin()
            kv.set(k + "t", i)
            if rnd.random() < 0.5:
                kv.commit()
                model[k + "t"] = i
            else:
                kv.rollback()
        if i % 1000 == 999:
            kv.close()
            kv = KV(d)
    kv.close()
    return eq(reopen_state(d), model)


def build_history(d, seed=5):
    """Run deterministic ops, record committed states. Returns list of states (json strings)."""
    rnd = random.Random(seed)
    kv = KV(d)
    model = {}
    hist = [json.dumps(model, sort_keys=True)]
    for i in range(60):
        r = rnd.random()
        if r < 0.5:
            k = f"k{rnd.randint(0, 15)}"
            v = {"i": i, "pad": "x" * rnd.randint(0, 50)}
            kv.set(k, v)
            model[k] = v
        elif r < 0.65:
            k = f"k{rnd.randint(0, 15)}"
            kv.delete(k)
            model.pop(k, None)
        else:
            kv.begin()
            staged = dict(model)
            for j in range(rnd.randint(2, 30)):
                k = f"t{rnd.randint(0, 40)}"
                if rnd.random() < 0.8:
                    kv.set(k, [i, j])
                    staged[k] = [i, j]
                else:
                    kv.delete(k)
                    staged.pop(k, None)
            kv.begin()
            kv.set("nested", i)
            staged["nested"] = i
            kv.commit()
            kv.commit()
            model = staged
        s = json.dumps(model, sort_keys=True)
        if s != hist[-1]:
            hist.append(s)
    kv.close()
    return hist


def biggest_file(d):
    files = [os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs]
    return max(files, key=os.path.getsize)


def t_truncate_everywhere():
    base = tmpdir()
    hist = build_history(base)
    target = os.path.relpath(biggest_file(base), base)
    size = os.path.getsize(os.path.join(base, target))
    rnd = random.Random(9)
    cuts = sorted(set([0, 1, size - 1, size] + [rnd.randint(0, size) for _ in range(60)]))
    hset = {s: i for i, s in enumerate(hist)}
    for cut in cuts:
        c = tempfile.mkdtemp() + "/s"
        shutil.copytree(base, c)
        with open(os.path.join(c, target), "r+b") as f:
            f.truncate(cut)
        try:
            kv = KV(c)
        except Exception as e:  # noqa: BLE001
            return f"open failed after cut at {cut}/{size}: {type(e).__name__}: {e}"
        s = json.dumps(state(kv), sort_keys=True)
        if s not in hset:
            kv.close()
            return f"cut at {cut}/{size}: state is not a committed prefix (partial transaction?)"
        if cut == size and hset[s] != len(hist) - 1:
            kv.close()
            return "uncut file lost data"
        # must remain writable and durable after recovery
        kv.set("after_recovery", cut)
        kv.close()
        exp = json.loads(s)
        exp["after_recovery"] = cut
        got = reopen_state(c)
        if got != exp:
            return f"cut at {cut}/{size}: write after recovery lost or corrupted"
    return True


def t_garbage_tail():
    base = tmpdir()
    hist = build_history(base, seed=11)
    target = biggest_file(base)
    rnd = random.Random(3)
    for g in [b"\x00" * 10, b"garbage", bytes(rnd.randrange(256) for _ in range(300)), b"\n\n{\"a\":", b"9999 "]:
        c = tempfile.mkdtemp() + "/s"
        shutil.copytree(base, c)
        with open(os.path.join(c, os.path.relpath(target, base)), "ab") as f:
            f.write(g)
        try:
            got = json.dumps(reopen_state(c), sort_keys=True)
        except Exception as e:  # noqa: BLE001
            return f"open failed with garbage {g[:10]!r}: {type(e).__name__}: {e}"
        if got != hist[-1]:
            return f"wrong state with garbage {g[:10]!r}"
    return True


def t_compact_size():
    d = tmpdir()
    kv = KV(d)
    big = "y" * 1000
    for i in range(3000):
        kv.set(f"k{i % 20}", big + str(i))
    for i in range(20, 500):
        kv.set(f"tmp{i}", big)
        kv.delete(f"tmp{i}")
    kv.compact()
    total = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs)
    kv.set("after", 1)
    kv.close()
    st = reopen_state(d)
    if total > 60_000:
        return f"after compact {total} bytes on disk"
    exp = {f"k{j}": big + str(2980 + j) for j in range(20)}
    exp["after"] = 1
    return eq(st, exp)


CHILD = r'''
import sys, os
sys.path.insert(0, sys.argv[1])
from kvstore import KVStore
d, mode = sys.argv[2], sys.argv[3]
kv = KVStore(d)
if mode == "fill":
    for i in range(1500):
        kv.set("k%d" % i, {"v": i, "pad": "p" * 100})
    kv.close()
    print("DONE", flush=True)
elif mode == "compact":
    print("READY", flush=True)
    while True:
        kv.compact()
elif mode == "write":
    i = 0
    while True:
        kv.set("w%d" % i, i)
        print(i, flush=True)
        i += 1
elif mode == "txwrite":
    i = 0
    while True:
        kv.begin()
        for j in range(20):
            kv.set("g%d" % j, i)
        kv.commit()
        print(i, flush=True)
        i += 1
'''


def child(d, mode):
    f = os.path.join(tempfile.mkdtemp(), "child.py")
    open(f, "w").write(CHILD)
    return subprocess.Popen([sys.executable, f, task_dir(), d, mode], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)


def t_kill_during_compact():
    d = tmpdir()
    p = child(d, "fill")
    p.communicate(timeout=60)
    exp = reopen_state(d)
    if len(exp) != 1500:
        return f"fill produced {len(exp)} keys"
    rnd = random.Random(4)
    for it in range(12):
        p = child(d, "compact")
        p.stdout.readline()
        time.sleep(rnd.uniform(0.0, 0.25))
        p.send_signal(signal.SIGKILL)
        p.wait()
        try:
            got = reopen_state(d)
        except Exception as e:  # noqa: BLE001
            return f"open failed after kill #{it}: {type(e).__name__}: {e}"
        if got != exp:
            return f"data changed after kill during compact #{it}: {len(got)} keys"
    return True


def t_kill_during_writes():
    rnd = random.Random(8)
    for it in range(6):
        d = tmpdir()
        p = child(d, "write")
        acked = -1
        deadline = time.time() + rnd.uniform(0.1, 0.5)
        while time.time() < deadline:
            line = p.stdout.readline()
            if not line:
                break
            acked = int(line)
        p.send_signal(signal.SIGKILL)
        p.wait()
        try:
            got = reopen_state(d)
        except Exception as e:  # noqa: BLE001
            return f"open failed after kill: {type(e).__name__}: {e}"
        n = len(got)
        if not (acked + 1 <= n <= acked + 2 + 50):
            return f"acked {acked + 1} writes, found {n}"
        if any(got.get(f"w{i}") != i for i in range(acked + 1)):
            return "acknowledged write lost"
    return True


def t_kill_during_tx_commit():
    rnd = random.Random(12)
    for it in range(6):
        d = tmpdir()
        p = child(d, "txwrite")
        acked = -1
        deadline = time.time() + rnd.uniform(0.1, 0.4)
        while time.time() < deadline:
            line = p.stdout.readline()
            if not line:
                break
            acked = int(line)
        p.send_signal(signal.SIGKILL)
        p.wait()
        got = reopen_state(d)
        vals = set(got.values())
        if acked >= 0 and (len(got) != 20 or len(vals) != 1 or next(iter(vals)) < acked):
            return f"partial or lost transaction: {sorted(vals)[:5]} acked={acked}"
    return True


def t_forbidden_modules():
    code = open(os.path.join(task_dir(), "kvstore.py"), encoding="utf-8").read()
    bad = [w for w in ("sqlite3", "shelve", "dbm", "pickle") if re.search(rf"\bimport\s+{w}|\bfrom\s+{w}\b", code)]
    return True if not bad else f"forbidden: {bad}"


for name, fn in list(globals().items()):
    if name.startswith("t_") and callable(fn):
        check(name, fn)
finish()
