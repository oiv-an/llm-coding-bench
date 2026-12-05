#!/usr/bin/env python3
import re
import sys
from fractions import Fraction


class RecursionLimit:
    def __init__(self):
        self.depth = 0

    def enter(self):
        self.depth += 1
        if self.depth > 200:
            raise RecursionError("recursion depth exceeded")

    def exit(self):
        self.depth -= 1


rec = RecursionLimit()


class Number:
    def __init__(self, value: Fraction):
        self.value = value


def is_true(v: Number) -> bool:
    return v.value != 0


def fmt(v: Number) -> str:
    f = v.value
    if f.denominator == 1:
        return str(f.numerator)
    return f"{f.numerator}/{f.denominator}"


class SyntaxErr(Exception):
    def __init__(self, line):
        self.line = line


def tokenize(source: str):
    src = source
    n = len(src)
    i = 0
    line = 1
    tokens = []
    while i < n:
        ch = src[i]
        if ch == "\n":
            line += 1
            i += 1
            continue
        if ch in " \t\r":
            i += 1
            continue
        if ch == "#":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if ch == ";":
            tokens.append((";", ";", line))
            i += 1
            continue
        if ch == "(":
            tokens.append(("(", "(", line))
            i += 1
            continue
        if ch == ")":
            tokens.append((")", ")", line))
            i += 1
            continue
        if ch == ",":
            tokens.append((",", ",", line))
            i += 1
            continue
        if ch in "+-*/%^=<>!":
            if i + 1 < n and src[i + 1] == "=" and ch in "=<>!":
                tokens.append(("op", src[i:i+2], line))
                i += 2
            elif ch == "-" and i + 1 < n and src[i+1].isdigit():
                j = i + 1
                while j < n and src[j].isdigit():
                    j += 1
                if j < n and src[j] == ".":
                    j += 1
                    while j < n and src[j].isdigit():
                        j += 1
                tokens.append(("num", src[i:j], line))
                i = j
            else:
                tokens.append(("op", ch, line))
                i += 1
            continue
        if ch.isdigit():
            j = i
            while j < n and src[j].isdigit():
                j += 1
            if j < n and src[j] == ".":
                j += 1
                while j < n and src[j].isdigit():
                    j += 1
            tokens.append(("num", src[i:j], line))
            i = j
            continue
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"):
                j += 1
            word = src[i:j]
            if word in ("let", "print", "fn", "if", "then", "else", "and", "or", "not"):
                tokens.append(("kw", word, line))
            else:
                tokens.append(("name", word, line))
            i = j
            continue
        raise SyntaxErr(line)
    tokens.append(("eof", "", line))
    return tokens


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.i = 0

    def peek(self):
        return self.tokens[self.i]

    def next(self):
        tok = self.tokens[self.i]
        self.i += 1
        return tok

    def parse(self):
        stmts = []
        while self.peek()[0] != "eof":
            stmt = self.parse_statement()
            if stmt is not None:
                stmts.append(stmt)
        return stmts

    def parse_statement(self):
        tok = self.peek()
        if tok[0] == "kw" and tok[1] == "let":
            self.next()
            name = self.expect_name()
            self.expect_op("=")
            expr = self.parse_expr()
            return ("let", name, expr, tok[2])
        if tok[0] == "kw" and tok[1] == "fn":
            self.next()
            name = self.expect_name()
            self.expect_op("(")
            params = []
            if self.peek()[0] != ")":
                params.append(self.expect_name())
                while self.peek()[0] == ",":
                    self.next()
                    params.append(self.expect_name())
            self.expect_op(")")
            self.expect_op("=")
            body = self.parse_expr()
            if len(set(params)) != len(params):
                raise SyntaxErr(tok[2])
            return ("fn", name, params, body, tok[2])
        if tok[0] == "kw" and tok[1] == "print":
            self.next()
            expr = self.parse_expr()
            return ("print", expr, tok[2])
        if tok[0] == "name":
            name = tok[1]
            self.next()
            if self.peek()[0] == "op" and self.peek()[1] == "=":
                self.next()
                expr = self.parse_expr()
                return ("assign", name, expr, tok[2])
            else:
                self.i -= 1
                expr = self.parse_expr()
                return ("expr", expr, tok[2])
        if tok[0] == "kw" and tok[1] == "if":
            expr = self.parse_expr()
            return ("expr", expr, tok[2])
        if tok[0] == ";":
            self.next()
            return None
        raise SyntaxErr(tok[2])

    def expect_name(self):
        tok = self.next()
        if tok[0] != "name":
            raise SyntaxErr(tok[2])
        return tok[1]

    def expect_op(self, op):
        tok = self.next()
        if tok[0] != "op" or tok[1] != op:
            raise SyntaxErr(tok[2])

    def expect_kw(self, kw):
        tok = self.next()
        if tok[0] != "kw" or tok[1] != kw:
            raise SyntaxErr(tok[2])

    def parse_expr(self):
        return self.parse_if()

    def parse_if(self):
        tok = self.peek()
        if tok[0] == "kw" and tok[1] == "if":
            self.next()
            cond = self.parse_or()
            self.expect_kw("then")
            a = self.parse_or()
            self.expect_kw("else")
            b = self.parse_if()
            return ("if", cond, a, b)
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.peek()[0] == "kw" and self.peek()[1] == "or":
            self.next()
            right = self.parse_and()
            left = ("or", left, right)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.peek()[0] == "kw" and self.peek()[1] == "and":
            self.next()
            right = self.parse_not()
            left = ("and", left, right)
        return left

    def parse_not(self):
        if self.peek()[0] == "kw" and self.peek()[1] == "not":
            self.next()
            operand = self.parse_comparison()
            return ("not", operand)
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_addsub()
        while self.peek()[0] == "op" and self.peek()[1] in ("==", "!=", "<", "<=", ">", ">="):
            op = self.next()[1]
            right = self.parse_addsub()
            left = ("cmp", op, left, right)
        return left

    def parse_addsub(self):
        left = self.parse_muldiv()
        while self.peek()[0] == "op" and self.peek()[1] in ("+", "-"):
            op = self.next()[1]
            right = self.parse_muldiv()
            left = ("bin", op, left, right)
        return left

    def parse_muldiv(self):
        left = self.parse_unary()
        while self.peek()[0] == "op" and self.peek()[1] in ("*", "/", "%"):
            op = self.next()[1]
            right = self.parse_unary()
            left = ("bin", op, left, right)
        return left

    def parse_unary(self):
        if self.peek()[0] == "op" and self.peek()[1] == "-":
            self.next()
            operand = self.parse_power()
            return ("neg", operand)
        return self.parse_power()

    def parse_power(self):
        left = self.parse_primary()
        if self.peek()[0] == "op" and self.peek()[1] == "^":
            self.next()
            right = self.parse_unary()
            return ("pow", left, right)
        return left

    def parse_primary(self):
        tok = self.peek()
        if tok[0] == "num":
            self.next()
            return ("num", tok[1], tok[2])
        if tok[0] == "name":
            self.next()
            if self.peek()[0] == "(":
                self.next()
                args = []
                if self.peek()[0] != ")":
                    args.append(self.parse_expr())
                    while self.peek()[0] == ",":
                        self.next()
                        args.append(self.parse_expr())
                self.expect_op(")")
                return ("call", tok[1], args, tok[2])
            return ("var", tok[1], tok[2])
        if tok[0] == "(":
            self.next()
            expr = self.parse_expr()
            self.expect_op(")")
            return expr
        raise SyntaxErr(tok[2])


class Interpreter:
    def __init__(self):
        self.vars = {}
        self.funcs = {}
        self.builtins = {
            "abs": lambda x: Number(abs(x.value)),
            "min": lambda *xs: Number(min((x.value for x in xs), default=0)),
            "max": lambda *xs: Number(max((x.value for x in xs), default=0)),
        }

    def run(self, source: str) -> list:
        try:
            tokens = tokenize(source)
            parser = Parser(tokens)
            stmts = parser.parse()
        except SyntaxErr as e:
            return [f"Error: SyntaxError (line {e.line})"]
        except Exception as e:
            return [f"Error: SyntaxError (line 1)"]

        out = []
        try:
            for stmt in stmts:
                if stmt is None:
                    continue
                line = stmt[-1] if isinstance(stmt, tuple) else 1
                if stmt[0] == "let":
                    self.vars[stmt[1]] = self.eval(stmt[2], line)
                elif stmt[0] == "fn":
                    self.funcs[stmt[1]] = (stmt[2], stmt[3])
                elif stmt[0] == "print":
                    out.append(fmt(self.eval(stmt[1], line)))
                elif stmt[0] == "assign":
                    if stmt[1] not in self.vars:
                        raise NameError(f"line {line}")
                    self.vars[stmt[1]] = self.eval(stmt[2], line)
                elif stmt[0] == "expr":
                    self.eval(stmt[1], line)
        except RecursionError as e:
            line = getattr(e, "line", 1)
            out.append(f"Error: RecursionError (line {line})")
        except ZeroDivisionError as e:
            line = getattr(e, "line", 1)
            out.append(f"Error: ZeroDivisionError (line {line})")
        except NameError as e:
            line = getattr(e, "line", 1)
            out.append(f"Error: NameError (line {line})")
        except TypeError as e:
            line = getattr(e, "line", 1)
            out.append(f"Error: TypeError (line {line})")
        except ValueError as e:
            line = getattr(e, "line", 1)
            out.append(f"Error: ValueError (line {line})")
        except Exception as e:
            line = getattr(e, "line", 1)
            out.append(f"Error: Error (line {line})")
        return out

    def eval(self, node, line=1):
        if node[0] == "num":
            s = node[1]
            if "." in s:
                return Number(Fraction(s))
            return Number(Fraction(int(s), 1))
        if node[0] == "var":
            name = node[1]
            if name in self.vars:
                return self.vars[name]
            raise NameError(f"line {line}")
        if node[0] == "call":
            name = node[1]
            args = [self.eval(a, line) for a in node[2]]
            if name in self.funcs:
                params, body = self.funcs[name]
                if len(params) != len(args):
                    raise TypeError(f"line {line}")
                saved = {p: self.vars.get(p) for p in params}
                for p, a in zip(params, args):
                    self.vars[p] = a
                try:
                    rec.enter()
                    res = self.eval(body, line)
                finally:
                    rec.exit()
                    for p in params:
                        if saved[p] is None:
                            self.vars.pop(p, None)
                        else:
                            self.vars[p] = saved[p]
                return res
            if name in self.builtins:
                try:
                    return self.builtins[name](*args)
                except Exception as e:
                    raise type(e)(f"line {line}")
            raise NameError(f"line {line}")
        if node[0] == "if":
            cond = self.eval(node[1], line)
            if is_true(cond):
                return self.eval(node[2], line)
            return self.eval(node[3], line)
        if node[0] == "or":
            left = self.eval(node[1], line)
            if is_true(left):
                return Number(Fraction(1, 1))
            right = self.eval(node[2], line)
            return Number(Fraction(1, 1) if is_true(right) else Fraction(0, 1))
        if node[0] == "and":
            left = self.eval(node[1], line)
            if not is_true(left):
                return Number(Fraction(0, 1))
            right = self.eval(node[2], line)
            return Number(Fraction(1, 1) if is_true(right) else Fraction(0, 1))
        if node[0] == "not":
            v = self.eval(node[1], line)
            return Number(Fraction(1, 1) if not is_true(v) else Fraction(0, 1))
        if node[0] == "cmp":
            left = self.eval(node[2], line)
            right = self.eval(node[3], line)
            op = node[1]
            lv, rv = left.value, right.value
            if op == "==":
                return Number(Fraction(1, 1) if lv == rv else Fraction(0, 1))
            if op == "!=":
                return Number(Fraction(1, 1) if lv != rv else Fraction(0, 1))
            if op == "<":
                return Number(Fraction(1, 1) if lv < rv else Fraction(0, 1))
            if op == "<=":
                return Number(Fraction(1, 1) if lv <= rv else Fraction(0, 1))
            if op == ">":
                return Number(Fraction(1, 1) if lv > rv else Fraction(0, 1))
            if op == ">=":
                return Number(Fraction(1, 1) if lv >= rv else Fraction(0, 1))
        if node[0] == "bin":
            left = self.eval(node[2], line)
            right = self.eval(node[3], line)
            op = node[1]
            lv, rv = left.value, right.value
            if op == "+":
                return Number(lv + rv)
            if op == "-":
                return Number(lv - rv)
            if op == "*":
                return Number(lv * rv)
            if op == "/":
                if rv == 0:
                    raise ZeroDivisionError(f"line {line}")
                return Number(lv / rv)
            if op == "%":
                if rv.denominator != 1 or lv.denominator != 1:
                    raise TypeError(f"line {line}")
                return Number(Fraction(int(lv) % int(rv), 1))
        if node[0] == "neg":
            v = self.eval(node[1], line)
            return Number(-v.value)
        if node[0] == "pow":
            left = self.eval(node[1], line)
            right = self.eval(node[2], line)
            if right.value.denominator != 1:
                raise TypeError(f"line {line}")
            exp = int(right.value)
            if abs(exp) > 1000:
                raise ValueError(f"line {line}")
            return Number(left.value ** exp)
        raise Exception(f"unknown node {node[0]} at line {line}")


def run(source: str) -> list:
    interp = Interpreter()
    return interp.run(source)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python3 calc.py file.calc", file=sys.stderr)
        sys.exit(1)
    with open(sys.argv[1], encoding="utf-8") as f:
        src = f.read()
    for line in run(src):
        print(line)
