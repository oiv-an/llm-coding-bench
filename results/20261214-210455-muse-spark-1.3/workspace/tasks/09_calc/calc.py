"""Task 09: interpreter of a small expression language.

run(source) -> list[str]
"""

from fractions import Fraction
import sys


class CalcError(Exception):
    def __init__(self, kind, line):
        super().__init__(f"{kind} (line {line})")
        self.kind = kind
        self.line = line


# ---------- Tokenizer ----------

KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}

SYMBOLS_2 = {"==": "EQ", "!=": "NE", "<=": "LE", ">=": "GE"}
SYMBOLS_1 = {
    "+": "PLUS", "-": "MINUS", "*": "MUL", "/": "DIV", "%": "MOD",
    "^": "POW", "(": "LP", ")": "RP", ",": "COMMA", ";": "SEMI",
    "<": "LT", ">": "GT", "=": "ASSIGN",
}


class Token:
    __slots__ = ("kind", "value", "line")

    def __init__(self, kind, value, line):
        self.kind = kind
        self.value = value
        self.line = line

    def __repr__(self):
        return f"Token({self.kind},{self.value!r},L{self.line})"


def tokenize(source):
    toks = []
    i, n, line = 0, len(source), 1
    depth = 0
    while i < n:
        c = source[i]
        if c == "\n":
            if depth == 0:
                toks.append(Token("NL", "\n", line))
            line += 1
            i += 1
            continue
        if c in " \t\r":
            i += 1
            continue
        if c == "#":
            while i < n and source[i] != "\n":
                i += 1
            continue
        if c.isdigit():
            j = i
            while j < n and source[j].isdigit():
                j += 1
            if j < n and source[j] == "." and j + 1 < n and source[j + 1].isdigit():
                j += 1
                while j < n and source[j].isdigit():
                    j += 1
            toks.append(Token("NUM", Fraction(source[i:j]), line))
            i = j
            continue
        if c.isalpha() or c == "_":
            j = i
            while j < n and (source[j].isalnum() or source[j] == "_"):
                j += 1
            w = source[i:j]
            toks.append(Token(w.upper() if w in KEYWORDS else "IDENT", w, line))
            i = j
            continue
        two = source[i:i + 2]
        if two in SYMBOLS_2:
            toks.append(Token(SYMBOLS_2[two], two, line))
            i += 2
            continue
        if c == "(":
            depth += 1
            toks.append(Token("LP", "(", line))
            i += 1
            continue
        if c == ")":
            depth = max(0, depth - 1)
            toks.append(Token("RP", ")", line))
            i += 1
            continue
        if c in SYMBOLS_1:
            toks.append(Token(SYMBOLS_1[c], c, line))
            i += 1
            continue
        raise CalcError("SyntaxError", line)
    toks.append(Token("EOF", None, line))
    return toks


# ---------- Parser ----------

class Parser:
    def __init__(self, toks):
        self.toks = toks
        self.pos = 0

    def peek(self, k=0):
        return self.toks[min(self.pos + k, len(self.toks) - 1)]

    def advance(self):
        t = self.toks[self.pos]
        self.pos += 1
        return t

    def expect(self, kind):
        t = self.peek()
        if t.kind != kind:
            raise CalcError("SyntaxError", t.line)
        return self.advance()

    def skip_seps(self):
        while self.peek().kind in ("NL", "SEMI"):
            self.advance()

    def parse_program(self):
        stmts = []
        self.skip_seps()
        while self.peek().kind != "EOF":
            stmts.append(self.parse_stmt())
            if self.peek().kind in ("NL", "SEMI"):
                self.skip_seps()
            elif self.peek().kind != "EOF":
                raise CalcError("SyntaxError", self.peek().line)
        return stmts

    def parse_stmt(self):
        t = self.peek()
        if t.kind == "LET":
            self.advance()
            name = self.expect("IDENT").value
            self.expect("ASSIGN")
            e = self.parse_expr()
            return ("let", name, e, t.line)
        if t.kind == "FN":
            self.advance()
            name = self.expect("IDENT").value
            self.expect("LP")
            params = []
            if self.peek().kind != "RP":
                params.append(self.expect("IDENT").value)
                while self.peek().kind == "COMMA":
                    self.advance()
                    params.append(self.expect("IDENT").value)
            self.expect("RP")
            if len(set(params)) != len(params):
                raise CalcError("SyntaxError", t.line)
            self.expect("ASSIGN")
            body = self.parse_expr()
            return ("fn", name, params, body, t.line)
        if t.kind == "PRINT":
            self.advance()
            e = self.parse_expr()
            return ("print", e, t.line)
        if t.kind == "IDENT" and self.peek(1).kind == "ASSIGN":
            name = self.advance().value
            self.advance()
            e = self.parse_expr()
            return ("assign", name, e, t.line)
        e = self.parse_expr()
        return ("expr", e, t.line)

    # full expression: if ... then ... else ... allowed here
    def parse_expr(self):
        if self.peek().kind == "IF":
            line = self.advance().line
            cond = self.parse_or()
            self.expect("THEN")
            a = self.parse_or()
            self.expect("ELSE")
            b = self.parse_expr()
            return ("if", cond, a, b, line)
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.peek().kind == "OR":
            self.advance()
            right = self.parse_and()
            left = ("or", left, right)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.peek().kind == "AND":
            self.advance()
            right = self.parse_not()
            left = ("and", left, right)
        return left

    def parse_not(self):
        if self.peek().kind == "NOT":
            self.advance()
            return ("not", self.parse_not())
        return self.parse_cmp()

    def parse_cmp(self):
        left = self.parse_add()
        if self.peek().kind in ("EQ", "NE", "LT", "GT", "LE", "GE"):
            op = self.advance()
            if self.peek().kind in ("EQ", "NE", "LT", "GT", "LE", "GE"):
                raise CalcError("SyntaxError", self.peek().line)
            right = self.parse_add()
            return ("cmp", op.kind, left, right)
        return left

    def parse_add(self):
        left = self.parse_mul()
        while self.peek().kind in ("PLUS", "MINUS"):
            op = self.advance()
            right = self.parse_mul()
            left = ("bin", op.kind, left, right)
        return left

    def parse_mul(self):
        left = self.parse_unary()
        while self.peek().kind in ("MUL", "DIV", "MOD"):
            op = self.advance()
            right = self.parse_unary()
            left = ("bin", op.kind, left, right)
        return left

    def parse_unary(self):
        if self.peek().kind == "MINUS":
            self.advance()
            return ("neg", self.parse_unary())
        return self.parse_pow()

    def parse_pow(self):
        base = self.parse_primary()
        if self.peek().kind == "POW":
            self.advance()
            exp = self.parse_unary()
            return ("bin", "POW", base, exp)
        return base

    def parse_primary(self):
        t = self.peek()
        if t.kind == "NUM":
            self.advance()
            return ("num", t.value)
        if t.kind == "IDENT":
            self.advance()
            if self.peek().kind == "LP":
                self.advance()
                args = []
                if self.peek().kind != "RP":
                    args.append(self.parse_expr())
                    while self.peek().kind == "COMMA":
                        self.advance()
                        args.append(self.parse_expr())
                self.expect("RP")
                return ("call", t.value, args, t.line)
            return ("var", t.value, t.line)
        if t.kind == "LP":
            self.advance()
            e = self.parse_expr()
            self.expect("RP")
            return e
        raise CalcError("SyntaxError", t.line)


# ---------- Evaluation ----------

class RecursionLimit(Exception):
    pass


def fmt(v):
    if isinstance(v, Fraction):
        if v.denominator == 1:
            return str(v.numerator)
        return f"{v.numerator}/{v.denominator}"
    return str(v)


def run(source):
    try:
        toks = tokenize(source)
        stmts = Parser(toks).parse_program()
    except CalcError as e:
        return [f"Error: {e.kind} (line {e.line})"]

    variables = {}
    functions = {}
    output = []

    def truthy(v):
        return v != 0

    def ev(node, env, depth):
        if depth > 200:
            raise RecursionLimit()
        t = node[0]
        if t == "num":
            return node[1]
        if t == "var":
            name = node[1]
            if name in env:
                return env[name]
            raise CalcError("NameError", node[2])
        if t == "bin":
            op = node[1]
            a = ev(node[2], env, depth)
            b = ev(node[3], env, depth)
            if op == "PLUS":
                return a + b
            if op == "MINUS":
                return a - b
            if op == "MUL":
                return a * b
            if op == "DIV":
                if b == 0:
                    raise CalcError("ZeroDivisionError", 0)
                return a / b
            if op == "MOD":
                if a.denominator != 1 or b.denominator != 1:
                    raise CalcError("TypeError", 0)
                if b == 0:
                    raise CalcError("ZeroDivisionError", 0)
                return Fraction(a.numerator % b.numerator) if b.numerator >= 0 else Fraction(a.numerator % b.numerator)
            if op == "POW":
                if b.denominator != 1:
                    raise CalcError("TypeError", 0)
                e = b.numerator
                if abs(e) > 1000:
                    raise CalcError("ValueError", 0)
                if e < 0 and a == 0:
                    raise CalcError("ZeroDivisionError", 0)
                return a ** e
        if t == "neg":
            return -ev(node[1], env, depth)
        if t == "not":
            return Fraction(0) if truthy(ev(node[1], env, depth)) else Fraction(1)
        if t == "and":
            a = ev(node[1], env, depth)
            if not truthy(a):
                return Fraction(0)
            return Fraction(1) if truthy(ev(node[2], env, depth)) else Fraction(0)
        if t == "or":
            a = ev(node[1], env, depth)
            if truthy(a):
                return Fraction(1)
            return Fraction(1) if truthy(ev(node[2], env, depth)) else Fraction(0)
        if t == "cmp":
            op = node[1]
            a = ev(node[2], env, depth)
            b = ev(node[3], env, depth)
            r = {
                "EQ": a == b, "NE": a != b,
                "LT": a < b, "GT": a > b,
                "LE": a <= b, "GE": a >= b,
            }[op]
            return Fraction(1) if r else Fraction(0)
        if t == "if":
            c = ev(node[1], env, depth)
            return ev(node[2], env, depth) if truthy(c) else ev(node[3], env, depth)
        if t == "call":
            name = node[1]
            args = [ev(a, env, depth) for a in node[2]]
            if name in functions:
                params, body, _ln = functions[name]
                if len(args) != len(params):
                    raise CalcError("TypeError", node[3])
                call_env = dict(variables)
                call_env.update(zip(params, args))
                return ev(body, call_env, depth + 1)
            if name == "abs":
                if len(args) != 1:
                    raise CalcError("TypeError", node[3])
                v = args[0]
                return v if v >= 0 else -v
            if name == "min":
                if not args:
                    raise CalcError("TypeError", node[3])
                return min(args)
            if name == "max":
                if not args:
                    raise CalcError("TypeError", node[3])
                return max(args)
            raise CalcError("NameError", node[3])
        raise CalcError("SyntaxError", 0)

    def exec_stmt(stmt):
        t = stmt[0]
        line = stmt[-1]
        try:
            if t == "let":
                v = ev(stmt[2], variables, 0)
                variables[stmt[1]] = v
            elif t == "assign":
                if stmt[1] not in variables:
                    raise CalcError("NameError", line)
                v = ev(stmt[2], variables, 0)
                variables[stmt[1]] = v
            elif t == "fn":
                functions[stmt[1]] = (stmt[2], stmt[3], line)
            elif t == "print":
                v = ev(stmt[1], variables, 0)
                output.append(fmt(v))
            elif t == "expr":
                ev(stmt[1], variables, 0)
        except CalcError as e:
            if e.line == 0:
                raise CalcError(e.kind, line)
            raise

    for s in stmts:
        try:
            exec_stmt(s)
        except CalcError as e:
            output.append(f"Error: {e.kind} (line {e.line})")
            return output
        except RecursionLimit:
            output.append(f"Error: RecursionError (line {s[-1]})")
            return output
        except RecursionError:
            output.append(f"Error: RecursionError (line {s[-1]})")
            return output

    return output


if __name__ == "__main__":
    if len(sys.argv) > 1:
        with open(sys.argv[1], encoding="utf-8") as f:
            src = f.read()
    else:
        src = sys.stdin.read()
    for line in run(src):
        print(line)
