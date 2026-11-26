"""Interpreter for a tiny expression language with exact rational numbers.

No eval/exec/ast/compile: hand-written tokenizer, recursive-descent parser and
tree-walking evaluator.
"""
import sys
from fractions import Fraction

KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}
MAX_DEPTH = 200
MAX_EXP = 1000

# token kinds
NUM, NAME, KW, OP, SEP, EOF, BAD = "NUM", "NAME", "KW", "OP", "SEP", "EOF", "BAD"

_TWO_CHAR = {"==", "!=", "<=", ">="}
_ONE_CHAR = set("+-*/%^()<>=,")
_CMP_OPS = {"==", "!=", "<", "<=", ">", ">="}


class CalcSyntaxError(Exception):
    def __init__(self, line):
        super().__init__(line)
        self.line = line


class CalcRuntimeError(Exception):
    def __init__(self, kind):
        super().__init__(kind)
        self.kind = kind


class Token:
    __slots__ = ("kind", "value", "line")

    def __init__(self, kind, value, line):
        self.kind = kind
        self.value = value
        self.line = line

    def __repr__(self):
        return f"Token({self.kind}, {self.value!r}, {self.line})"


def _last_line(source):
    return max(1, len(source.splitlines()))


def tokenize(source):
    """Return a token list. An invalid character yields a BAD token followed by EOF,
    so the parser reports it only if no earlier syntax error exists."""
    tokens = []
    i, n, line, depth = 0, len(source), 1, 0
    while i < n:
        c = source[i]
        if c == "\n":
            if depth == 0:
                tokens.append(Token(SEP, "\n", line))
            line += 1
            i += 1
        elif c in " \t\r":
            i += 1
        elif c == "#":
            while i < n and source[i] != "\n":
                i += 1
        elif c == ";":
            tokens.append(Token(SEP, ";", line))
            i += 1
        elif "0" <= c <= "9":
            j = i
            while j < n and "0" <= source[j] <= "9":
                j += 1
            int_part = source[i:j]
            if j + 1 < n and source[j] == "." and "0" <= source[j + 1] <= "9":
                k = j + 1
                while k < n and "0" <= source[k] <= "9":
                    k += 1
                frac = source[j + 1:k]
                den = 10 ** len(frac)
                value = Fraction(int(int_part) * den + int(frac), den)
                j = k
            else:
                value = Fraction(int(int_part))
            tokens.append(Token(NUM, value, line))
            i = j
        elif c == "_" or ("a" <= c <= "z") or ("A" <= c <= "Z"):
            j = i
            while j < n and (source[j] == "_" or source[j].isascii() and source[j].isalnum()):
                j += 1
            word = source[i:j]
            tokens.append(Token(KW if word in KEYWORDS else NAME, word, line))
            i = j
        elif source[i:i + 2] in _TWO_CHAR:
            tokens.append(Token(OP, source[i:i + 2], line))
            i += 2
        elif c in _ONE_CHAR:
            if c == "(":
                depth += 1
            elif c == ")" and depth > 0:
                depth -= 1
            tokens.append(Token(OP, c, line))
            i += 1
        else:
            tokens.append(Token(BAD, c, line))
            break
    tokens.append(Token(EOF, None, _last_line(source)))
    return tokens


class Parser:
    def __init__(self, tokens):
        self.toks = tokens
        self.pos = 0

    # helpers -------------------------------------------------------------
    def peek(self, offset=0):
        idx = min(self.pos + offset, len(self.toks) - 1)
        return self.toks[idx]

    def advance(self):
        tok = self.toks[self.pos]
        if tok.kind != EOF:
            self.pos += 1
        return tok

    def is_op(self, value, offset=0):
        t = self.peek(offset)
        return t.kind == OP and t.value == value

    def is_kw(self, value):
        t = self.peek()
        return t.kind == KW and t.value == value

    def fail(self, tok=None):
        raise CalcSyntaxError((tok or self.peek()).line)

    def expect_op(self, value):
        if not self.is_op(value):
            self.fail()
        return self.advance()

    def expect_kw(self, value):
        if not self.is_kw(value):
            self.fail()
        return self.advance()

    def expect_name(self):
        t = self.peek()
        if t.kind != NAME:
            self.fail()
        return self.advance().value

    # program -------------------------------------------------------------
    def parse_program(self):
        stmts = []
        while True:
            t = self.peek()
            if t.kind == EOF:
                break
            if t.kind == SEP:
                self.advance()
                continue
            stmts.append(self.parse_statement())
            t = self.peek()
            if t.kind == SEP:
                self.advance()
            elif t.kind != EOF:
                self.fail(t)
        return stmts

    def parse_statement(self):
        t = self.peek()
        line = t.line
        if t.kind == KW and t.value == "let":
            self.advance()
            name = self.expect_name()
            self.expect_op("=")
            return ("let", name, self.parse_expr(), line)
        if t.kind == KW and t.value == "print":
            self.advance()
            return ("print", self.parse_expr(), line)
        if t.kind == KW and t.value == "fn":
            self.advance()
            name = self.expect_name()
            self.expect_op("(")
            params = []
            if not self.is_op(")"):
                while True:
                    pt = self.peek()
                    pname = self.expect_name()
                    if pname in params:
                        self.fail(pt)
                    params.append(pname)
                    if self.is_op(","):
                        self.advance()
                        continue
                    break
            self.expect_op(")")
            self.expect_op("=")
            return ("fn", name, tuple(params), self.parse_expr(), line)
        if t.kind == NAME and self.is_op("=", 1):
            self.advance()
            self.advance()
            return ("assign", t.value, self.parse_expr(), line)
        return ("expr", self.parse_expr(), line)

    # expressions ---------------------------------------------------------
    def parse_expr(self):
        if self.is_kw("if"):
            self.advance()
            cond = self.parse_expr()
            self.expect_kw("then")
            a = self.parse_expr()
            self.expect_kw("else")
            b = self.parse_expr()
            return ("if", cond, a, b)
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.is_kw("or"):
            self.advance()
            left = ("or", left, self.parse_and())
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.is_kw("and"):
            self.advance()
            left = ("and", left, self.parse_not())
        return left

    def parse_not(self):
        if self.is_kw("not"):
            self.advance()
            return ("not", self.parse_not())
        return self.parse_cmp()

    def parse_cmp(self):
        left = self.parse_add()
        t = self.peek()
        if t.kind == OP and t.value in _CMP_OPS:
            self.advance()
            right = self.parse_add()
            t2 = self.peek()
            if t2.kind == OP and t2.value in _CMP_OPS:
                self.fail(t2)  # chained comparisons are forbidden
            return ("cmp", t.value, left, right)
        return left

    def parse_add(self):
        left = self.parse_mul()
        while True:
            t = self.peek()
            if t.kind == OP and t.value in ("+", "-"):
                self.advance()
                left = ("bin", t.value, left, self.parse_mul())
            else:
                return left

    def parse_mul(self):
        left = self.parse_unary()
        while True:
            t = self.peek()
            if t.kind == OP and t.value in ("*", "/", "%"):
                self.advance()
                left = ("bin", t.value, left, self.parse_unary())
            else:
                return left

    def parse_unary(self):
        if self.is_op("-"):
            self.advance()
            return ("neg", self.parse_unary())
        return self.parse_power()

    def parse_power(self):
        base = self.parse_primary()
        if self.is_op("^"):
            self.advance()
            return ("bin", "^", base, self.parse_unary())
        return base

    def parse_primary(self):
        t = self.peek()
        if t.kind == NUM:
            self.advance()
            return ("num", t.value)
        if t.kind == NAME:
            self.advance()
            if self.is_op("("):
                self.advance()
                args = []
                if not self.is_op(")"):
                    while True:
                        args.append(self.parse_expr())
                        if self.is_op(","):
                            self.advance()
                            continue
                        break
                self.expect_op(")")
                return ("call", t.value, tuple(args))
            return ("var", t.value)
        if t.kind == OP and t.value == "(":
            self.advance()
            e = self.parse_expr()
            self.expect_op(")")
            return e
        self.fail(t)


ONE = Fraction(1)
ZERO = Fraction(0)


def _builtin_abs(args):
    if len(args) != 1:
        raise CalcRuntimeError("TypeError")
    return abs(args[0])


def _builtin_min(args):
    if not args:
        raise CalcRuntimeError("TypeError")
    return min(args)


def _builtin_max(args):
    if not args:
        raise CalcRuntimeError("TypeError")
    return max(args)


BUILTINS = {"abs": _builtin_abs, "min": _builtin_min, "max": _builtin_max}


class Interpreter:
    def __init__(self):
        self.globals = {}
        self.functions = {}
        self.depth = 0

    def lookup(self, name, local):
        if local is not None and name in local:
            return local[name]
        if name in self.globals:
            return self.globals[name]
        raise CalcRuntimeError("NameError")

    def eval(self, node, local):
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "var":
            return self.lookup(node[1], local)
        if kind == "bin":
            a = self.eval(node[2], local)
            b = self.eval(node[3], local)
            return self.binop(node[1], a, b)
        if kind == "neg":
            return -self.eval(node[1], local)
        if kind == "cmp":
            a = self.eval(node[2], local)
            b = self.eval(node[3], local)
            op = node[1]
            if op == "==":
                r = a == b
            elif op == "!=":
                r = a != b
            elif op == "<":
                r = a < b
            elif op == "<=":
                r = a <= b
            elif op == ">":
                r = a > b
            else:
                r = a >= b
            return ONE if r else ZERO
        if kind == "if":
            if self.eval(node[1], local) != 0:
                return self.eval(node[2], local)
            return self.eval(node[3], local)
        if kind == "and":
            if self.eval(node[1], local) == 0:
                return ZERO
            return ONE if self.eval(node[2], local) != 0 else ZERO
        if kind == "or":
            if self.eval(node[1], local) != 0:
                return ONE
            return ONE if self.eval(node[2], local) != 0 else ZERO
        if kind == "not":
            return ONE if self.eval(node[1], local) == 0 else ZERO
        if kind == "call":
            args = [self.eval(a, local) for a in node[2]]
            return self.call(node[1], args)
        raise AssertionError(f"unknown node {kind}")

    def binop(self, op, a, b):
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if b == 0:
                raise CalcRuntimeError("ZeroDivisionError")
            return a / b
        if op == "%":
            if a.denominator != 1 or b.denominator != 1:
                raise CalcRuntimeError("TypeError")
            if b == 0:
                raise CalcRuntimeError("ZeroDivisionError")
            return Fraction(a.numerator % b.numerator)
        if op == "^":
            if b.denominator != 1:
                raise CalcRuntimeError("TypeError")
            e = b.numerator
            if abs(e) > MAX_EXP:
                raise CalcRuntimeError("ValueError")
            if a == 0 and e < 0:
                raise CalcRuntimeError("ZeroDivisionError")
            return a ** e
        raise AssertionError(op)

    def call(self, name, args):
        fn = self.functions.get(name)
        if fn is not None:
            params, body = fn
            if len(args) != len(params):
                raise CalcRuntimeError("TypeError")
            if self.depth >= MAX_DEPTH:
                raise CalcRuntimeError("RecursionError")
            self.depth += 1
            try:
                return self.eval(body, dict(zip(params, args)))
            finally:
                self.depth -= 1
        builtin = BUILTINS.get(name)
        if builtin is not None:
            return builtin(args)
        raise CalcRuntimeError("NameError")

    def exec_stmt(self, stmt, out):
        kind = stmt[0]
        if kind == "let":
            self.globals[stmt[1]] = self.eval(stmt[2], None)
        elif kind == "assign":
            value = self.eval(stmt[2], None)
            if stmt[1] not in self.globals:
                raise CalcRuntimeError("NameError")
            self.globals[stmt[1]] = value
        elif kind == "print":
            out.append(format_number(self.eval(stmt[1], None)))
        elif kind == "fn":
            self.functions[stmt[1]] = (stmt[2], stmt[3])
        else:
            self.eval(stmt[1], None)


def format_number(x):
    if x.denominator == 1:
        return str(x.numerator)
    return f"{x.numerator}/{x.denominator}"


def run(source: str) -> list:
    old_limit = sys.getrecursionlimit()
    if old_limit < 20000:
        sys.setrecursionlimit(20000)
    try:
        try:
            program = Parser(tokenize(source)).parse_program()
        except CalcSyntaxError as e:
            return [f"Error: SyntaxError (line {e.line})"]
        except RecursionError:
            return [f"Error: SyntaxError (line {_last_line(source)})"]

        out = []
        interp = Interpreter()
        for stmt in program:
            line = stmt[-1]
            try:
                interp.exec_stmt(stmt, out)
            except CalcRuntimeError as e:
                out.append(f"Error: {e.kind} (line {line})")
                break
            except ZeroDivisionError:
                out.append(f"Error: ZeroDivisionError (line {line})")
                break
            except RecursionError:
                out.append(f"Error: RecursionError (line {line})")
                break
        return out
    finally:
        sys.setrecursionlimit(old_limit)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: python3 calc.py file.calc", file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as f:
        source = f.read()
    for line in run(source):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
