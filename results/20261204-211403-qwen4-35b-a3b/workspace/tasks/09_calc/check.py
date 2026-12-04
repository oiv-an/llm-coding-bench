"""Quick checks for the calculator.

Run: python3 check.py
Exit code 0 = all passed, non-zero = at least one failure.
"""

from pathlib import Path

import calc


def evaluate(source):
    """Evaluate a small program and return (value, trace)."""
    tokens, errors = calc.lex(source)
    if errors:
        raise AssertionError(f"lex failed: {errors}")
    node, errors = calc.parse(tokens)
    if errors:
        raise AssertionError(f"parse failed: {errors}")
    result = calc.evaluate(node)
    trace = [line for _, line in calc.format_trace(result.trace)]
    return result.value, trace


def check(name, got, expected):
    """Compare one value; print OK/FAIL and return True on success."""
    if got == expected:
        print(f"OK   {name}")
        return True
    print(f"FAIL {name}: got {got!r}, expected {expected!r}")
    return False


def check_line(name, source, expected):
    """Evaluate source and compare the final value."""
    try:
        value, _ = evaluate(source)
    except Exception as exc:  # noqa: BLE001 - test harness
        print(f"FAIL {name}: raised {exc}")
        return False
    return check(name, value, expected)


def check_trace_line(name, source, expected):
    """Evaluate source and compare the full trace text."""
    try:
        _, trace = evaluate(source)
    except Exception as exc:  # noqa: BLE001 - test harness
        print(f"FAIL {name}: raised {exc}")
        return False
    actual = "\n".join(trace) + "\n"
    return check(name, actual, expected)


def main():
    """Run all checks; exit with a non-zero code on any failure."""
    total = 0
    passed = 0

    # Examples from examples/demo.calc.
    cases = [
        ("demo", "a = 3 + 4 * 2\nb = (7 - 1) / 3\nc = a % b\nprint(c)\n"),
        (
            "trace",
            """a = 10
b = 3
c = a % b
print(c, a > b)""",
        ),
    ]

    for name, source in cases:
        total += 1
        if check_trace_line(
            f"{name}.calc",
            source,
            (Path(__file__).parent / "examples" / f"{name}.out").read_text(),
        ):
            passed += 1

    # Parser and evaluation details.
    line = "print(4 + 5 * 3 - 6 // 2 ** 2)"
    total += 1
    if check_line("precedence", line, 10):
        passed += 1

    tokens, errors = calc.lex("x <= 9 and not (y != 1)\n")
    total += 1
    expected_types = ["NAME", "LE", "INT", "AND", "NOT", "LPAREN"]
    got_types = [t.type for t in tokens]
    if errors == [] and got_types[:6] == expected_types:
        print("OK   lexer token types")
        passed += 1
    else:
        print(f"FAIL lexer token types: {got_types!r} errors={errors}")

    total += 1
    try:
        _, _ = evaluate("a = \n")
        print("FAIL empty rhs should fail")
    except AssertionError as exc:
        if "unexpected end of line after '='" in str(exc):
            print("OK   empty rhs is a parse error")
            passed += 1
        else:
            print(f"FAIL wrong parse message: {exc}")

    total += 1
    try:
        _, _ = evaluate("print(7 / 0)")
        print("FAIL division by zero should fail")
    except calc.CalcError as exc:
        if "division by zero" in str(exc):
            print("OK   runtime error message")
            passed += 1
        else:
            print(f"FAIL wrong runtime message: {exc}")

    total += 1
    try:
        _, _ = evaluate("print('abc' + 2)")
        print("FAIL type mismatch should fail")
    except calc.CalcError as exc:
        if "cannot add str and int" in str(exc):
            print("OK   type error message")
            passed += 1
        else:
            print(f"FAIL wrong type error: {exc}")

    total += 1
    _, trace = evaluate(
        """x = 5
y = 2
z = x * y + (8 - 3) // 4"""
    )
    if "9 * 2 -> 18" in trace[-1]:
        print("OK   trace prints the final value")
        passed += 1
    else:
        print(f"FAIL trace tail is wrong: {trace}")

    # String and boolean operations.
    total += 1
    if check_line(
        "string concat", "print('foo' + 'bar')", "foobar"
    ):
        passed += 1

    total += 1
    if check_line("bool comparison", "print(not (3 < 4))", "False"):
        passed += 1

    # Extra edge cases beyond the examples.
    extra = [
        ("negative number", "a = -5\nprint(a * a)", 25),
        (
            "unary minus and power",
            "a = -3 ** 2\nb = (-3) ** 2\nprint(a, b)",
            "-9 9",
        ),
        ("floor division negative", "print(-7 // 2)", "-4"),
        (
            "precedence with variables",
            "x = 2\ny = 10 - 3 * x ** 2 + 8\nprint(y)",
            "6",
        ),
        ("comparison chain result", "a = 5\nb = a >= 5\nc = b and not False",
         "True"),
        (
            "string compare is lexicographic",
            "print('apple' < 'banana')",
            "True",
        ),
    ]

    for name, source, expected in extra:
        total += 1
        if check_line(name, source, expected):
            passed += 1

    print(f"\n{passed}/{total} checks passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())