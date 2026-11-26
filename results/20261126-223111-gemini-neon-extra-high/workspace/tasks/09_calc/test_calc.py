import os
import subprocess
import sys
from calc import run


def test_demo_and_cli():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    calc_path = os.path.join(base_dir, "examples", "demo.calc")
    out_path = os.path.join(base_dir, "examples", "demo.out")

    with open(calc_path, "r", encoding="utf-8") as f:
        src = f.read()
    with open(out_path, "r", encoding="utf-8") as f:
        expected = f.read().splitlines()

    got = run(src)
    assert got == expected, f"Got:\n{got}\nExpected:\n{expected}"

    # CLI test
    proc = subprocess.run(
        [sys.executable, os.path.join(base_dir, "calc.py"), calc_path],
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.stdout.splitlines() == expected


def test_readme_example():
    src = """\
let x = 10
print x / 4      # 5/2
print -2^2       # -4
fn fact(n) = if n <= 1 then 1 else n * fact(n - 1)
print fact(20)
print 1 / (x - 10)
print 999
"""
    assert run(src) == [
        "5/2",
        "-4",
        "2432902008176640000",
        "Error: ZeroDivisionError (line 6)",
    ]


def test_semantics_and_edge_cases():
    # Logical ops return 1/0 and are lazy
    assert run("print 5 or (1 / 0)\nprint 0 or 7\nprint 2 and 3\nprint 0 and (1 / 0)\nprint not not 5\nprint not 0") == [
        "1", "1", "1", "0", "1", "1"
    ]

    # Power & unary precedence & limits
    assert run("print -2^2\nprint --2\nprint 2^-2^2\nprint (-2)^2\nprint 0^0\nprint (1/2)^-3\nprint 2^(4/2)") == [
        "-4", "2", "1/16", "4", "1", "8", "4"
    ]
    assert run("print 2 ^ 1000")[0] == str(2**1000)
    assert run("print 2 ^ -1000")[0] == f"1/{2**1000}"
    assert run("print 2 ^ 1001") == ["Error: ValueError (line 1)"]
    assert run("print 2 ^ -1001") == ["Error: ValueError (line 1)"]
    assert run("print 2 ^ 0.5") == ["Error: TypeError (line 1)"]
    assert run("print 0 ^ -1") == ["Error: ZeroDivisionError (line 1)"]

    # Modulo
    assert run("print -7 % 3\nprint 7 % -3\nprint (6/2) % 2") == ["2", "-2", "1"]
    assert run("print 1.5 % 1") == ["Error: TypeError (line 1)"]
    assert run("print 5 % 0.5") == ["Error: TypeError (line 1)"]
    assert run("print 5 % 0") == ["Error: ZeroDivisionError (line 1)"]

    # Separate namespaces + builtin override + redefinition + declaration order
    src = """\
let f = 10
fn f(x) = x + f
print f(5)
fn f(x) = x * f
print f(5)
fn abs(x) = x + 100
print abs(-5)
"""
    assert run(src) == ["15", "50", "95"]

    # Calling function before fn declaration -> NameError
    assert run("print foo(1)\nfn foo(x) = x") == ["Error: NameError (line 1)"]

    # Builtins arity
    assert run("print abs(-3/2)\nprint min(5)\nprint max(1, 2, 3)") == ["3/2", "5", "3"]
    assert run("print abs()") == ["Error: TypeError (line 1)"]
    assert run("print abs(1, 2)") == ["Error: TypeError (line 1)"]
    assert run("print min()") == ["Error: TypeError (line 1)"]
    assert run("print max()") == ["Error: TypeError (line 1)"]

    # User function arity & recursion depth boundary (200 ok, 201 RecursionError)
    src_rec = """\
fn d(n) = if n == 0 then 0 else 1 + d(n - 1)
print d(199)
print d(200)
"""
    assert run(src_rec) == ["199", "Error: RecursionError (line 3)"]

    # Deeply nested expressions inside depth-200 recursion (tests zero Python stack growth!)
    src_deep = """\
fn d(n) = if n == 0 then 0 else (1 + (0 + (0 + (0 + (0 + d(n - 1))))))
print d(199)
"""
    assert run(src_deep) == ["199"]

    # Assignment to nonexistent var -> NameError
    assert run("x = 1") == ["Error: NameError (line 1)"]
    # Standalone expression with side effect error
    assert run("1 / 0\nprint 1") == ["Error: ZeroDivisionError (line 1)"]
    # Multiline statement error line = start line
    assert run("let a = 1\nprint (\n  1\n  / 0\n)") == ["Error: ZeroDivisionError (line 2)"]
    # Left-to-right arg eval before unknown fn check
    assert run("print nope(1 / 0)") == ["Error: ZeroDivisionError (line 1)"]
    # If greedy else + nested if
    assert run("print if 1 then 10 else 20 + 5\nprint if 0 then 10 else 20 + 5\nprint (if 1 then 10 else 20) + 5") == [
        "10", "25", "15"
    ]
    assert run("print if 1 then if 0 then 1 else 2 else 3") == ["2"]
    assert run("print if 0 then 1 else if 1 then 2 else 3") == ["2"]
    # Empty program / comments / semicolons
    assert run("") == []
    assert run("# hello\n;;;\n  \t ") == []


def test_syntax_errors():
    # Whole program parsed before execution (nothing runs on syntax error!)
    assert run("print 1\nlet x = .5") == ["Error: SyntaxError (line 2)"]
    assert run("print 1 / 0\nlet x = 5.") == ["Error: SyntaxError (line 2)"]
    assert run("print 1 + if 1 then 2 else 3") == ["Error: SyntaxError (line 1)"]
    assert run("print 1 < 2 < 3") == ["Error: SyntaxError (line 1)"]
    assert run("print 1 == 2 != 3") == ["Error: SyntaxError (line 1)"]
    assert run("fn f(a, a) = a") == ["Error: SyntaxError (line 1)"]
    assert run("let if = 1") == ["Error: SyntaxError (line 1)"]
    assert run("fn print(x) = x") == ["Error: SyntaxError (line 1)"]
    assert run("fn f(let) = 1") == ["Error: SyntaxError (line 1)"]
    assert run("print $1") == ["Error: SyntaxError (line 1)"]
    assert run("print (1 +\n2") == ["Error: SyntaxError (line 2)"]
    assert run("print (1 +\n2\n") == ["Error: SyntaxError (line 2)"]
    assert run("let x =\nprint 1") == ["Error: SyntaxError (line 1)"]
    assert run("print 1.2.3") == ["Error: SyntaxError (line 1)"]
    assert run("print +5") == ["Error: SyntaxError (line 1)"]
    assert run("print f(1,)") == ["Error: SyntaxError (line 1)"]
    assert run("fn f(a,) = a") == ["Error: SyntaxError (line 1)"]


if __name__ == "__main__":
    test_demo_and_cli()
    test_readme_example()
    test_semantics_and_edge_cases()
    test_syntax_errors()
    print("Task 09: ALL TESTS PASSED")
