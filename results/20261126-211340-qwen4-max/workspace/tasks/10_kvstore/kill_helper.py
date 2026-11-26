"""Helper: open store, start compact(), SIGKILL self at a random hook point."""
import os
import random
import signal
import sys

import kvstore
from kvstore import KVStore

rng = random.Random()
point = rng.randint(0, 5)
hits = 0


def maybe_die():
    global hits
    hits += 1
    if hits == point:
        os.kill(os.getpid(), signal.SIGKILL)


real_open = open
real_replace = os.replace
real_fsync = os.fsync


def hooked_open(*a, **kw):
    maybe_die()
    return real_open(*a, **kw)


def hooked_replace(*a, **kw):
    maybe_die()
    return real_replace(*a, **kw)


def hooked_fsync(*a, **kw):
    maybe_die()
    return real_fsync(*a, **kw)


s = KVStore(sys.argv[1])
kvstore.open = hooked_open
kvstore.os.replace = hooked_replace
kvstore.os.fsync = hooked_fsync
s.compact()
# if we survived all hooks, finish normally
kvstore.open = real_open
kvstore.os.replace = real_replace
kvstore.os.fsync = real_fsync
s.close()
