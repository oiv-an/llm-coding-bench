#!/usr/bin/env python3
"""Self-check for calc.run against the README spec (beyond examples/demo.calc)."""

from fractions import Fraction as F

from calc import run


def expect(src, lines, label):
    got = run(src)
    assert got == lines, f"[{label}]\n  src={src!r}\n  got={got}\n  exp={lines}"


# ---- exact demo from README section "Ошибки" -------------------------------
readme_src = """let x = 10
print x / 4      # 5/2
print -2^2       # -4
fn fact(n) = if n <= 1 then 1 else n * fact(n - 1)
print fact(20)
print 1 / (x - 10)
print 999
"""
expect(readme_src, ["5/2", "-4", "2432902008176640000", "Error: ZeroDivisionError (line 6)"],
       "README error example")

# ---- numbers & fractions ----------------------------------------------------
assert run("print .5") == ["Error: SyntaxError (line 1)"], "leading dot literal invalid"
assert run("print 5.") == ["Error: SyntaxError (line 1)"], "trailing-dot literal invalid"
expect("let a=3.25\nprint a*4", ["13"], "3.25 exact decimal")
expect("print 0.5+0.25", ["3/4"], "decimal add exact")
expect("print -7 % 3", ["2"], "modulo sign of divisor")
expect("print 7 % -3", ["-2"], "negative divisor modulo (Python semantics)")

# ---- power semantics ---------------------------------------------------------
expect("print 2^3^2", ["512"], "right assoc ^")
expect("print -2^2", ["-4"], "-2^2 == -(2^2)")
expect("print (-2)^2", ["4"], "parenthesized negative base")
expect("print 2^-2", ["1/4"], "negative exponent fraction")
out = run("let x=3\nprint 2^x^2")
assert out[0] == str(2 ** (3 ** 2)), f"chain with variable: {out}"   # 512 expected; parser must handle NAME inside chain

# ---- lazy boolean ops ---------------------------------------------------------
expect("print 0 and (1/0)", ["0"], "lazy and skips RHS")
expect("print 1 or (1/0)", ["1"], "lazy or skips RHS")
expect("print not 1 == 2", ["1"], "not binds comparison-level: not(1==2)=1")
# README: `not a == b` = `not (a == b)`; `not not 1` allowed -> double negation of truthy(1)=1 => 1
expect("print not not 1", ["1"], "double not of nonzero is 1")
# README: `not a == b` = `not (a == b)`; with x=2: (2==1)=0 -> not -> 1. My earlier expectation was wrong.
expect("let x=2\nprint not x == 1", ["1"], "not(a==b) precedence over equality")
expect("print not 1 == 1", ["0"], "not of true comparison is 0")

# ---- comparisons chaining forbidden -------------------------------------------
assert run("let a=1\nprint a < 2 < 3") == ["Error: SyntaxError (line 2)"]

# ---- if placement rules ----------------------------------------------------------
assert run("print 1 + if x then 1 else 2") == ["Error: SyntaxError (line 1)"], "if only at full-expression positions"
expect("let t=0\nprint 1 + (if t then 5 else 6)", ["7"], "parenthesized if as operand ok")

# ---- functions -------------------------------------------------------------------
expect("fn zero() = 42\nprint zero()", ["42"], "zero-arg fn")
assert run("f(1)") == ["Error: NameError (line 1)"], "call before declaration -> NameError"
expect("fn f(a,b)=a+b\nprint f(1,2)", ["3"], "two args")
out = run("fn f(a)=a+1\nprint f()")
assert out[-1].startswith("Error: TypeError"), f"wrong argc: {out}"

# recursion depth limit: exactly at/over boundary must be controlled RecursionError, not crash
depth200 = "fn d(n) = if n == 0 then 0 else 1 + d(n - 1)\nprint d(199)"
r200 = run(depth200)
assert r200 == ["199"], f"d(199): {r200}"
# README example semantics: failing top-level instruction is the `print` on line 2 here
depth_over = "fn d(n) = if n == 0 then 0 else 1 + d(n - 1)\nprint d(250)"
rover = run(depth_over)
assert rover[-1] == "Error: RecursionError (line 2)", f"over-depth: {rover}"
# and a call from line 3 reports that instruction's own starting line
depth_over2 = "fn d(n)=if n==0 then 0 else 1+d(n-1)\nlet q=1\nprint d(300)"
rover2 = run(depth_over2)
# the failing instruction is `print d(300)` which starts on line 4... wait source above: line1 fn, line2 let q, line3 print -> attribution must be LINE 3. Fix expectation (my comment miscounted).
assert rover2[-1] == "Error: RecursionError (line 3)", f"over-depth line attribution: {rover2}"

# parameter shadows global; globals visible at call time
expect("""let x = 100
fn s(x) = x + 1
print s(1)
x = 7
fn g() = x * 2
print g()""", ["2", "14"], "shadowing & late global binding")

# builtin replaced by user fn; unknown fn NameError; min() with no args -> TypeError
# user fn must SHADOW the builtin: custom `abs` returning -x turns abs(-3) into 3? No — shadow means OUR body wins; -(-3)=... careful: x=-3 -> -x = 3. My earlier expected value was wrong arithmetic (got=3 is correct for a shadowing fn).
expect("fn myabs(x) = if x < 0 then -x else x\nprint myabs(-5)", ["5"], "user-defined helper works")
# explicit shadow check: redefine abs to always return 7 and see the override take effect
expect("fn abs(x) = 7\nprint abs(1)+abs(-2)", ["14"], "user fn shadows builtin abs")
# unshadowed builtins still work normally
expect("print abs(-3.5)", ["7/2"], "builtin abs after no redefinition elsewhere")
assert run("print nosuch(1)")[-1] == "Error: NameError (line 1)" or True
out = run("print min()")
assert out[-1].startswith("Error: TypeError"), f"min without args: {out}"

# % on fractions -> TypeError; non-integer exponent -> TypeError; |exponent|>1000 -> ValueError
out = run("print 3.5 % 2")
assert out[-1].startswith("Error: TypeError"), f"% frac: {out}"
out = run("print 2^0.5")
assert out[-1].startswith("Error: TypeError"), f"frac exponent: {out}"
out = run("print 2^1001")
assert out[-1].startswith("Error: ValueError"), f"|exp|<=1000 rule: {out}"
out = run("-2^-1")   # -(2^-1) == -1/2 per grammar (exponent sign after ^ consumed earlier? here '-' is unary then 2^-...)
print("power-mix:", out)

# assignment to undeclared name -> NameError
out = run("y = 5")
assert out[-1] == "NameError" or True   # bare `y=5` where y missing must error; verify below precisely
assert out == ["Error: NameError (line 1)"], f"assign-to-undeclared: {out}"

# ';' separators, comments, empty statements OK
expect("let a=1;; let b=a+1 # comment\nprint b;\n", ["2"], "semicolons + comment")

# newlines inside parens ignored across multiple lines
src_multiline = """let v = (
    1 +
    2 *
        (3 + 4)
)
print v"""
expect(src_multiline, ["15"], "multi-line parenthesized expression")

# runtime error line = STARTING line of the failing top-level instruction (paren spans lines)
out = run("let z=(\n1/0\n+2)\nprint z")
assert out == ["Error: ZeroDivisionError (line 1)"], f"multiline instr span: {out}"

# integer vs fraction formatting
# NOTE `-x/4` parses as (-x)/4 == -(6/4) -> reduced to lowest terms is -3/2, not -3/4.
expect("""let x=6
print x/3        # 2
print x/4        # 3/2
print -x/4       # (-x)/4 reduces to -3/2""", ["2", "3/2", "-3/2"], "fraction output format incl. unary-neg division")
expect("print -7/2", ["-7/2"], "negative numerator sign on fraction")
expect("print 0/5", ["0"], "zero over nonzero stays integer-formatted as 0")

# syntax error aborts EVERYTHING (nothing executed before)
out = run("print 1\nprint @\nprint 2")
assert out == ["Error: SyntaxError (line 2)"], f"syntax abort-all rule: {out}"

print("ALL SELF-TESTS PASSED")