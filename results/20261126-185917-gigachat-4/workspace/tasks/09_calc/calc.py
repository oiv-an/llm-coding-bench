#!/usr/bin/env python3
import sys
from fractions import Fraction


class SyntaxErr(Exception):
    def __init__(self, line):
        self.line = line


class RunErr(Exception):
    def __init__(self, kind, line):
        self.kind = kind
        self.line = line


KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}


class Token:
    __slots__ = ("kind", "value", "line")

    def __init__(self, kind, value, line):
        self.kind = kind
        self.value = value
        self.line = line


def tokenize(src):
    tokens = []
    i = 0
    line = 1
    n = len(src)
    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            i += 1
            continue
        if c in " \t\r":
            i += 1
            continue
        if c == "#":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if c == ";":
            tokens.append(Token("sep", ";", line))
            i += 1
            continue
        if c.isalpha() or c == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"):
                j += 1
            word = src[i:j]
            if word in KEYWORDS:
                tokens.append(Token("kw", word, line))
            else:
                tokens.append(Token("name", word, line))
            i = j
            continue
        if c.isdigit():
            j = i
            while j < n and src[j].isdigit():
                j += 1
            if j < n and src[j] == ".":
                j += 1
                while j < n and src[j].isdigit():
                    j += 1
            tokens.append(Token("num", src[i:j], line))
            i = j
            continue
        if c == ".":
            if i + 1 < n and src[i + 1].isdigit():
                j = i + 1
                while j < n and src[j].isdigit():
                    j += 1
                tokens.append(Token("num", src[i:j], line))
                i = j
                continue
            raise SyntaxErr(line)
        if c == "=":
            if i + 1 < n and src[i + 1] == "=":
                tokens.append(Token("op", "==", line))
                i += 2
            else:
                tokens.append(Token("op", "=", line))
                i += 1
            continue
        if c == "!" and i + 1 < n and src[i + 1] == "=":
            tokens.append(Token("op", "!=", line))
            i += 2
            continue
        if c == "<":
            if i + 1 < n and src[i + 1] == "=":
                tokens.append(Token("op", "<=", line))
                i += 2
            else:
                tokens.append(Token("op", "<", line))
                i += 1
            continue
        if c == ">":
            if i + 1 < n and src[i + 1] == "=":
                tokens.append(Token("op", ">=", line))
                i += 2
            else:
                tokens.append(Token("op", ">", line))
                i += 1
            continue
        if c in "+-*/%^(),":
            tokens.append(Token("op", c, line))
            i += 1
            continue
        raise SyntaxErr(line)
    return tokens


class Parser:
    def __init__(self, tokens, src_lines):
        self.tokens = tokens
        self.pos = 0
        self.src_lines = src_lines

    def peek(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def next(self):
        t = self.peek()
        if t:
            self.pos += 1
        return t

    def line(self):
        t = self.peek()
        return t.line if t else len(self.src_lines)

    def parse(self):
        stmts = []
        while self.pos < len(self.tokens):
            t = self.peek()
            if t.kind == "sep":
                self.next()
                continue
            stmts.append(self.statement())
        return stmts

    def statement(self):
        t = self.peek()
        if t is None:
            raise SyntaxErr(self.line())
        if t.kind == "kw":
            if t.value == "let":
                return self.let_stmt()
            if t.value == "print":
                return self.print_stmt()
            if t.value == "fn":
                return self.fn_stmt()
        if t.kind == "name":
            nxt = self.tokens[self.pos + 1] if self.pos + 1 < len(self.tokens) else None
            if nxt and nxt.kind == "op" and nxt.value == "=":
                return self.assign_stmt()
        return ("expr", self.expr())

    def let_stmt(self):
        self.next()
        t = self.next()
        if t is None or t.kind != "name":
            raise SyntaxErr(t.line if t else self.line())
        name = t.value
        self.expect_op("=")
        value = self.expr()
        return ("let", name, value)

    def assign_stmt(self):
        name = self.next().value
        self.expect_op("=")
        value = self.expr()
        return ("assign", name, value)

    def print_stmt(self):
        self.next()
        value = self.expr()
        return ("print", value)

    def fn_stmt(self):
        self.next()
        t = self.next()
        if t is None or t.kind != "name":
            raise SyntaxErr(t.line if t else self.line())
        name = t.value
        self.expect_op("(")
        params = []
        if self.peek() and self.peek().kind == "op" and self.peek().value == ")":
            self.next()
        else:
            while True:
                p = self.next()
                if p is None or p.kind != "name":
                    raise SyntaxErr(p.line if p else self.line())
                if p.value in params:
                    raise SyntaxErr(p.line)
                params.append(p.value)
                nxt = self.peek()
                if nxt and nxt.kind == "op" and nxt.value == ",":
                    self.next()
                    continue
                self.expect_op(")")
                break
        self.expect_op("=")
        body = self.expr()
        return ("fn", name, params, body)

    def expect_op(self, val):
        t = self.next()
        if t is None or t.kind != "op" or t.value != val:
            raise SyntaxErr(t.line if t else self.line())

    def expect_kw(self, val):
        t = self.next()
        if t is None or t.kind != "kw" or t.value != val:
            raise SyntaxErr(t.line if t else self.line())

    def expr(self):
        return self.if_expr()

    def if_expr(self):
        t = self.peek()
        if t and t.kind == "kw" and t.value == "if":
            self.next()
            cond = self.expr()
            self.expect_kw("then")
            a = self.expr()
            self.expect_kw("else")
            b = self.expr()
            return ("if", cond, a, b)
        return self.or_expr()

    def or_expr(self):
        left = self.and_expr()
        while True:
            t = self.peek()
            if t and t.kind == "kw" and t.value == "or":
                self.next()
                right = self.and_expr()
                left = ("or", left, right)
            else:
                break
        return left

    def and_expr(self):
        left = self.not_expr()
        while True:
            t = self.peek()
            if t and t.kind == "kw" and t.value == "and":
                self.next()
                right = self.not_expr()
                left = ("and", left, right)
            else:
                break
        return left

    def not_expr(self):
        t = self.peek()
        if t and t.kind == "kw" and t.value == "not":
            self.next()
            return ("not", self.cmp_expr())
        return self.cmp_expr()

    def cmp_expr(self):
        left = self.add_expr()
        t = self.peek()
        if t and t.kind == "op" and t.value in ("==", "!=", "<", "<=", ">", ">="):
            self.next()
            right = self.add_expr()
            nxt = self.peek()
            if nxt and nxt.kind == "op" and nxt.value in ("==", "!=", "<", "<=", ">", ">="):
                raise SyntaxErr(nxt.line)
            return ("cmp", t.value, left, right)
        return left

    def add_expr(self):
        left = self.mul_expr()
        while True:
            t = self.peek()
            if t and t.kind == "op" and t.value in ("+", "-"):
                self.next()
                right = self.mul_expr()
                left = ("bin", t.value, left, right)
            else:
                break
        return left

    def mul_expr(self):
        left = self.unary_expr()
        while True:
            t = self.peek()
            if t and t.kind == "op" and t.value in ("*", "/", "%"):
                self.next()
                right = self.unary_expr()
                left = ("bin", t.value, left, right)
            else:
                break
        return left

    def unary_expr(self):
        t = self.peek()
        if t and t.kind == "op" and t.value == "-":
            self.next()
            return ("neg", self.pow_expr())
        return self.pow_expr()

    def pow_expr(self):
        left = self.primary()
        t = self.peek()
        if t and t.kind == "op" and t.value == "^":
            self.next()
            right = self.unary_expr()
            return ("pow", left, right)
        return left

    def primary(self):
        t = self.next()
        if t is None:
            raise SyntaxErr(self.line())
        if t.kind == "num":
            if "." in t.value:
                return ("num", Fraction(t.value))
            return ("num", Fraction(int(t.value), 1))
        if t.kind == "name":
            nxt = self.peek()
            if nxt and nxt.kind == "op" and nxt.value == "(":
                self.next()
                args = []
                if self.peek() and self.peek().kind == "op" and self.peek().value == ")":
                    self.next()
                else:
                    while True:
                        args.append(self.expr())
                        nxt2 = self.peek()
                        if nxt2 and nxt2.kind == "op" and nxt2.value == ",":
                            self.next()
                            continue
                        self.expect_op(")")
                        break
                return ("call", t.value, args)
            return ("var", t.value)
        if t.kind == "op" and t.value == "(":
            inner = self.expr()
            self.expect_op(")")
            return inner
        raise SyntaxErr(t.line)


class Interp:
    def __init__(self):
        self.globals = {}
        self.funcs = {}
        self.depth = 0
        self.output = []

    def truthy(self, v):
        return v != 0

    def fmt(self, v):
        if isinstance(v, Fraction):
            if v.denominator == 1:
                return str(v.numerator)
            return f"{v.numerator}/{v.denominator}"
        return str(v)

    def stmt_line(self, stmt, idx):
        return idx + 1

    def run(self, stmts):
        out = []
        for idx, stmt in enumerate(stmts):
            try:
                res = self.exec_stmt(stmt, idx)
                if res is not None:
                    out.extend(res)
            except RunErr as e:
                out.append(f"Error: {e.kind} (line {e.line})")
                return out
            except RecursionError:
                out.append(f"Error: RecursionError (line {self.stmt_line(stmt, idx)})")
                return out
        return out

    def exec_stmt(self, stmt, idx):
        kind = stmt[0]
        if kind == "let":
            self.globals[stmt[1]] = self.eval(stmt[2], idx + 1)
        elif kind == "assign":
            if stmt[1] not in self.globals:
                raise RunErr("NameError", idx + 1)
            self.globals[stmt[1]] = self.eval(stmt[2], idx + 1)
        elif kind == "print":
            v = self.eval(stmt[1], idx + 1)
            self.output.append(self.fmt(v))
        elif kind == "fn":
            self.funcs[stmt[1]] = (stmt[2], stmt[3])
        elif kind == "expr":
            self.eval(stmt[1], idx + 1)

    def eval(self, node, line):
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "var":
            name = node[1]
            if name in self.globals:
                return self.globals[name]
            raise RunErr("NameError", line)
        if kind == "if":
            cond = self.eval(node[1], line)
            if self.truthy(cond):
                return self.eval(node[2], line)
            return self.eval(node[3], line)
        if kind == "or":
            left = self.eval(node[1], line)
            if self.truthy(left):
                return Fraction(1)
            right = self.eval(node[2], line)
            return Fraction(1) if self.truthy(right) else Fraction(0)
        if kind == "and":
            left = self.eval(node[1], line)
            if not self.truthy(left):
                return Fraction(0)
            right = self.eval(node[2], line)
            return Fraction(1) if self.truthy(right) else Fraction(0)
        if kind == "not":
            v = self.eval(node[1], line)
            return Fraction(1) if not self.truthy(v) else Fraction(0)
        if kind == "cmp":
            a = self.eval(node[2], line)
            b = self.eval(node[3], line)
            op = node[1]
            if op == "==":
                return Fraction(1) if a == b else Fraction(0)
            if op == "!=":
                return Fraction(1) if a != b else Fraction(0)
            if op == "<":
                return Fraction(1) if a < b else Fraction(0)
            if op == "<=":
                return Fraction(1) if a <= b else Fraction(0)
            if op == ">":
                return Fraction(1) if a > b else Fraction(0)
            if op == ">=":
                return Fraction(1) if a >= b else Fraction(0)
        if kind == "bin":
            a = self.eval(node[2], line)
            b = self.eval(node[3], line)
            op = node[1]
            if op == "+":
                return a + b
            if op == "-":
                return a - b
            if op == "*":
                return a * b
            if op == "/":
                if b == 0:
                    raise RunErr("ZeroDivisionError", line)
                return a / b
            if op == "%":
                if a.denominator != 1 or b.denominator != 1:
                    raise RunErr("TypeError", line)
                return Fraction(int(a) % int(b), 1)
        if kind == "neg":
            return -self.eval(node[1], line)
        if kind == "pow":
            base = self.eval(node[1], line)
            exp = self.eval(node[2], line)
            if exp.denominator != 1:
                raise RunErr("TypeError", line)
            ei = int(exp)
            if abs(ei) > 1000:
                raise RunErr("ValueError", line)
            if ei >= 0:
                return base ** ei
            return Fraction(1, 1) / (base ** (-ei))
        if kind == "call":
            name = node[1]
            args = [self.eval(a, line) for a in node[2]]
            if name in self.funcs:
                params, body = self.funcs[name]
                if len(params) != len(args):
                    raise RunErr("TypeError", line)
                if self.depth > 200:
                    raise RunErr("RecursionError", line)
                saved = {p: self.globals.get(p) for p in params}
                try:
                    self.depth += 1
                    for p, v in zip(params, args):
                        self.globals[p] = v
                    res = self.eval(body, line)
                finally:
                    self.depth -= 1
                    for p in params:
                        if saved[p] is None:
                            self.globals.pop(p, None)
                        else:
                            self.globals[p] = saved[p]
                return res
            if name == "abs":
                if len(args) != 1:
                    raise RunErr("TypeError", line)
                v = args[0]
                return -v if v < 0 else v
            if name == "min":
                if len(args) < 1:
                    raise RunErr("TypeError", line)
                return min(args)
            if name == "max":
                if len(args) < 1:
                    raise RunErr("TypeError", line)
                return max(args)
            raise RunErr("NameError", line)
        raise RunErr("TypeError", line)


def run(source):
    lines = source.splitlines()
    try:
        tokens = tokenize(source)
    except SyntaxErr as e:
        return [f"Error: SyntaxError (line {e.line})"]
    try:
        parser = Parser(tokens, lines)
        stmts = parser.parse()
    except SyntaxErr as e:
        return [f"Error: SyntaxError (line {e.line})"]
    interp = Interp()
    return interp.run(stmts)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 calc.py file.calc")
    with open(sys.argv[1], encoding="utf-8") as f:
        src = f.read()
    for line in run(src):
        print(line)
