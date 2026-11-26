"""Task 09: interpreter of a small expression language (stdlib only).

Exact rational arithmetic via fractions.Fraction. No eval/exec/ast/compile.
Whole program is parsed before execution; runtime errors stop the program.
"""

import re
import sys
from fractions import Fraction

KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}
NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
NUM_RE = re.compile(r"[0-9]+(?:\.[0-9]+)?")
TWO_OPS = {"==", "!=", "<=", ">="}
ONE_OPS = set("+-*/%^<>=(),;")
CMP_OPS = {"==", "!=", "<", "<=", ">", ">="}


class CalcSyntaxError(Exception):
    def __init__(self, line):
        self.line = line


class CalcRuntimeError(Exception):
    def __init__(self, kind):
        self.kind = kind


# ---------------- tokenizer ----------------

def tokenize(source):
    tokens = []  # (kind, value, line)
    i = 0
    line = 1
    depth = 0
    n = len(source)
    last_line = source.count("\n") + 1
    while i < n:
        ch = source[i]
        if ch == "\n":
            if depth == 0:
                tokens.append(("SEP", ";", line))
            line += 1
            i += 1
            continue
        if ch in " \t\r":
            i += 1
            continue
        if ch == "#":
            while i < n and source[i] != "\n":
                i += 1
            continue
        if ch == ";":
            tokens.append(("SEP", ";", line))
            i += 1
            continue
        two = source[i:i + 2]
        if two in TWO_OPS:
            tokens.append(("OP", two, line))
            i += 2
            continue
        if ch in ONE_OPS:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            tokens.append(("OP", ch, line))
            i += 1
            continue
        if ch.isdigit():
            m = NUM_RE.match(source, i)
            text = m.group()
            tokens.append(("NUM", text, line))
            i = m.end()
            # a digit/letter/dot right after a number is an unexpected symbol
            if i < n and (source[i].isalnum() or source[i] in "._"):
                raise CalcSyntaxError(line)
            continue
        if ch.isalpha() or ch == "_":
            m = NAME_RE.match(source, i)
            text = m.group()
            kind = "KW" if text in KEYWORDS else "NAME"
            tokens.append((kind, text, line))
            i = m.end()
            continue
        raise CalcSyntaxError(line)
    tokens.append(("EOF", "", last_line))
    return tokens


# ---------------- parser ----------------
# AST nodes are tuples; first element is the node kind.

class Parser:
    def __init__(self, tokens):
        self.toks = tokens
        self.pos = 0

    def peek(self):
        return self.toks[self.pos]

    def next(self):
        t = self.toks[self.pos]
        self.pos += 1
        return t

    def error(self):
        raise CalcSyntaxError(self.peek()[2])

    def accept(self, kind, value=None):
        t = self.peek()
        if t[0] == kind and (value is None or t[1] == value):
            self.pos += 1
            return t
        return None

    def expect(self, kind, value=None):
        t = self.accept(kind, value)
        if t is None:
            self.error()
        return t

    def parse_program(self):
        stmts = []
        while self.accept("SEP"):
            pass
        while self.peek()[0] != "EOF":
            stmts.append(self.parse_statement())
            t = self.peek()
            if t[0] == "EOF":
                break
            if t[0] != "SEP":
                self.error()
            while self.accept("SEP"):
                pass
        return stmts

    def parse_statement(self):
        line = self.peek()[2]
        t = self.peek()
        if t[0] == "KW" and t[1] == "let":
            self.next()
            name = self.expect("NAME")[1]
            self.expect("OP", "=")
            return ("let", name, self.parse_expr(), line)
        if t[0] == "KW" and t[1] == "print":
            self.next()
            return ("print", self.parse_expr(), line)
        if t[0] == "KW" and t[1] == "fn":
            self.next()
            name = self.expect("NAME")[1]
            self.expect("OP", "(")
            params = []
            if not self.accept("OP", ")"):
                while True:
                    p = self.expect("NAME")[1]
                    if p in params:
                        raise CalcSyntaxError(self.toks[self.pos - 1][2])
                    params.append(p)
                    if self.accept("OP", ")"):
                        break
                    self.expect("OP", ",")
            self.expect("OP", "=")
            return ("fn", name, params, self.parse_expr(), line)
        if t[0] == "NAME":
            nxt = self.toks[self.pos + 1]
            if nxt[0] == "OP" and nxt[1] == "=":
                self.next()
                self.next()
                return ("assign", t[1], self.parse_expr(), line)
        return ("expr", self.parse_expr(), line)

    # full expression: if-expr allowed here
    def parse_expr(self):
        t = self.peek()
        if t[0] == "KW" and t[1] == "if":
            self.next()
            cond = self.parse_expr()
            self.expect("KW", "then")
            a = self.parse_expr()
            self.expect("KW", "else")
            b = self.parse_expr()
            return ("if", cond, a, b)
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.accept("KW", "or"):
            left = ("or", left, self.parse_and())
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.accept("KW", "and"):
            left = ("and", left, self.parse_not())
        return left

    def parse_not(self):
        if self.accept("KW", "not"):
            return ("not", self.parse_not())
        return self.parse_cmp()

    def parse_cmp(self):
        left = self.parse_add()
        t = self.peek()
        if t[0] == "OP" and t[1] in CMP_OPS:
            op = self.next()[1]
            right = self.parse_add()
            t = self.peek()
            if t[0] == "OP" and t[1] in CMP_OPS:
                self.error()  # chains are forbidden
            return ("cmp", op, left, right)
        return left

    def parse_add(self):
        left = self.parse_mul()
        while True:
            t = self.peek()
            if t[0] == "OP" and t[1] in ("+", "-"):
                op = self.next()[1]
                left = ("bin", op, left, self.parse_mul())
            else:
                return left

    def parse_mul(self):
        left = self.parse_unary()
        while True:
            t = self.peek()
            if t[0] == "OP" and t[1] in ("*", "/", "%"):
                op = self.next()[1]
                left = ("bin", op, left, self.parse_unary())
            else:
                return left

    def parse_unary(self):
        if self.accept("OP", "-"):
            return ("neg", self.parse_unary())
        return self.parse_pow()

    def parse_pow(self):
        base = self.parse_atom()
        if self.accept("OP", "^"):
            return ("pow", base, self.parse_unary())
        return base

    def parse_atom(self):
        t = self.peek()
        if t[0] == "NUM":
            self.next()
            return ("num", Fraction(t[1]))
        if t[0] == "NAME":
            self.next()
            if self.accept("OP", "("):
                args = []
                if not self.accept("OP", ")"):
                    while True:
                        args.append(self.parse_expr())
                        if self.accept("OP", ")"):
                            break
                        self.expect("OP", ",")
                return ("call", t[1], args)
            return ("var", t[1])
        if t[0] == "OP" and t[1] == "(":
            self.next()
            inner = self.parse_expr()
            self.expect("OP", ")")
            return inner
        self.error()


# ---------------- evaluator ----------------

MAX_DEPTH = 200


def fmt(value):
    if value.denominator == 1:
        return str(value.numerator)
    return f"{value.numerator}/{value.denominator}"


class Interpreter:
    def __init__(self):
        self.globals = {}
        self.functions = {}
        self.depth = 0
        self.out = []

    def truth(self, v):
        return v != 0

    def one_zero(self, b):
        return Fraction(1 if b else 0)

    def eval(self, node, env):
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "var":
            name = node[1]
            if name in env:
                return env[name]
            if name in self.globals:
                return self.globals[name]
            raise CalcRuntimeError("NameError")
        if kind == "neg":
            return -self.eval(node[1], env)
        if kind == "bin":
            op = node[1]
            a = self.eval(node[2], env)
            b = self.eval(node[3], env)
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
        if kind == "pow":
            a = self.eval(node[1], env)
            b = self.eval(node[2], env)
            if b.denominator != 1:
                raise CalcRuntimeError("TypeError")
            e = b.numerator
            if abs(e) > 1000:
                raise CalcRuntimeError("ValueError")
            if a == 0 and e < 0:
                raise CalcRuntimeError("ZeroDivisionError")
            return a ** e
        if kind == "cmp":
            op = node[1]
            a = self.eval(node[2], env)
            b = self.eval(node[3], env)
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
            return self.one_zero(r)
        if kind == "and":
            a = self.eval(node[1], env)
            if not self.truth(a):
                return Fraction(0)
            return self.one_zero(self.truth(self.eval(node[2], env)))
        if kind == "or":
            a = self.eval(node[1], env)
            if self.truth(a):
                return Fraction(1)
            return self.one_zero(self.truth(self.eval(node[2], env)))
        if kind == "not":
            return self.one_zero(not self.truth(self.eval(node[1], env)))
        if kind == "if":
            if self.truth(self.eval(node[1], env)):
                return self.eval(node[2], env)
            return self.eval(node[3], env)
        if kind == "call":
            name = node[1]
            args = [self.eval(a, env) for a in node[2]]
            return self.call(name, args)
        raise CalcRuntimeError("TypeError")

    def call(self, name, args):
        if name in self.functions:
            params, body = self.functions[name]
            if len(args) != len(params):
                raise CalcRuntimeError("TypeError")
            if self.depth >= MAX_DEPTH:
                raise CalcRuntimeError("RecursionError")
            self.depth += 1
            try:
                return self.eval(body, dict(zip(params, args)))
            finally:
                self.depth -= 1
        if name == "abs":
            if len(args) != 1:
                raise CalcRuntimeError("TypeError")
            return abs(args[0])
        if name in ("min", "max"):
            if not args:
                raise CalcRuntimeError("TypeError")
            return (min if name == "min" else max)(args)
        raise CalcRuntimeError("NameError")

    def run_program(self, stmts):
        for stmt in stmts:
            kind = stmt[0]
            line = stmt[-1]
            try:
                if kind == "let":
                    self.globals[stmt[1]] = self.eval(stmt[2], {})
                elif kind == "assign":
                    if stmt[1] not in self.globals:
                        raise CalcRuntimeError("NameError")
                    self.globals[stmt[1]] = self.eval(stmt[2], {})
                elif kind == "print":
                    self.out.append(fmt(self.eval(stmt[1], {})))
                elif kind == "fn":
                    self.functions[stmt[1]] = (stmt[2], stmt[3])
                else:  # bare expression
                    self.eval(stmt[1], {})
            except CalcRuntimeError as e:
                self.out.append(f"Error: {e.kind} (line {line})")
                return
            except RecursionError:
                self.out.append(f"Error: RecursionError (line {line})")
                return


def run(source: str) -> list:
    # Deep user recursion (up to 200 calls) needs headroom for the
    # interpreter's own Python frames; restore the limit afterwards.
    old_limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old_limit, 20000))
    try:
        try:
            tokens = tokenize(source)
            stmts = Parser(tokens).parse_program()
        except CalcSyntaxError as e:
            return [f"Error: SyntaxError (line {e.line})"]
        interp = Interpreter()
        interp.run_program(stmts)
        return interp.out
    finally:
        sys.setrecursionlimit(old_limit)


if __name__ == "__main__":
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        source = f.read()
    for line in run(source):
        print(line)
