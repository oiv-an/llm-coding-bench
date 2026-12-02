#!/usr/bin/env python3
"""Tiny expression language interpreter (rational arithmetic, no eval/ast)."""

import sys
from fractions import Fraction

sys.setrecursionlimit(20000)

KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}
COMPARISONS = {"==", "!=", "<", "<=", ">", ">="}


class SyntaxFailure(Exception):
    def __init__(self, line):
        self.line = line


class RuntimeFailure(Exception):
    def __init__(self, kind):
        self.kind = kind


class Token:
    __slots__ = ("kind", "value", "line")

    def __init__(self, kind, value, line):
        self.kind = kind
        self.value = value
        self.line = line

    def __repr__(self):
        return f"Token({self.kind!r}, {self.value!r}, line={self.line})"


class Lexer:
    def __init__(self, source):
        self.source = source
        self.pos = 0
        self.line = 1
        self.depth = 0
        self.length = len(source)
        self.eof_line = source.count("\n") + 1

    def next_token(self):
        while True:
            if self.pos >= self.length:
                return Token("EOF", None, self.eof_line)
            ch = self.source[self.pos]

            if ch in " \t\r":
                self.pos += 1
                continue
            if ch == "#":
                while self.pos < self.length and self.source[self.pos] != "\n":
                    self.pos += 1
                continue
            if ch == "\n":
                line = self.line
                self.line += 1
                self.pos += 1
                if self.depth == 0:
                    return Token("NEWLINE", "\n", line)
                continue
            break

        line = self.line
        ch = self.source[self.pos]

        if ch == "(":
            self.depth += 1
            self.pos += 1
            return Token("(", "(", line)
        if ch == ")":
            self.depth -= 1
            self.pos += 1
            return Token(")", ")", line)
        if ch == ";":
            self.pos += 1
            return Token(";", ";", line)
        if ch == ",":
            self.pos += 1
            return Token(",", ",", line)

        if "0" <= ch <= "9":
            start = self.pos
            while self.pos < self.length and "0" <= self.source[self.pos] <= "9":
                self.pos += 1
            if (
                self.pos + 1 < self.length
                and self.source[self.pos] == "."
                and "0" <= self.source[self.pos + 1] <= "9"
            ):
                self.pos += 1
                while self.pos < self.length and "0" <= self.source[self.pos] <= "9":
                    self.pos += 1
            return Token("NUMBER", self.source[start:self.pos], line)

        if ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ch == "_":
            start = self.pos
            while self.pos < self.length and (
                ("a" <= self.source[self.pos] <= "z")
                or ("A" <= self.source[self.pos] <= "Z")
                or ("0" <= self.source[self.pos] <= "9")
                or self.source[self.pos] == "_"
            ):
                self.pos += 1
            word = self.source[start:self.pos]
            if word in KEYWORDS:
                return Token(word, word, line)
            return Token("NAME", word, line)

        two = self.source[self.pos:self.pos + 2]
        if two in ("==", "!=", "<=", ">="):
            self.pos += 2
            return Token(two, two, line)
        if ch in "=<>+-*/%^":
            self.pos += 1
            return Token(ch, ch, line)

        raise SyntaxFailure(line)


class Parser:
    def __init__(self, source):
        self.lexer = Lexer(source)
        self.current = self.lexer.next_token()
        self.lookahead = None

    def advance(self):
        if self.lookahead is not None:
            self.current = self.lookahead
            self.lookahead = None
        else:
            self.current = self.lexer.next_token()

    def peek_next(self):
        if self.lookahead is None:
            self.lookahead = self.lexer.next_token()
        return self.lookahead

    def expect(self, kind):
        if self.current.kind != kind:
            raise SyntaxFailure(self.current.line)
        token = self.current
        self.advance()
        return token

    def parse_program(self):
        statements = []
        while True:
            while self.current.kind in ("NEWLINE", ";"):
                self.advance()
            if self.current.kind == "EOF":
                break
            statements.append(self.parse_statement())
            if self.current.kind not in ("NEWLINE", ";", "EOF"):
                raise SyntaxFailure(self.current.line)
        return statements

    def parse_statement(self):
        token = self.current
        if token.kind == "let":
            self.advance()
            name = self.expect("NAME")
            self.expect("=")
            expr = self.parse_expr()
            return ("let", name.value, expr, token.line)
        if token.kind == "print":
            self.advance()
            expr = self.parse_expr()
            return ("print", expr, token.line)
        if token.kind == "fn":
            self.advance()
            name = self.expect("NAME")
            self.expect("(")
            params = []
            seen = set()
            if self.current.kind != ")":
                while True:
                    param = self.expect("NAME")
                    if param.value in seen:
                        raise SyntaxFailure(param.line)
                    seen.add(param.value)
                    params.append(param.value)
                    if self.current.kind == ",":
                        self.advance()
                        continue
                    break
            self.expect(")")
            self.expect("=")
            body = self.parse_expr()
            return ("fn", name.value, params, body, token.line)
        if token.kind == "NAME" and self.peek_next().kind == "=":
            self.advance()
            self.advance()
            expr = self.parse_expr()
            return ("assign", token.value, expr, token.line)
        expr = self.parse_expr()
        return ("expr", expr, token.line)

    def parse_expr(self):
        if self.current.kind == "if":
            self.advance()
            condition = self.parse_expr()
            self.expect("then")
            then_branch = self.parse_expr()
            self.expect("else")
            else_branch = self.parse_expr()
            return ("if", condition, then_branch, else_branch)
        return self.parse_or()

    def parse_or(self):
        node = self.parse_and()
        while self.current.kind == "or":
            self.advance()
            node = ("or", node, self.parse_and())
        return node

    def parse_and(self):
        node = self.parse_not()
        while self.current.kind == "and":
            self.advance()
            node = ("and", node, self.parse_not())
        return node

    def parse_not(self):
        if self.current.kind == "not":
            self.advance()
            return ("not", self.parse_not())
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_add()
        if self.current.kind in COMPARISONS:
            op = self.current.kind
            self.advance()
            right = self.parse_add()
            if self.current.kind in COMPARISONS:
                raise SyntaxFailure(self.current.line)
            return ("cmp", op, left, right)
        return left

    def parse_add(self):
        node = self.parse_mul()
        while self.current.kind in ("+", "-"):
            op = self.current.kind
            self.advance()
            node = ("bin", op, node, self.parse_mul())
        return node

    def parse_mul(self):
        node = self.parse_unary()
        while self.current.kind in ("*", "/", "%"):
            op = self.current.kind
            self.advance()
            node = ("bin", op, node, self.parse_unary())
        return node

    def parse_unary(self):
        if self.current.kind == "-":
            self.advance()
            return ("neg", self.parse_unary())
        return self.parse_power()

    def parse_power(self):
        base = self.parse_atom()
        if self.current.kind == "^":
            self.advance()
            exponent = self.parse_unary()
            return ("pow", base, exponent)
        return base

    def parse_atom(self):
        token = self.current
        if token.kind == "NUMBER":
            self.advance()
            if "." in token.value:
                whole, frac = token.value.split(".")
                value = Fraction(int(whole + frac), 10 ** len(frac))
            else:
                value = Fraction(int(token.value))
            return ("num", value)
        if token.kind == "NAME":
            self.advance()
            if self.current.kind == "(":
                self.advance()
                args = []
                if self.current.kind != ")":
                    while True:
                        args.append(self.parse_expr())
                        if self.current.kind == ",":
                            self.advance()
                            continue
                        break
                self.expect(")")
                return ("call", token.value, args)
            return ("var", token.value)
        if token.kind == "(":
            self.advance()
            node = self.parse_expr()
            self.expect(")")
            return node
        raise SyntaxFailure(token.line)


class Interpreter:
    def __init__(self):
        self.variables = {}
        self.functions = {}
        self.output = []
        self.call_depth = 0

    def run(self, source):
        try:
            statements = Parser(source).parse_program()
        except SyntaxFailure as exc:
            return [f"Error: SyntaxError (line {exc.line})"]

        for statement in statements:
            try:
                self.execute(statement)
            except RuntimeFailure as exc:
                line = statement[-1]
                self.output.append(f"Error: {exc.kind} (line {line})")
                break
        return self.output

    def execute(self, statement):
        kind = statement[0]
        if kind == "let":
            _, name, expr, _line = statement
            self.variables[name] = self.evaluate(expr, {})
        elif kind == "assign":
            _, name, expr, _line = statement
            if name not in self.variables:
                raise RuntimeFailure("NameError")
            self.variables[name] = self.evaluate(expr, {})
        elif kind == "print":
            _, expr, _line = statement
            self.output.append(format_value(self.evaluate(expr, {})))
        elif kind == "fn":
            _, name, params, body, _line = statement
            self.functions[name] = (params, body)
        else:
            self.evaluate(statement[1], {})

    def evaluate(self, node, local_vars):
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "var":
            name = node[1]
            if name in local_vars:
                return local_vars[name]
            if name in self.variables:
                return self.variables[name]
            raise RuntimeFailure("NameError")
        if kind == "neg":
            return -self.evaluate(node[1], local_vars)
        if kind == "not":
            return Fraction(0 if self.evaluate(node[1], local_vars) else 1)
        if kind == "and":
            left = self.evaluate(node[1], local_vars)
            if not left:
                return Fraction(0)
            return Fraction(1 if self.evaluate(node[2], local_vars) else 0)
        if kind == "or":
            left = self.evaluate(node[1], local_vars)
            if left:
                return Fraction(1)
            return Fraction(1 if self.evaluate(node[2], local_vars) else 0)
        if kind == "if":
            condition = self.evaluate(node[1], local_vars)
            return self.evaluate(node[2] if condition else node[3], local_vars)
        if kind == "cmp":
            return self.compare(node[1], self.evaluate(node[2], local_vars), self.evaluate(node[3], local_vars))
        if kind == "bin":
            return self.binary(node[1], self.evaluate(node[2], local_vars), self.evaluate(node[3], local_vars))
        if kind == "pow":
            base = self.evaluate(node[1], local_vars)
            exponent = self.evaluate(node[2], local_vars)
            if exponent.denominator != 1:
                raise RuntimeFailure("TypeError")
            power = int(exponent)
            if abs(power) > 1000:
                raise RuntimeFailure("ValueError")
            try:
                return base ** power
            except ZeroDivisionError:
                raise RuntimeFailure("ZeroDivisionError") from None
        if kind == "call":
            args = [self.evaluate(arg, local_vars) for arg in node[2]]
            return self.call(node[1], args)
        raise RuntimeFailure("NameError")

    def compare(self, op, left, right):
        if op == "==":
            result = left == right
        elif op == "!=":
            result = left != right
        elif op == "<":
            result = left < right
        elif op == "<=":
            result = left <= right
        elif op == ">":
            result = left > right
        else:
            result = left >= right
        return Fraction(1 if result else 0)

    def binary(self, op, left, right):
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op == "/":
            if right == 0:
                raise RuntimeFailure("ZeroDivisionError")
            return left / right
        if op == "%":
            if left.denominator != 1 or right.denominator != 1:
                raise RuntimeFailure("TypeError")
            if right == 0:
                raise RuntimeFailure("ZeroDivisionError")
            return Fraction(int(left) % int(right))
        raise RuntimeFailure("TypeError")

    def call(self, name, args):
        if name in self.functions:
            params, body = self.functions[name]
            if len(args) != len(params):
                raise RuntimeFailure("TypeError")
            self.call_depth += 1
            if self.call_depth > 200:
                self.call_depth -= 1
                raise RuntimeFailure("RecursionError")
            try:
                local_vars = dict(zip(params, args))
                return self.evaluate(body, local_vars)
            finally:
                self.call_depth -= 1

        if name == "abs":
            if len(args) != 1:
                raise RuntimeFailure("TypeError")
            return abs(args[0])
        if name in ("min", "max"):
            if len(args) < 1:
                raise RuntimeFailure("TypeError")
            result = args[0]
            for value in args[1:]:
                if (name == "min" and value < result) or (name == "max" and value > result):
                    result = value
            return result
        raise RuntimeFailure("NameError")


def format_value(value):
    if value.denominator == 1:
        return str(value.numerator)
    return f"{value.numerator}/{value.denominator}"


def run(source: str) -> list:
    return Interpreter().run(source)


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        source = f.read()
    for line in run(source):
        print(line)


if __name__ == "__main__":
    main()