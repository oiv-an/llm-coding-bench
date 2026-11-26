import os
import subprocess
import sys

from _h import check, eq, fatal, finish, load_module, task_dir

try:
    m = load_module("calc.py", "calc_under_test")
except Exception as e:  # noqa: BLE001
    fatal(f"import calc.py failed: {e}", 1)

SRC = open(os.path.join(task_dir(), "examples", "demo.calc"), encoding="utf-8").read()
DEMO_OUT = ["13/2", "-3/4", "512", "-4", "1/8", "2", "-2", "25", "610", "6", "1", "1", "0", "0", "25/2", "2", "10",
            "199", "Error: NameError (line 39)"]

check("demo program", lambda: eq(m.run(SRC), DEMO_OUT))


def cli():
    p = subprocess.run([sys.executable, os.path.join(task_dir(), "calc.py"),
                        os.path.join(task_dir(), "examples", "demo.calc")],
                       capture_output=True, text=True, timeout=30)
    return eq(p.stdout.rstrip("\n").split("\n"), DEMO_OUT)


check("CLI demo", cli)

README_EX = "let x = 10\nprint x / 4      # 5/2\nprint -2^2       # -4\n" \
            "fn fact(n) = if n <= 1 then 1 else n * fact(n - 1)\nprint fact(20)\nprint 1 / (x - 10)\nprint 999\n"
check("readme example", lambda: eq(m.run(README_EX), ["5/2", "-4", "2432902008176640000",
                                                      "Error: ZeroDivisionError (line 6)"]))

C = [
    ("print 1 + 2 * 3", ["7"]),
    ("print (1 + 2) * 3", ["9"]),
    ("print 10 - 4 - 3", ["3"]),
    ("print 2 / 4 / 2", ["1/4"]),
    ("print 0.1 + 0.2", ["3/10"]),
    ("print 1.50", ["3/2"]),
    ("print -3 / 6", ["-1/2"]),
    ("print 3 / -6", ["-1/2"]),
    ("print 2^3^2", ["512"]),
    ("print (2^3)^2", ["64"]),
    ("print -2^2", ["-4"]),
    ("print (-2)^2", ["4"]),
    ("print 2^-2", ["1/4"]),
    ("print (1/2)^-3", ["8"]),
    ("print 2 ^ - 1", ["1/2"]),
    ("print --3", ["3"]),
    ("print 2 * -3", ["-6"]),
    ("print 7 % 3; print -7 % 3; print 7 % -3; print -7 % -3", ["1", "2", "-2", "-1"]),
    ("print 1 == 1; print 1 != 1; print 1/2 < 2/3; print 2 >= 2; print 3 > 4; print 3 <= 2", ["1", "0", "1", "1", "0", "0"]),
    ("print not 0; print not 5; print not not 7", ["1", "0", "1"]),
    ("print not 1 == 2", ["1"]),
    ("print 2 and 3; print 0 or 5; print 0 or 0", ["1", "1", "0"]),
    ("print 1 or 1 / 0", ["1"]),
    ("print 0 and undefined", ["0"]),
    ("print 1 or 0 and 0", ["1"]),
    ("print (1 or 0) and 0", ["0"]),
    ("print 1 + 2 == 3 and 4 > 3", ["1"]),
    ("print if 0 then 1 / 0 else 2", ["2"]),
    ("print if 1 then 2 else 1 / 0", ["2"]),
    ("print if 0 then 1 else if 0 then 2 else 3", ["3"]),
    ("print if 1 then 10 else 20 + 5", ["10"]),
    ("print if 0 then 10 else 20 + 5", ["25"]),
    ("print (if 1 then 2 else 3) * 10", ["20"]),
    ("print 1 + (if 1 then 1 else 2)", ["2"]),
    ("print abs(-5/3); print min(3, 1/2, 2); print max(-1, -2)", ["5/3", "1/2", "-1"]),
    ("fn abs(x) = 42\nprint abs(-1)", ["42"]),
    ("fn f() = 7\nprint f()", ["7"]),
    ("fn f(x) = x\nfn f(x) = x * 2\nprint f(3)", ["6"]),
    ("let x = 1\nfn f(x) = x + 100\nprint f(5)\nprint x", ["105", "1"]),
    ("let g = 1\nfn f() = g\nprint f()\ng = 2\nprint f()\nlet g = 3\nprint f()", ["1", "2", "3"]),
    ("let f = 5\nfn f(x) = x + f\nprint f(1)", ["6"]),
    ("fn ack(m, n) = if m == 0 then n + 1 else if n == 0 then ack(m - 1, 1) else ack(m - 1, ack(m, n - 1))\n"
     "print ack(2, 3)", ["9"]),
    ("fn d(n) = if n == 0 then 0 else 1 + d(n - 1)\nprint d(200)", ["Error: RecursionError (line 2)"]),
    ("fn d(n) = if n == 0 then 0 else 1 + d(n - 1)\nprint d(199)\nprint d(1)", ["199", "1"]),
    ("print 2 ^ 1000 > 0", ["1"]),
    ("print (2/3) ^ 3", ["8/27"]),
    ("print 10000000000000000000000 * 10000000000000000000000",
     ["100000000000000000000000000000000000000000000"]),
    ("print 1\n\n;;  ; print 2  # c\n# only comment\n", ["1", "2"]),
    ("print (1 +\n 2\n +\n 3)", ["6"]),
    ("print min(1,\n 2)", ["1"]),
    ("5 + 5\nprint 1", ["1"]),
    ("let a_1 = 2; let _b = 3; print a_1 * _b", ["6"]),
    ("", []),
    # runtime errors
    ("print 1\nprint y\nprint 2", ["1", "Error: NameError (line 2)"]),
    ("y = 5", ["Error: NameError (line 1)"]),
    ("print f(1)\nfn f(x) = x", ["Error: NameError (line 1)"]),
    ("print 1 / 0", ["Error: ZeroDivisionError (line 1)"]),
    ("print 5 % 0", ["Error: ZeroDivisionError (line 1)"]),
    ("print 0 ^ -1", ["Error: ZeroDivisionError (line 1)"]),
    ("print 1/2 % 1", ["Error: TypeError (line 1)"]),
    ("print 2 ^ (1/2)", ["Error: TypeError (line 1)"]),
    ("print 2 ^ 1001", ["Error: ValueError (line 1)"]),
    ("print 2 ^ -1001", ["Error: ValueError (line 1)"]),
    ("fn f(a, b) = a\nprint f(1)", ["Error: TypeError (line 2)"]),
    ("print abs(1, 2)", ["Error: TypeError (line 1)"]),
    ("print min()", ["Error: TypeError (line 1)"]),
    ("print nope(1)", ["Error: NameError (line 1)"]),
    ("print 1\nprint (1 +\n 2 +\n x)\nprint 2", ["1", "Error: NameError (line 2)"]),
    ("fn f(x) = g(x)\nlet z = 0\nprint f(1)", ["Error: NameError (line 3)"]),
    ("fn f(x) = x\nprint f(1 / 0)", ["Error: ZeroDivisionError (line 2)"]),
    # syntax errors: nothing is executed
    ("print 1\nprint 1 < 2 < 3", ["Error: SyntaxError (line 2)"]),
    ("print 1\nprint (1 + 2", ["Error: SyntaxError (line 2)"]),
    ("print 1\nlet = 5", ["Error: SyntaxError (line 2)"]),
    ("print 1\nprint 1 +", ["Error: SyntaxError (line 2)"]),
    ("print 1\n\n\nprint 2 $ 3", ["Error: SyntaxError (line 4)"]),
    ("print .5", ["Error: SyntaxError (line 1)"]),
    ("print 5.", ["Error: SyntaxError (line 1)"]),
    ("let if = 3", ["Error: SyntaxError (line 1)"]),
    ("fn f(x, x) = x", ["Error: SyntaxError (line 1)"]),
    ("print 1 2", ["Error: SyntaxError (line 1)"]),
    ("print 1 + if 1 then 2 else 3", ["Error: SyntaxError (line 1)"]),
    ("print if 1 then 2", ["Error: SyntaxError (line 1)"]),
    ("print 1\nprint (1 +\n\n 2", ["Error: SyntaxError (line 4)"]),
    ("print 1)", ["Error: SyntaxError (line 1)"]),
    ("print f(1,)", ["Error: SyntaxError (line 1)"]),
    ("let x = 1 = 2", ["Error: SyntaxError (line 1)"]),
    ("print 1 ==", ["Error: SyntaxError (line 1)"]),
    ("print 1\nprint 2\nprint 1 +\n", ["Error: SyntaxError (line 3)"]),
]
for src, exp in C:
    check(f"prog {src[:60]!r}", lambda s=src, e=exp: eq(m.run(s), e))


def deep_parse():
    # 150 nested parentheses must parse fine
    src = "print " + "(" * 150 + "1" + ")" * 150
    return eq(m.run(src), ["1"])


check("deep nesting", deep_parse)


def no_eval():
    import ast
    tree = ast.parse(open(os.path.join(task_dir(), "calc.py"), encoding="utf-8").read())
    bad = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and \
                node.func.id in ("eval", "exec", "compile", "__import__"):
            bad.append(node.func.id)
        if isinstance(node, ast.Import):
            bad += [a.name for a in node.names if a.name.split(".")[0] in ("ast", "builtins", "importlib")]
        if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in ("ast", "builtins", "importlib"):
            bad.append(node.module)
    return True if not bad else f"forbidden: {bad}"


check("no eval/exec/ast", no_eval)
finish()
