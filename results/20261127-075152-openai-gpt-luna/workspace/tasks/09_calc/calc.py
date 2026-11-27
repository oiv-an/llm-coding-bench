#!/usr/bin/env python3
"""A small exact-rational expression language interpreter."""

import re
import sys
from fractions import Fraction

KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}
TOKEN_RE = re.compile(r"\s+|#[^\n]*|(?:[0-9]+\.[0-9]+|[0-9]+)|[A-Za-z_][A-Za-z0-9_]*|==|!=|<=|>=|[()+*/%^,;=<>-]")
BINARY_OPS = {"+", "-", "*", "/", "%", "^", "==", "!=", "<", "<=", ">", ">=", "and", "or"}


class ParseError(Exception):
    def __init__(self, line):
        self.line = line


def tokenize(source):
    tokens = []
    pos = 0
    line = 1
    paren_depth = 0
    stack = []
    last = None
    while pos < len(source):
        match = TOKEN_RE.match(source, pos)
        if not match:
            raise ParseError(line)
        value = match.group()
        if value.startswith("#"):
            line += value.count("\n")
        elif value.isspace():
            newlines = value.count("\n")
            if newlines and paren_depth == 0 and tokens and tokens[-1][0] != ";" and last not in BINARY_OPS | {"=", "if", "then", "else", ",", "not"}:
                tokens.append((";", line))
            line += newlines
        else:
            tokens.append((value, line))
            last = value
            if value == "(":
                paren_depth += 1
                stack.append(line)
            elif value == ")":
                paren_depth -= 1
                if paren_depth < 0:
                    raise ParseError(line)
                stack.pop()
        pos = match.end()
    if stack:
        raise ParseError(line)
    return tokens


class Parser:
    def __init__(self, source):
        self.tokens = tokenize(source)
        self.i = 0
        self.last_line = max(1, source.count("\n") + (0 if source.endswith("\n") else 1))

    def peek(self, value=None):
        if self.i >= len(self.tokens):
            return None if value is None else False
        token = self.tokens[self.i]
        return token if value is None else token[0] == value

    def take(self, value=None):
        token = self.peek()
        if token is None or (value is not None and token[0] != value):
            raise ParseError(token[1] if token else self.last_line)
        self.i += 1
        return token

    def name(self):
        value, line = self.take()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value) or value in KEYWORDS:
            raise ParseError(line)
        return value

    def program(self):
        result = []
        while self.peek() is not None:
            while self.peek(";"):
                self.take(";")
            if self.peek() is None:
                break
            result.append(self.instruction())
            if self.peek(";"):
                while self.peek(";"):
                    self.take(";")
            elif self.peek() is not None:
                raise ParseError(self.peek()[1])
        return result

    def instruction(self):
        value, line = self.peek()
        if value == "let":
            self.take(); name = self.name(); self.take("=")
            return ("let", name, self.expression(), line)
        if value == "print":
            self.take()
            return ("print", self.expression(), line)
        if value == "fn":
            self.take(); name = self.name(); self.take("(")
            params = []
            if not self.peek(")"):
                params.append(self.name())
                while self.peek(","):
                    self.take(","); params.append(self.name())
            if len(set(params)) != len(params):
                raise ParseError(line)
            self.take(")"); self.take("=")
            return ("fn", name, params, self.expression(), line)
        if value not in KEYWORDS and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value) and self.i + 1 < len(self.tokens) and self.tokens[self.i + 1][0] == "=":
            name = self.take()[0]; self.take("=")
            return ("assign", name, self.expression(), line)
        return ("expr", self.expression(), line)

    def expression(self):
        if self.peek("if"):
            self.take("if")
            cond = self.expression()
            self.take("then")
            yes = self.expression()
            self.take("else")
            no = self.expression()
            return ("if", cond, yes, no)
        return self.or_expr()

    def or_expr(self):
        node = self.and_expr()
        while self.peek("or"):
            self.take(); node = ("or", node, self.and_expr())
        return node

    def and_expr(self):
        node = self.not_expr()
        while self.peek("and"):
            self.take(); node = ("and", node, self.not_expr())
        return node

    def not_expr(self):
        if self.peek("not"):
            self.take()
            return ("not", self.not_expr())
        return self.compare()

    def compare(self):
        node = self.add()
        if self.peek() and self.peek()[0] in ("==", "!=", "<", "<=", ">", ">="):
            op = self.take()[0]
            node = ("compare", op, node, self.add())
            if self.peek() and self.peek()[0] in ("==", "!=", "<", "<=", ">", ">="):
                raise ParseError(self.peek()[1])
        return node

    def add(self):
        node = self.mul()
        while self.peek() and self.peek()[0] in ("+", "-"):
            op = self.take()[0]
            node = (op, node, self.mul())
        return node

    def mul(self):
        node = self.unary()
        while self.peek() and self.peek()[0] in ("*", "/", "%"):
            op = self.take()[0]
            node = (op, node, self.unary())
        return node

    def unary(self):
        if self.peek("-"):
            self.take()
            return ("neg", self.unary())
        return self.power()

    def power(self):
        node = self.primary()
        if self.peek("^"):
            self.take()
            node = ("^", node, self.unary())
        return node

    def primary(self):
        token = self.peek()
        if token is None:
            raise ParseError(self.last_line)
        value, line = token
        if value == "(":
            self.take(); node = self.expression(); self.take(")")
            return node
        if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
            self.take()
            return ("number", Fraction(value))
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value) and value not in KEYWORDS:
            name = self.take()[0]
            if self.peek("("):
                self.take(); args = []
                if not self.peek(")"):
                    args.append(self.expression())
                    while self.peek(","):
                        self.take(","); args.append(self.expression())
                self.take(")")
                return ("call", name, args)
            return ("var", name)
        raise ParseError(line)


class RuntimeFailure(Exception):
    def __init__(self, kind):
        self.kind = kind


class InstructionFailure(Exception):
    def __init__(self, kind, line):
        self.kind, self.line = kind, line


def _format(value):
    value = Fraction(value)
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


class Interpreter:
    def __init__(self):
        self.variables = {}
        self.functions = {}
        self.depth = 0

    def eval(self, node, local=None):
        kind = node[0]
        if kind == "number": return node[1]
        if kind == "var":
            name = node[1]
            if local is not None and name in local: return local[name]
            if name not in self.variables: raise RuntimeFailure("NameError")
            return self.variables[name]
        if kind == "if": return self.eval(node[2] if self.eval(node[1], local) != 0 else node[3], local)
        if kind == "or":
            left = self.eval(node[1], local)
            return Fraction(int(left != 0 or self.eval(node[2], local) != 0))
        if kind == "and":
            left = self.eval(node[1], local)
            return Fraction(int(left != 0 and self.eval(node[2], local) != 0))
        if kind == "not": return Fraction(int(self.eval(node[1], local) == 0))
        if kind == "neg": return -self.eval(node[1], local)
        if kind == "call":
            name, expressions = node[1], node[2]
            values = [self.eval(arg, local) for arg in expressions]
            if name in self.functions:
                params, body = self.functions[name]
                if len(params) != len(values): raise RuntimeFailure("TypeError")
                if self.depth >= 200: raise RuntimeFailure("RecursionError")
                self.depth += 1
                try: return self.eval(body, dict(zip(params, values)))
                finally: self.depth -= 1
            if name not in ("abs", "min", "max"): raise RuntimeFailure("NameError")
            if not values or (name == "abs" and len(values) != 1): raise RuntimeFailure("TypeError")
            return {"abs": lambda: abs(values[0]), "min": lambda: min(values), "max": lambda: max(values)}[name]()
        if kind in ("+", "-", "*", "/", "%", "^"):
            a = self.eval(node[1], local); b = self.eval(node[2], local)
            if kind == "+": return a + b
            if kind == "-": return a - b
            if kind == "*": return a * b
            if kind == "/":
                if b == 0: raise RuntimeFailure("ZeroDivisionError")
                return a / b
            if kind == "%":
                if a.denominator != 1 or b.denominator != 1: raise RuntimeFailure("TypeError")
                if b == 0: raise RuntimeFailure("ZeroDivisionError")
                return Fraction(a.numerator % b.numerator)
            if b.denominator != 1: raise RuntimeFailure("TypeError")
            exponent = b.numerator
            if abs(exponent) > 1000: raise RuntimeFailure("ValueError")
            if a == 0 and exponent < 0: raise RuntimeFailure("ZeroDivisionError")
            return a ** exponent
        if kind == "compare":
            op, a, b = node[1], self.eval(node[2], local), self.eval(node[3], local)
            return Fraction(int({"==": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]))
        raise RuntimeFailure("TypeError")

    def instruction(self, inst, output):
        kind, line = inst[0], inst[-1]
        try:
            if kind == "let": self.variables[inst[1]] = self.eval(inst[2])
            elif kind == "assign":
                if inst[1] not in self.variables: raise RuntimeFailure("NameError")
                self.variables[inst[1]] = self.eval(inst[2])
            elif kind == "print": output.append(_format(self.eval(inst[1])))
            elif kind == "expr": self.eval(inst[1])
            elif kind == "fn": self.functions[inst[1]] = (inst[2], inst[3])
        except RuntimeFailure as exc:
            raise InstructionFailure(exc.kind, line) from exc


def run(source: str) -> list[str]:
    try:
        instructions = Parser(source).program()
    except ParseError as exc:
        return [f"Error: SyntaxError (line {exc.line})"]
    except RecursionError:
        return [f"Error: SyntaxError (line {max(1, source.count(chr(10)) + 1)})"]
    interpreter = Interpreter()
    output = []
    for inst in instructions:
        try:
            interpreter.instruction(inst, output)
        except InstructionFailure as exc:
            output.append(f"Error: {exc.kind} (line {exc.line})")
            break
    return output


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 calc.py file.calc")
    with open(sys.argv[1], encoding="utf-8") as f:
        print(*run(f.read()), sep="\n")
