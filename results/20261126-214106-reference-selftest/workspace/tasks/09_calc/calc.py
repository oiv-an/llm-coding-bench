import sys
from fractions import Fraction

KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}
TWO = {"==", "!=", "<=", ">="}
ONE = set("+-*/%^()<>=,;")
MAX_DEPTH = 200


class CalcError(Exception):
    def __init__(self, kind, line=None):
        super().__init__(kind)
        self.kind = kind
        self.line = line


def lex(src):
    toks = []
    i, line, depth, n = 0, 1, 0, len(src)
    while i < n:
        c = src[i]
        if c == "\n":
            if depth == 0:
                toks.append(("NL", "\n", line))
            line += 1
            i += 1
        elif c in " \t\r":
            i += 1
        elif c == "#":
            while i < n and src[i] != "\n":
                i += 1
        elif c.isascii() and c.isdigit():
            j = i
            while j < n and src[j].isascii() and src[j].isdigit():
                j += 1
            if j + 1 < n and src[j] == "." and src[j + 1].isascii() and src[j + 1].isdigit():
                j += 1
                while j < n and src[j].isascii() and src[j].isdigit():
                    j += 1
            toks.append(("NUM", Fraction(src[i:j]), line))
            i = j
        elif c.isascii() and (c.isalpha() or c == "_"):
            j = i
            while j < n and src[j].isascii() and (src[j].isalnum() or src[j] == "_"):
                j += 1
            w = src[i:j]
            toks.append(("KW" if w in KEYWORDS else "NAME", w, line))
            i = j
        elif src[i:i + 2] in TWO:
            toks.append(("OP", src[i:i + 2], line))
            i += 2
        elif c in ONE:
            if c == "(":
                depth += 1
            elif c == ")":
                depth = max(0, depth - 1)
            toks.append(("OP", c, line))
            i += 1
        else:
            toks.append(("ERR", c, line))
            i += 1
    last = src.count("\n") + 1 if not src.endswith("\n") else max(1, src.count("\n"))
    toks.append(("EOF", None, last))
    return toks


class Parser:
    def __init__(self, toks):
        self.t = toks
        self.p = 0

    def peek(self, k=0):
        return self.t[min(self.p + k, len(self.t) - 1)]

    def is_(self, typ, val=None, k=0):
        tk = self.peek(k)
        return tk[0] == typ and (val is None or tk[1] == val)

    def fail(self):
        raise CalcError("SyntaxError", self.peek()[2])

    def take(self, typ, val=None):
        if not self.is_(typ, val):
            self.fail()
        tk = self.peek()
        self.p += 1
        return tk

    def program(self):
        stmts = []
        while True:
            while self.is_("NL") or self.is_("OP", ";"):
                self.p += 1
            if self.is_("EOF"):
                return stmts
            stmts.append(self.statement())
            if not (self.is_("NL") or self.is_("OP", ";") or self.is_("EOF")):
                self.fail()

    def statement(self):
        line = self.peek()[2]
        if self.is_("KW", "let"):
            self.p += 1
            name = self.take("NAME")[1]
            self.take("OP", "=")
            return ("let", line, name, self.expr())
        if self.is_("KW", "print"):
            self.p += 1
            return ("print", line, self.expr())
        if self.is_("KW", "fn"):
            self.p += 1
            name = self.take("NAME")[1]
            self.take("OP", "(")
            params = []
            if not self.is_("OP", ")"):
                while True:
                    tk = self.take("NAME")
                    if tk[1] in params:
                        raise CalcError("SyntaxError", tk[2])
                    params.append(tk[1])
                    if self.is_("OP", ","):
                        self.p += 1
                        continue
                    break
            self.take("OP", ")")
            self.take("OP", "=")
            return ("fn", line, name, params, self.expr())
        if self.is_("NAME") and self.is_("OP", "=", 1):
            name = self.take("NAME")[1]
            self.p += 1
            return ("set", line, name, self.expr())
        return ("expr", line, self.expr())

    def expr(self):
        if self.is_("KW", "if"):
            self.p += 1
            c = self.expr()
            self.take("KW", "then")
            a = self.expr()
            self.take("KW", "else")
            b = self.expr()
            return ("if", c, a, b)
        return self.or_()

    def or_(self):
        left = self.and_()
        while self.is_("KW", "or"):
            self.p += 1
            left = ("or", left, self.and_())
        return left

    def and_(self):
        left = self.not_()
        while self.is_("KW", "and"):
            self.p += 1
            left = ("and", left, self.not_())
        return left

    def not_(self):
        if self.is_("KW", "not"):
            self.p += 1
            return ("not", self.not_())
        return self.cmp()

    def cmp(self):
        left = self.add()
        tk = self.peek()
        if tk[0] == "OP" and tk[1] in ("==", "!=", "<", "<=", ">", ">="):
            self.p += 1
            right = self.add()
            nt = self.peek()
            if nt[0] == "OP" and nt[1] in ("==", "!=", "<", "<=", ">", ">="):
                self.fail()
            return ("cmp", tk[1], left, right)
        return left

    def add(self):
        left = self.mul()
        while self.is_("OP", "+") or self.is_("OP", "-"):
            op = self.take("OP")[1]
            left = ("bin", op, left, self.mul())
        return left

    def mul(self):
        left = self.unary()
        while self.is_("OP", "*") or self.is_("OP", "/") or self.is_("OP", "%"):
            op = self.take("OP")[1]
            left = ("bin", op, left, self.unary())
        return left

    def unary(self):
        if self.is_("OP", "-"):
            self.p += 1
            return ("neg", self.unary())
        return self.power()

    def power(self):
        base = self.primary()
        if self.is_("OP", "^"):
            self.p += 1
            return ("bin", "^", base, self.unary())
        return base

    def primary(self):
        tk = self.peek()
        if tk[0] == "NUM":
            self.p += 1
            return ("num", tk[1])
        if tk[0] == "NAME":
            self.p += 1
            if self.is_("OP", "("):
                self.p += 1
                args = []
                if not self.is_("OP", ")"):
                    while True:
                        args.append(self.expr())
                        if self.is_("OP", ","):
                            self.p += 1
                            continue
                        break
                self.take("OP", ")")
                return ("call", tk[1], args)
            return ("var", tk[1])
        if self.is_("OP", "("):
            self.p += 1
            e = self.expr()
            self.take("OP", ")")
            return e
        self.fail()


def is_int(x):
    return x.denominator == 1


class Interp:
    def __init__(self):
        self.vars = {}
        self.funcs = {}
        self.depth = 0

    def ev(self, node, env):
        k = node[0]
        if k == "num":
            return node[1]
        if k == "var":
            name = node[1]
            if env is not None and name in env:
                return env[name]
            if name in self.vars:
                return self.vars[name]
            raise CalcError("NameError")
        if k == "neg":
            return -self.ev(node[1], env)
        if k == "not":
            return Fraction(0 if self.ev(node[1], env) != 0 else 1)
        if k == "and":
            if self.ev(node[1], env) == 0:
                return Fraction(0)
            return Fraction(1 if self.ev(node[2], env) != 0 else 0)
        if k == "or":
            if self.ev(node[1], env) != 0:
                return Fraction(1)
            return Fraction(1 if self.ev(node[2], env) != 0 else 0)
        if k == "if":
            return self.ev(node[2] if self.ev(node[1], env) != 0 else node[3], env)
        if k == "cmp":
            a, b = self.ev(node[2], env), self.ev(node[3], env)
            op = node[1]
            r = {"==": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]
            return Fraction(1 if r else 0)
        if k == "bin":
            op = node[1]
            a = self.ev(node[2], env)
            b = self.ev(node[3], env)
            if op == "+":
                return a + b
            if op == "-":
                return a - b
            if op == "*":
                return a * b
            if op == "/":
                if b == 0:
                    raise CalcError("ZeroDivisionError")
                return a / b
            if op == "%":
                if not (is_int(a) and is_int(b)):
                    raise CalcError("TypeError")
                if b == 0:
                    raise CalcError("ZeroDivisionError")
                return Fraction(int(a) % int(b))
            if op == "^":
                if not is_int(b):
                    raise CalcError("TypeError")
                e = int(b)
                if abs(e) > 1000:
                    raise CalcError("ValueError")
                if a == 0 and e < 0:
                    raise CalcError("ZeroDivisionError")
                return a ** e
        if k == "call":
            name = node[1]
            args = [self.ev(a, env) for a in node[2]]
            if name in self.funcs:
                params, body = self.funcs[name]
                if len(args) != len(params):
                    raise CalcError("TypeError")
                if self.depth >= MAX_DEPTH:
                    raise CalcError("RecursionError")
                self.depth += 1
                try:
                    return self.ev(body, dict(zip(params, args)))
                finally:
                    self.depth -= 1
            if name == "abs":
                if len(args) != 1:
                    raise CalcError("TypeError")
                return abs(args[0])
            if name in ("min", "max"):
                if not args:
                    raise CalcError("TypeError")
                return (min if name == "min" else max)(args)
            raise CalcError("NameError")
        raise AssertionError(node)

    def exec(self, st, out):
        k = st[0]
        if k == "let":
            self.vars[st[2]] = self.ev(st[3], None)
        elif k == "set":
            if st[2] not in self.vars:
                raise CalcError("NameError")
            self.vars[st[2]] = self.ev(st[3], None)
        elif k == "print":
            out.append(fmt(self.ev(st[2], None)))
        elif k == "fn":
            self.funcs[st[2]] = (st[3], st[4])
        else:
            self.ev(st[2], None)


def fmt(x):
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


def run(source):
    old = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old, 50000))
    try:
        try:
            prog = Parser(lex(source)).program()
        except CalcError as e:
            return [f"Error: {e.kind} (line {e.line})"]
        out = []
        it = Interp()
        for st in prog:
            try:
                it.exec(st, out)
            except CalcError as e:
                out.append(f"Error: {e.kind} (line {st[1]})")
                break
        return out
    finally:
        sys.setrecursionlimit(old)


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        for line in run(f.read()):
            print(line)
