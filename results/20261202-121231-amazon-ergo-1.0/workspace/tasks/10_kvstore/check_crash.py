#!/usr/bin/env python3
"""Crash-safety checks for KVStore: truncation, garbage, compaction kills."""

import json
import os
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import textwrap

from kvstore import KVStore


def make_dir():
    return tempfile.mkdtemp(prefix="kvscrash-")


def reference_simple(seed, steps=200):
    """Apply random durable ops; record (model_after_each_op, wal_size_after_op)."""
    rnd = random.Random(seed)
    directory = make_dir()
    store = KVStore(directory)
    model = {}
    history = []
    wal = os.path.join(directory, "wal.log")
    for _ in range(steps):
        key = f"key-{rnd.randrange(60)}"
        if rnd.random() < 0.65:
            value = [rnd.randrange(10**9), "s" * rnd.randrange(20)]
            store.set(key, value)
            model[key] = value
        else:
            existed = key in model
            assert store.delete(key) is existed
            model.pop(key, None)
        history.append((os.path.getsize(wal), {k: v for k, v in model.items()}))
    store.close()
    return directory, model, history


def recovered_at_size(history, size):
    """Expected state after truncating the WAL to `size` bytes (or garbage)."""
    state = {}
    for wal_size, model in history:
        if wal_size <= size:
            state = model
        else:
            break
    return state


def check_truncation_and_garbage():
    for seed in range(6):
        directory, model, history = reference_simple(seed)
        wal = os.path.join(directory, "wal.log")
        with open(wal, "rb") as f:
            data = f.read()
        cut_points = sorted(set([
            0, 1, 3, 5, 11, 12, len(data) // 3, len(data) // 2,
            max(0, len(data) - 1), max(0, len(data) - 7),
        ] + [rnd for rnd in range(0, len(data), max(1, len(data) // 17))]))
        for cut in cut_points:
            if cut > len(data):
                continue
            expected = recovered_at_size(history, cut)
            for garbage in (b"", b"GARBAGE\x00\xff" * (cut % 5)):
                case_dir = make_dir()
                with open(os.path.join(case_dir, "wal.log"), "wb") as f:
                    f.write(data[:cut] + garbage)
                store = KVStore(case_dir)
                got = {k: store.get(k) for k in store.keys()}
                assert got == expected, (seed, cut, len(garbage), got, expected)
                store.close()
                shutil.rmtree(case_dir)
        shutil.rmtree(directory)
    print("truncation/garbage checks passed")


def check_compact_content():
    for seed in range(5):
        directory, model, _history = reference_simple(seed + 100, steps=150)
        store = KVStore(directory)
        store.compact()
        assert store.keys() == sorted(model)
        for key in model:
            assert store.get(key) == model[key]
        store.set("after", {"ok": True})
        model["after"] = {"ok": True}
        victim = next(iter(model))
        store.delete(victim)
        model.pop(victim)
        store.compact()
        store.close()

        store = KVStore(directory)
        assert store.keys() == sorted(model)
        for key in model:
            assert store.get(key) == model[key]
        store.close()
        shutil.rmtree(directory)
    print("compact content checks passed")


WORKER = textwrap.dedent(
    """
    import sys
    sys.path.insert(0, sys.argv[1])
    from kvstore import KVStore
    s = KVStore(sys.argv[2])
    for i in range(20000):
        s.set("k%d" % i, "x" * 200)
        if i % 3 == 0:
            s.delete("k%d" % (i - 1))
    s.compact()
    s.set("after-compact", [1, 2, 3])
    print("done", flush=True)
    """
)


def check_kill_during_compact():
    base = os.path.dirname(os.path.abspath(__file__))
    for seed in range(8):
        directory = make_dir()
        store = KVStore(directory)
        store.set("stable", {"seed": seed})
        store.close()
        proc = subprocess.Popen(
            [sys.executable, "-c", WORKER, base, directory],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        delay = 0.15 + seed * 0.06
        try:
            out, err = proc.communicate(timeout=delay)
        except subprocess.TimeoutExpired:
            proc.send_signal(signal.SIGKILL)
            out, err = proc.communicate()
        store = KVStore(directory)
        assert store.get("stable") == {"seed": seed}, (seed, store.get("stable"))
        after = store.get("after-compact")
        assert after is None or after == [1, 2, 3]
        for key in store.keys():
            value = store.get(key)
            assert value is not None
            assert isinstance(value, (str, list, dict))
        # store remains fully writable after recovery
        store.set("post-recovery", "ok")
        assert store.get("post-recovery") == "ok"
        store.close()
        store = KVStore(directory)
        assert store.get("post-recovery") == "ok"
        store.close()
        shutil.rmtree(directory)
    print("kill-during-compact checks passed")


if __name__ == "__main__":
    check_truncation_and_garbage()
    check_compact_content()
    check_kill_during_compact()
    print("all crash checks passed")