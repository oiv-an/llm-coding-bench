import sys
from fractions import Fraction

KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}


class SyntaxErr(Exception):
    def __init__(self, line):
        self.line = line


class RuntimeErr(Exception):
    def __init__(self, kind):
        self.kind = kind


class Token:
    __slots__ = ("kind", "value", "line")

    def __init__(self, kind, value, line):
        self.kind = kind
        self.value = value
        self.line = line


def tokenize(source):
    tokens = []
    i = 0
    line = 1
    n = len(source)
    paren_depth = 0
    while i < n:
        ch = source[i]
        if ch in " \t\r":
            i += 1
            continue
        if ch == "\n":
            line += 1
            i += 1
            if paren_depth == 0:
                tokens.append(Token("NEWLINE", "\n", line - 1))
            continue
        if ch == "#":
            while i < n and source[i] != "\n":
                i += 1
            continue
        if "0" <= ch <= "9":
            start = i
            while i < n and "0" <= source[i] <= "9":
                i += 1
            if i < n and source[i] == ".":
                if i + 1 < n and "0" <= source[i + 1] <= "9":
                    i += 1
                    while i < n and "0" <= source[i] <= "9":
                        i += 1
                else:
                    raise SyntaxErr(line)
            tokens.append(Token("NUM", source[start:i], line))
            continue
        if ch == "_" or ("a" <= ch <= "z") or ("A" <= ch <= "Z"):
            start = i
            while i < n and (source[i] == "_" or ("a" <= source[i] <= "z")
                             or ("A" <= source[i] <= "Z") or ("0" <= source[i] <= "9")):
                i += 1
            word = source[start:i]
            if word in KEYWORDS:
                tokens.append(Token(word.upper(), word, line))
            else:
                tokens.append(Token("NAME", word, line))
            continue
        two = source[i:i + 2]
        if two in ("==", "!=", "<=", ">="):
            tokens.append(Token("OP", two, line))
            i += 2
            continue
        if ch in "+-*/%<>^()":
            tokens.append(Token("OP", ch, line))
            if ch == "(":
                paren_depth += 1
            elif ch == ")":
                paren_depth -= 1
                if paren_depth < 0:
                    raise SyntaxErr(line)
            i += 1
            continue
        if ch == "=":
            tokens.append(Token("OP", "=", line))
            i += 1
            continue
        if ch == ";":
            tokens.append(Token("SEMI", ";", line))
            i += 1
            continue
        if ch == ",":
            tokens.append(Token("COMMA", ",", line))
            i += 1
            continue
        raise SyntaxErr(line)
    if paren_depth != 0:
        raise SyntaxErr(line)
    tokens.append(Token("EOF", "", line))
    return tokens


def _last_line(source):
    if not source:
        return 1
    return source.count("\n") + (0 if source.endswith("\n") else 1)


class Parser:
    def __init__(self, tokens, last_line):
        self.tokens = tokens
        self.pos = 0
        self.last_line = last_line

    def peek(self):
        return self.tokens[self.pos]

    def advance(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def error(self, tok=None):
        tok = tok or self.peek()
        raise SyntaxErr(self.last_line if tok.kind == "EOF" else tok.line)

    def expect_op(self, value):
        tok = self.peek()
        if tok.kind == "OP" and tok.value == value:
            return self.advance()
        self.error(tok)

    def expect_kind(self, kind):
        tok = self.peek()
        if tok.kind == kind:
            return self.advance()
        self.error(tok)

    def skip_seps(self):
        while self.peek().kind in ("NEWLINE", "SEMI"):
            self.advance()

    def parse_program_tracked(self):
        tracked = []
        self.skip_seps()
        while self.peek().kind != "EOF":
            start_line = self.peek().line
            tracked.append((start_line, self.parse_stmt()))
            if self.peek().kind not in ("NEWLINE", "SEMI", "EOF"):
                self.error()
            self.skip_seps()
        return tracked

    def parse_stmt(self):
        tok = self.peek()
        if tok.kind == "LET":
            self.advance()
            name = self.expect_kind("NAME")
            self.expect_op("=")
            return ("let", name.value, self.parse_full())
        if tok.kind == "FN":
            self.advance()
            name = self.expect_kind("NAME")
            self.expect_op("(")
            params = []
            if not (self.peek().kind == "OP" and self.peek().value == ")"):
                while True:
                    p = self.expect_kind("NAME")
                    if p.value in params:
                        self.error(p)
                    params.append(p.value)
                    if self.peek().kind == "COMMA":
                        self.advance()
                        continue
                    break
            self.expect_op(")")
            self.expect_op("=")
            return ("fn", name.value, params, self.parse_full())
        if tok.kind == "PRINT":
            self.advance()
            return ("print", self.parse_full())
        if tok.kind == "NAME" and self.pos + 1 < len(self.tokens):
            nxt = self.tokens[self.pos + 1]
            if nxt.kind == "OP" and nxt.value == "=":
                name = self.advance()
                self.advance()
                return ("assign", name.value, self.parse_full())
        return ("expr", self.parse_full())

    def parse_full(self):
        if self.peek().kind == "IF":
            return self.parse_if()
        return self.parse_or()

    def parse_if(self):
        self.expect_kind("IF")
        cond = self.parse_full()
        self.expect_kind("THEN")
        then_e = self.parse_full()
        self.expect_kind("ELSE")
        else_e = self.parse_full()
        return ("if", cond, then_e, else_e)

    def parse_or(self):
        node = self.parse_and()
        while self.peek().kind == "OR":
            self.advance()
            node = ("or", node, self.parse_and())
        return node

    def parse_and(self):
        node = self.parse_not()
        while self.peek().kind == "AND":
            self.advance()
            node = ("and", node, self.parse_not())
        return node

    def parse_not(self):
        if self.peek().kind == "NOT":
            self.advance()
            return ("not", self.parse_not())
        return self.parse_comparison()

    def parse_comparison(self):
        node = self.parse_add()
        tok = self.peek()
        if tok.kind == "OP" and tok.value in ("==", "!=", "<", "<=", ">", ">="):
            op = self.advance().value
            rhs = self.parse_add()
            nxt = self.peek()
            if nxt.kind == "OP" and nxt.value in ("==", "!=", "<", "<=", ">", ">="):
                self.error(nxt)
            node = ("bin", op, node, rhs)
        return node

    def parse_add(self):
        node = self.parse_mul()
        while self.peek().kind == "OP" and self.peek().value in ("+", "-"):
            op = self.advance().value
            node = ("bin", op, node, self.parse_mul())
        return node

    def parse_mul(self):
        node = self.parse_unary()
        while self.peek().kind == "OP" and self.peek().value in ("*", "/", "%"):
            op = self.advance().value
            node = ("bin", op, node, self.parse_unary())
        return node

    def parse_unary(self):
        if self.peek().kind == "OP" and self.peek().value == "-":
            self.advance()
            return ("unary", "-", self.parse_unary())
        return self.parse_power()

    def parse_power(self):
        base = self.parse_atom()
        if self.peek().kind == "OP" and self.peek().value == "^":
            self.advance()
            return ("bin", "^", base, self.parse_unary())
        return base

    def parse_atom(self):
        tok = self.peek()
        if tok.kind == "NUM":
            self.advance()
            return ("num", Fraction(tok.value))
        if tok.kind == "NAME":
            self.advance()
            if self.peek().kind == "OP" and self.peek().value == "(":
                self.advance()
                args = []
                if not (self.peek().kind == "OP" and self.peek().value == ")"):
                    while True:
                        args.append(self.parse_full())
                        if self.peek().kind == "COMMA":
                            self.advance()
                            continue
                        break
                self.expect_op(")")
                return ("call", tok.value, args)
            return ("var", tok.value)
        if tok.kind == "OP" and tok.value == "(":
            self.advance()
            expr = self.parse_full()
            self.expect_op(")")
            return expr
        self.error(tok)


def format_number(v):
    if isinstance(v, Fraction):
        return str(v.numerator) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"
    return str(v)


class Interpreter:
    def __init__(self):
        self.globals = {}
        self.functions = {}
        self.depth = 0
        self.output = []

    def exec_stmt(self, stmt):
        kind = stmt[0]
        if kind == "let":
            self.globals[stmt[1]] = self.eval(stmt[2], {})
        elif kind == "assign":
            if stmt[1] not in self.globals:
                raise RuntimeErr("NameError")
            self.globals[stmt[1]] = self.eval(stmt[2], {})
        elif kind == "print":
            self.output.append(format_number(self.eval(stmt[1], {})))
        elif kind == "fn":
            self.functions[stmt[1]] = (stmt[2], stmt[3])
        elif kind == "expr":
            self.eval(stmt[1], {})

    def eval(self, node, locals_):
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "var":
            if node[1] in locals_:
                return locals_[node[1]]
            if node[1] in self.globals:
                return self.globals[node[1]]
            raise RuntimeErr("NameError")
        if kind == "if":
            return self.eval(node[2], locals_) if self.eval(node[1], locals_) != 0 else self.eval(node[3], locals_)
        if kind == "and":
            if self.eval(node[1], locals_) == 0:
                return Fraction(0)
            return Fraction(1) if self.eval(node[2], locals_) != 0 else Fraction(0)
        if kind == "or":
            if self.eval(node[1], locals_) != 0:
                return Fraction(1)
            return Fraction(1) if self.eval(node[2], locals_) != 0 else Fraction(0)
        if kind == "not":
            return Fraction(0) if self.eval(node[1], locals_) != 0 else Fraction(1)
        if kind == "unary":
            return -self.eval(node[2], locals_)
        if kind == "call":
            return self.call(node[1], node[2], locals_)
        if kind == "bin":
            return self.eval_bin(node, locals_)
        raise RuntimeErr("TypeError")

    def call(self, name, arg_nodes, locals_):
        args = [self.eval(a, locals_) for a in arg_nodes]
        if name in self.functions:
            params, body = self.functions[name]
            if len(args) != len(params):
                raise RuntimeErr("TypeError")
            self.depth += 1
            if self.depth > 200:
                self.depth -= 1
                raise RuntimeErr("RecursionError")
            try:
                return self.eval(body, dict(zip(params, args)))
            finally:
                self.depth -= 1
        if name == "abs":
            if len(args) != 1:
                raise RuntimeErr("TypeError")
            return abs(args[0])
        if name in ("min", "max"):
            if len(args) < 1:
                raise RuntimeErr("TypeError")
            return min(args) if name == "min" else max(args)
        raise RuntimeErr("NameError")

    def eval_bin(self, node, locals_):
        _, op, lnode, rnode = node
        if op == "^":
            base = self.eval(lnode, locals_)
            exp = self.eval(rnode, locals_)
            if exp.denominator != 1:
                raise RuntimeErr("TypeError")
            e = exp.numerator
            if abs(e) > 1000:
                raise RuntimeErr("ValueError")
            if base == 0 and e < 0:
                raise RuntimeErr("ZeroDivisionError")
            return base ** e
        left = self.eval(lnode, locals_)
        right = self.eval(rnode, locals_)
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op == "/":
            if right == 0:
                raise RuntimeErr("ZeroDivisionError")
            return left / right
        if op == "%":
            if left.denominator != 1 or right.denominator != 1:
                raise RuntimeErr("TypeError")
            if right.numerator == 0:
                raise RuntimeErr("ZeroDivisionError")
            return Fraction(left.numerator % right.numerator)
        if op == "==":
            return Fraction(1) if left == right else Fraction(0)
        if op == "!=":
            return Fraction(1) if left != right else Fraction(0)
        if op == "<":
            return Fraction(1) if left < right else Fraction(0)
        if op == "<=":
            return Fraction(1) if left <= right else Fraction(0)
        if op == ">":
            return Fraction(1) if left > right else Fraction(0)
        if op == ">=":
            return Fraction(1) if left >= right else Fraction(0)
        raise RuntimeErr("TypeError")


def run(source: str) -> list[str]:
    sys.setrecursionlimit(10000)
    try:
        tokens = tokenize(source)
        tracked = Parser(tokens, _last_line(source)).parse_program_tracked()
    except SyntaxErr as e:
        return [f"Error: SyntaxError (line {e.line})"]
    interp = Interpreter()
    for line, stmt in tracked:
        try:
            interp.exec_stmt(stmt)
        except RuntimeErr as e:
            interp.output.append(f"Error: {e.kind} (line {line})")
            break
    return interp.output


def main(argv):
    if len(argv) != 1:
        print("Usage: calc.py file.calc", file=sys.stderr)
        sys.exit(1)
    with open(argv[0], encoding="utf-8") as f:
        source = f.read()
    for line in run(source):
        print(line)


if __name__ == "__main__":
    main(sys.argv[1:])
