import sys
from fractions import Fraction

KEYWORDS = {
    "let": "LET",
    "print": "PRINT",
    "fn": "FN",
    "if": "IF",
    "then": "THEN",
    "else": "ELSE",
    "and": "AND",
    "or": "OR",
    "not": "NOT",
}

COMP_OPS = ("==", "!=", "<", "<=", ">", ">=")
TWO_CHAR_OPS = ("==", "!=", "<=", ">=")
ONE_CHAR_OPS = "=<>+-*/%^,;"
ZERO = Fraction(0)
ONE = Fraction(1)


class SyntaxErrorCalc(Exception):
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


def _is_ascii_digit(ch):
    return "0" <= ch <= "9"


def _is_ident_start(ch):
    return ("A" <= ch <= "Z") or ("a" <= ch <= "z") or ch == "_"


def _is_ident_char(ch):
    return _is_ident_start(ch) or _is_ascii_digit(ch)


def tokenize(source):
    tokens = []
    i = 0
    n = len(source)
    line = 1
    depth = 0
    while i < n:
        ch = source[i]
        if ch in " \t\r":
            i += 1
            continue
        if ch == "\n":
            if depth == 0:
                tokens.append(Token("NEWLINE", "\n", line))
            line += 1
            i += 1
            continue
        if ch == "#":
            while i < n and source[i] != "\n":
                i += 1
            continue
        if _is_ascii_digit(ch):
            start = i
            while i < n and _is_ascii_digit(source[i]):
                i += 1
            if i + 1 < n and source[i] == "." and _is_ascii_digit(source[i + 1]):
                i += 1
                while i < n and _is_ascii_digit(source[i]):
                    i += 1
            tokens.append(Token("NUMBER", source[start:i], line))
            continue
        if _is_ident_start(ch):
            start = i
            while i < n and _is_ident_char(source[i]):
                i += 1
            word = source[start:i]
            kind = KEYWORDS.get(word, "NAME")
            tokens.append(Token(kind, word, line))
            continue
        if ch == "(":
            depth += 1
            tokens.append(Token("(", "(", line))
            i += 1
            continue
        if ch == ")":
            if depth > 0:
                depth -= 1
            tokens.append(Token(")", ")", line))
            i += 1
            continue
        two = source[i:i + 2]
        if two in TWO_CHAR_OPS:
            tokens.append(Token(two, two, line))
            i += 2
            continue
        if ch in ONE_CHAR_OPS:
            tokens.append(Token(ch, ch, line))
            i += 1
            continue
        tokens.append(Token("INVALID", ch, line))
        i += 1
    tokens.append(Token("EOF", "", line))
    return tokens


def last_source_line(source):
    if not source:
        return 1
    lines = source.splitlines()
    return len(lines) if lines else 1


class Parser:
    def __init__(self, tokens, last_line):
        self.tokens = tokens
        self.pos = 0
        self.last_line = last_line

    @property
    def cur(self):
        return self.tokens[self.pos]

    def peek(self):
        if self.pos + 1 < len(self.tokens):
            return self.tokens[self.pos + 1]
        return self.tokens[-1]

    def advance(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def syntax_error(self, tok=None):
        tok = tok or self.cur
        if tok.kind == "EOF":
            raise SyntaxErrorCalc(self.last_line)
        raise SyntaxErrorCalc(tok.line)

    def expect(self, kind):
        if self.cur.kind != kind:
            self.syntax_error()
        return self.advance()

    def parse_name_token(self):
        tok = self.cur
        if tok.kind != "NAME":
            self.syntax_error(tok)
        self.advance()
        return tok

    def parse_program(self):
        stmts = []
        while True:
            while self.cur.kind in ("NEWLINE", ";"):
                self.advance()
            if self.cur.kind == "EOF":
                break
            stmts.append(self.parse_statement())
            if self.cur.kind not in ("NEWLINE", ";", "EOF"):
                self.syntax_error()
        return stmts

    def parse_statement(self):
        start_line = self.cur.line
        kind = self.cur.kind
        if kind == "LET":
            self.advance()
            name = self.parse_name_token().value
            self.expect("=")
            expr = self.parse_full_expr()
            return ("let", name, expr, start_line)
        if kind == "FN":
            self.advance()
            name = self.parse_name_token().value
            self.expect("(")
            params = []
            seen = set()
            if self.cur.kind != ")":
                tok = self.parse_name_token()
                if tok.value in seen:
                    raise SyntaxErrorCalc(tok.line)
                seen.add(tok.value)
                params.append(tok.value)
                while self.cur.kind == ",":
                    self.advance()
                    tok = self.parse_name_token()
                    if tok.value in seen:
                        raise SyntaxErrorCalc(tok.line)
                    seen.add(tok.value)
                    params.append(tok.value)
            self.expect(")")
            self.expect("=")
            body = self.parse_full_expr()
            return ("fn", name, params, body, start_line)
        if kind == "PRINT":
            self.advance()
            expr = self.parse_full_expr()
            return ("print", expr, start_line)
        if kind == "NAME" and self.peek().kind == "=":
            tok = self.advance()
            self.advance()
            expr = self.parse_full_expr()
            return ("assign", tok.value, expr, start_line)
        expr = self.parse_full_expr()
        return ("expr", expr, start_line)

    def parse_full_expr(self):
        if self.cur.kind == "IF":
            self.advance()
            cond = self.parse_full_expr()
            self.expect("THEN")
            then_expr = self.parse_full_expr()
            self.expect("ELSE")
            else_expr = self.parse_full_expr()
            return ("if", cond, then_expr, else_expr)
        return self.parse_or()

    def parse_or(self):
        node = self.parse_and()
        while self.cur.kind == "OR":
            self.advance()
            right = self.parse_and()
            node = ("or", node, right)
        return node

    def parse_and(self):
        node = self.parse_not()
        while self.cur.kind == "AND":
            self.advance()
            right = self.parse_not()
            node = ("and", node, right)
        return node

    def parse_not(self):
        if self.cur.kind == "NOT":
            self.advance()
            return ("not", self.parse_not())
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_add()
        if self.cur.kind in COMP_OPS:
            op = self.advance().kind
            right = self.parse_add()
            if self.cur.kind in COMP_OPS:
                self.syntax_error()
            return ("cmp", op, left, right)
        return left

    def parse_add(self):
        node = self.parse_mul()
        while self.cur.kind in ("+", "-"):
            op = self.advance().kind
            right = self.parse_mul()
            node = ("bin", op, node, right)
        return node

    def parse_mul(self):
        node = self.parse_unary()
        while self.cur.kind in ("*", "/", "%"):
            op = self.advance().kind
            right = self.parse_unary()
            node = ("bin", op, node, right)
        return node

    def parse_unary(self):
        if self.cur.kind == "-":
            self.advance()
            return ("neg", self.parse_unary())
        return self.parse_power()

    def parse_power(self):
        base = self.parse_atom()
        if self.cur.kind == "^":
            self.advance()
            exponent = self.parse_unary()
            return ("pow", base, exponent)
        return base

    def parse_atom(self):
        tok = self.cur
        if tok.kind == "NUMBER":
            self.advance()
            return ("num", Fraction(tok.value))
        if tok.kind == "NAME":
            self.advance()
            if self.cur.kind == "(":
                self.advance()
                args = []
                if self.cur.kind != ")":
                    args.append(self.parse_full_expr())
                    while self.cur.kind == ",":
                        self.advance()
                        args.append(self.parse_full_expr())
                self.expect(")")
                return ("call", tok.value, args)
            return ("var", tok.value)
        if tok.kind == "(":
            self.advance()
            node = self.parse_full_expr()
            self.expect(")")
            return node
        self.syntax_error(tok)


class Evaluator:
    def __init__(self):
        self.variables = {}
        self.functions = {}
        self.output = []
        self.depth = 0

    def eval(self, node, locals_env):
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "var":
            name = node[1]
            if name in locals_env:
                return locals_env[name]
            if name in self.variables:
                return self.variables[name]
            raise CalcRuntimeError("NameError")
        if kind == "neg":
            return -self.eval(node[1], locals_env)
        if kind == "not":
            return ZERO if self.truthy(self.eval(node[1], locals_env)) else ONE
        if kind == "bin":
            op = node[1]
            left = self.eval(node[2], locals_env)
            right = self.eval(node[3], locals_env)
            return self.apply_bin(op, left, right)
        if kind == "cmp":
            op = node[1]
            left = self.eval(node[2], locals_env)
            right = self.eval(node[3], locals_env)
            if op == "==":
                res = left == right
            elif op == "!=":
                res = left != right
            elif op == "<":
                res = left < right
            elif op == "<=":
                res = left <= right
            elif op == ">":
                res = left > right
            else:
                res = left >= right
            return ONE if res else ZERO
        if kind == "and":
            if not self.truthy(self.eval(node[1], locals_env)):
                return ZERO
            return ONE if self.truthy(self.eval(node[2], locals_env)) else ZERO
        if kind == "or":
            if self.truthy(self.eval(node[1], locals_env)):
                return ONE
            return ONE if self.truthy(self.eval(node[2], locals_env)) else ZERO
        if kind == "if":
            cond = self.eval(node[1], locals_env)
            if self.truthy(cond):
                return self.eval(node[2], locals_env)
            return self.eval(node[3], locals_env)
        if kind == "pow":
            base = self.eval(node[1], locals_env)
            exp = self.eval(node[2], locals_env)
            return self.apply_pow(base, exp)
        if kind == "call":
            name = node[1]
            args = [self.eval(arg, locals_env) for arg in node[2]]
            return self.call(name, args)
        raise CalcRuntimeError("TypeError")

    def truthy(self, value):
        return value != 0

    def apply_bin(self, op, left, right):
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op == "/":
            if right == 0:
                raise CalcRuntimeError("ZeroDivisionError")
            return left / right
        if op == "%":
            if left.denominator != 1 or right.denominator != 1:
                raise CalcRuntimeError("TypeError")
            b = right.numerator
            if b == 0:
                raise CalcRuntimeError("ZeroDivisionError")
            return Fraction(left.numerator % b)
        raise CalcRuntimeError("TypeError")

    def apply_pow(self, base, exp):
        if exp.denominator != 1:
            raise CalcRuntimeError("TypeError")
        power = exp.numerator
        if abs(power) > 1000:
            raise CalcRuntimeError("ValueError")
        if base == 0 and power < 0:
            raise CalcRuntimeError("ZeroDivisionError")
        return base ** power

    def call(self, name, args):
        if name in self.functions:
            params, body = self.functions[name]
            if len(args) != len(params):
                raise CalcRuntimeError("TypeError")
            self.depth += 1
            if self.depth > 200:
                self.depth -= 1
                raise CalcRuntimeError("RecursionError")
            try:
                local_env = dict(zip(params, args))
                return self.eval(body, local_env)
            finally:
                self.depth -= 1
        if name == "abs":
            if len(args) != 1:
                raise CalcRuntimeError("TypeError")
            return abs(args[0])
        if name == "min":
            if len(args) < 1:
                raise CalcRuntimeError("TypeError")
            return min(args)
        if name == "max":
            if len(args) < 1:
                raise CalcRuntimeError("TypeError")
            return max(args)
        raise CalcRuntimeError("NameError")

    def execute(self, stmts):
        for stmt in stmts:
            kind = stmt[0]
            line = stmt[-1]
            try:
                if kind == "let":
                    self.variables[stmt[1]] = self.eval(stmt[2], {})
                elif kind == "assign":
                    if stmt[1] not in self.variables:
                        raise CalcRuntimeError("NameError")
                    self.variables[stmt[1]] = self.eval(stmt[2], {})
                elif kind == "print":
                    value = self.eval(stmt[1], {})
                    self.output.append(format_number(value))
                elif kind == "fn":
                    self.functions[stmt[1]] = (stmt[2], stmt[3])
                elif kind == "expr":
                    self.eval(stmt[1], {})
            except CalcRuntimeError as exc:
                self.output.append(f"Error: {exc.kind} (line {line})")
                return False
            except RecursionError:
                self.output.append(f"Error: RecursionError (line {line})")
                return False
            except ZeroDivisionError:
                self.output.append(f"Error: ZeroDivisionError (line {line})")
                return False
        return True


def format_number(value):
    if value.denominator == 1:
        return str(value.numerator)
    return f"{value.numerator}/{value.denominator}"


def run(source: str) -> list:
    old_limit = sys.getrecursionlimit()
    if old_limit < 20000:
        sys.setrecursionlimit(20000)
    try:
        try:
            tokens = tokenize(source)
            parser = Parser(tokens, last_source_line(source))
            stmts = parser.parse_program()
        except SyntaxErrorCalc as exc:
            return [f"Error: SyntaxError (line {exc.line})"]
        evaluator = Evaluator()
        evaluator.execute(stmts)
        return evaluator.output
    finally:
        sys.setrecursionlimit(old_limit)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 calc.py file.calc", file=sys.stderr)
        sys.exit(1)
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        program = f.read()
    for line in run(program):
        print(line)
