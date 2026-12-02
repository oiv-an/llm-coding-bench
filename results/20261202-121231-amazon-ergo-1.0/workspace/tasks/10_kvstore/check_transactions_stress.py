#!/usr/bin/env python3
"""Randomized differential test of nested transactions and restarts."""

import random
import shutil
import tempfile

from kvstore import KVStore


def run(seed):
    rnd = random.Random(seed)
    directory = tempfile.mkdtemp(prefix="kvstx-")
    store = KVStore(directory)
    model = {}
    stack = []

    def visible():
        merged = dict(model)
        for layer in stack:
            for key, (deleted, value) in layer.items():
                if deleted:
                    merged.pop(key, None)
                else:
                    merged[key] = value
        return merged

    for step in range(400):
        choice = rnd.random()
        if choice < 0.35:
            key = f"k{rnd.randrange(30)}"
            value = {"step": step, "items": [rnd.randrange(10)]}
            store.set(key, value)
            if stack:
                stack[-1][key] = (False, value)
            else:
                model[key] = value
        elif choice < 0.5:
            key = f"k{rnd.randrange(30)}"
            expected = key in visible()
            assert store.delete(key) is expected, (seed, step, key)
            if stack:
                stack[-1][key] = (True, None)
            else:
                model.pop(key, None)
        elif choice < 0.62:
            store.begin()
            stack.append({})
        elif choice < 0.75:
            if stack:
                changes = stack.pop()
                if stack:
                    stack[-1].update(changes)
                else:
                    for key, (deleted, value) in changes.items():
                        if deleted:
                            model.pop(key, None)
                        else:
                            model[key] = value
                store.commit()
            else:
                try:
                    store.commit()
                    raise AssertionError("commit without tx should fail")
                except RuntimeError:
                    pass
        elif choice < 0.85:
            if stack:
                stack.pop()
                store.rollback()
            else:
                try:
                    store.rollback()
                    raise AssertionError("rollback without tx should fail")
                except RuntimeError:
                    pass
        elif choice < 0.93:
            store.close()
            store = KVStore(directory)
            stack = []
            assert store.keys() == sorted(model), (seed, step, "reopen")
        else:
            if not stack:
                store.compact()
                assert store.keys() == sorted(model)
            else:
                try:
                    store.compact()
                    raise AssertionError("compact in tx should fail")
                except RuntimeError:
                    pass

        current = visible()
        assert store.keys() == sorted(current), (seed, step, "keys")
        for key in current:
            assert store.get(key) == current[key], (seed, step, key)
        if rnd.random() < 0.05:
            key = f"k{rnd.randrange(30)}"
            store.set(key, "clobber")
            if stack:
                stack[-1][key] = (False, "clobber")
            else:
                model[key] = "clobber"
            assert store.get(key) == "clobber"

    store.close()
    store = KVStore(directory)
    assert store.keys() == sorted(model), (seed, "final")
    for key in model:
        assert store.get(key) == model[key]
    store.close()
    shutil.rmtree(directory)


for seed in range(20):
    run(seed)
print("transaction stress checks passed")