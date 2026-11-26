"""Tiny test harness: each test file collects checks and prints one JSON line at the end."""
import importlib.util
import json
import os
import sys
import traceback

RESULTS = {"passed": 0, "total": 0, "fails": []}


def task_dir():
    return os.path.abspath(sys.argv[1])


def load_module(filename, name=None):
    path = os.path.join(task_dir(), filename)
    name = name or os.path.splitext(filename)[0] + "_under_test"
    sys.path.insert(0, task_dir())
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check(name, fn):
    RESULTS["total"] += 1
    try:
        ok = fn()
        if ok is None or ok is True:
            RESULTS["passed"] += 1
            return
        RESULTS["fails"].append(f"{name}: {str(ok)[:300]}")
    except Exception as e:  # noqa: BLE001
        tb = traceback.format_exception_only(type(e), e)[-1].strip()
        RESULTS["fails"].append(f"{name}: {tb[:300]}")


def eq(got, exp):
    if got == exp:
        return True
    return f"got {got!r}, expected {exp!r}"


def raises(exc, fn, *a, **kw):
    try:
        r = fn(*a, **kw)
    except exc:
        return True
    except Exception as e:  # noqa: BLE001
        return f"raised {type(e).__name__} instead of {exc.__name__}"
    return f"no exception, returned {r!r}"


def fatal(msg, total):
    RESULTS["total"] = total
    RESULTS["fails"].append(msg)
    finish()


def finish():
    sys.stdout.flush()
    print("\n@@RESULT@@" + json.dumps(RESULTS, ensure_ascii=False))
    sys.stdout.flush()
    os._exit(0)
