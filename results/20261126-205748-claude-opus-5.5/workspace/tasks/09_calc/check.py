from calc import run

with open("examples/demo.calc", encoding="utf-8") as f:
    src = f.read()
with open("examples/demo.out", encoding="utf-8") as f:
    exp = f.read().splitlines()
got = run(src)
bad = 0
if got != exp:
    bad += 1
    print("DEMO MISMATCH")
    for a, b in zip(got, exp):
        print(("  " if a == b else "!!"), a, "|", b)
    print(got[len(exp):], exp[len(got):])

readme = """let x = 10
print x / 4      # 5/2
print -2^2       # -4
fn fact(n) = if n <= 1 then 1 else n * fact(n - 1)
print fact(20)
print 1 / (x - 10)
print 999
"""

cases = [
    (readme, ["5/2", "-4", "2432902008176640000", "Error: ZeroDivisionError (line 6)"]),
    ("print 1 + if 1 then 1 else 2", ["Error: SyntaxError (line 1)"]),
    ("print 1 + (if 0 then 1 else 2)", ["3"]),
    ("print 1\nprint 1 < 2 < 3", ["Error: SyntaxError (line 2)"]),
    ("print (1 < 2) < 3", ["1"]),
    ("print 1\nprint .5", ["Error: SyntaxError (line 2)"]),
    ("print 5.", ["Error: SyntaxError (line 1)"]),
    ("print 3.25", ["13/4"]),
    ("print 0.10", ["1/10"]),
    ("print (1 +\n2", ["Error: SyntaxError (line 2)"]),
    ("print (1 +\n2\n", ["Error: SyntaxError (line 2)"]),
    ("print 1 $ 2", ["Error: SyntaxError (line 1)"]),
    ("print 1\n\nlet = 2\nprint $", ["Error: SyntaxError (line 3)"]),
    ("let if = 1", ["Error: SyntaxError (line 1)"]),
    ("fn f(a, a) = a", ["Error: SyntaxError (line 1)"]),
    ("fn f() = 7; print f()", ["7"]),
    ("print f()\nfn f() = 1", ["Error: NameError (line 1)"]),
    ("y = 1", ["Error: NameError (line 1)"]),
    ("print 2 ^ 1001", ["Error: ValueError (line 1)"]),
    ("print 2 ^ (1/2)", ["Error: TypeError (line 1)"]),
    ("print 2 ^ -2; print 2^-2^2", ["1/4", "1/16"]),
    ("print 5 % 0", ["Error: ZeroDivisionError (line 1)"]),
    ("print 1/2 % 1", ["Error: TypeError (line 1)"]),
    ("print abs(1, 2)", ["Error: TypeError (line 1)"]),
    ("print min()", ["Error: TypeError (line 1)"]),
    ("fn f(x) = x\nprint f(1, 2)", ["Error: TypeError (line 2)"]),
    ("fn abs(x) = 42\nprint abs(-1)", ["42"]),
    ("fn d(n) = if n == 0 then 0 else 1 + d(n - 1)\nprint d(199)\nprint d(200)", ["199", "Error: RecursionError (line 3)"]),
    ("fn inf(n) = inf(n + 1)\nprint 1\nprint inf(0)", ["1", "Error: RecursionError (line 3)"]),
    ("print not 1 == 2; print not not 1; print not 0 and 0", ["1", "1", "0"]),
    ("print 1 or 1/0; print 0 and 1/0", ["1", "0"]),
    ("print 2 or 0; print 3 and 4", ["1", "1"]),
    ("print if 0 then 1 else if 0 then 2 else 3", ["3"]),
    ("print if 1 then 2 else 3 + 4", ["2"]),
    ("print if 0 then 2 else 3 + 4", ["7"]),
    ("print -3/2; print 6/4; print -(-3)", ["-3/2", "3/2", "3"]),
    ("let a = 1\nprint a\n\n  print\n(1)", ["Error: SyntaxError (line 4)"]),
    ("print 1;;; ;print 2", ["1", "2"]),
    ("let a = 1 let b = 2", ["Error: SyntaxError (line 1)"]),
    ("print max(1,\n 2,\n 3)", ["3"]),
    ("let x = 1\nfn g() = x\nlet x = 2\nprint g()", ["2"]),
    ("print 1 +", ["Error: SyntaxError (line 1)"]),
    ("print 1\n1 + \n", ["Error: SyntaxError (line 2)"]),
    ("print 7 % -3; print -7 % 3", ["-2", "2"]),
    ("print 0 ^ -1", ["Error: ZeroDivisionError (line 1)"]),
    ("print имя", ["Error: SyntaxError (line 1)"]),
    ("", []),
    ("# only comment", []),
    ("print 2*3^2; print -2^-2", ["18", "-1/4"]),
    ("print 1 == 1 == 1", ["Error: SyntaxError (line 1)"]),
    ("print (1)\n)", ["Error: SyntaxError (line 2)"]),
]
for src, exp in cases:
    got = run(src)
    if got != exp:
        bad += 1
        print("FAIL", repr(src), got, exp)

deep = "print " + "(" * 500 + "1" + ")" * 500
assert run(deep) == ["1"]
print("ok" if not bad else f"{bad} failed")
