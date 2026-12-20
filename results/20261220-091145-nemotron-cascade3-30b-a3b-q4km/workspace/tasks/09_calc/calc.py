import sys
from fractions import Fraction

KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}
OPS = set("+-*/%^<>=!")
NUMERIC = set("0123456789")


class CError(Exception):
    def __init__(self, kind, line=None):
        self.kind = kind
        self.line = line


class ParseError(Exception):
    pass


class _Tok:
    __slots__ = ("kind", "val", "line")

    def __init__(self, kind, val, line):
        self.kind = kind
        self.val = val
        self.line = line


def tokenize(src):
    tokens = []
    i = 0
    n = len(src)
    line = 1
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
        if ch in "();,=":
            tokens.append(_Tok("sep", ch, line))
            i += 1
            continue
        if ch in OPS:
            tokens.append(_Tok("word", ch, line))
            i += 1
            continue
        if ch.isdigit() or (ch == "." and i + 1 < n and src[i + 1] in NUMERIC):
            j = i
            while j < n and src[j].isdigit():
                j += 1
            if j < n and src[j] == ".":
                j += 1
                while j < n and src[j].isdigit():
                    j += 1
            tokens.append(_Tok("num", Fraction(src[i:j]), line))
            i = j
            continue
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"):
                j += 1
            tokens.append(_Tok("word", src[i:j], line))
            i = j
            continue
        raise ParseError("SyntaxError", line)
    return tokens


class Parser:
    def __init__(self, tokens):
        self.toks = tokens
        self.pos = 0

    def peek(self, k=0):
        idx = self.pos + k
        return self.toks[idx] if idx < len(self.toks) else None

    def at_end(self):
        return self.pos >= len(self.toks)

    def advance(self):
        t = self.toks[self.pos]
        self.pos += 1
        return t

    def expect_sep(self, ch):
        t = self.peek()
        if t is None or t.kind != "sep" or t.val != ch:
            raise ParseError("SyntaxError", t.line if t else None)
        self.pos += 1
        return t

    def is_word(self, w):
        t = self.peek()
        return t is not None and t.kind == "word" and t.val == w

    def expect_word(self, w):
        if not self.is_word(w):
            t = self.peek()
            raise ParseError("SyntaxError", t.line if t else None)
        return self.advance().val

    def expect_ident(self):
        t = self.peek()
        if t is None or t.kind != "word" or t.val in KEYWORDS:
            raise ParseError("SyntaxError", t.line if t else None)
        return self.advance().val

    def parse_block(self):
        stmts = []
        cur = []
        depth = 0
        last_line = None
        while not self.at_end():
            t = self.peek()
            if t.kind == "sep" and t.val == "(":
                depth += 1
                last_line = None
            elif t.kind == "sep" and t.val == ")":
                depth -= 1
                last_line = None
            elif depth == 0 and t.kind == "sep" and t.val in ";,":
                self.pos += 1
                stmts.append(cur)
                cur = []
                last_line = None
                continue
            elif depth == 0 and last_line is not None and t.line > last_line:
                stmts.append(cur)
                cur = []
                last_line = None
            last_line = t.line if depth == 0 else None
            cur.append(self.advance())
            nxt = self.toks[self.pos] if self.pos < len(self.toks) else None
            if depth == 0 and last_line is not None and nxt is not None and nxt.line > last_line:
                stmts.append(cur)
                cur = []
                last_line = None
        if cur:
            stmts.append(cur)
        return stmts
        if cur:
            stmts.append(cur)
        return stmts

    def expr(self):
        node = self.parse_or()
        return node

    def parse_or(self):
        node = self.parse_and()
        while self.is_word("or"):
            self.advance()
            node = ("or", node, self.parse_and())
        return node

    def parse_and(self):
        node = self.parse_not()
        while self.is_word("and"):
            self.advance()
            node = ("and", node, self.parse_not())
        return node

    def parse_not(self):
        if self.is_word("not"):
            self.advance()
            return ("not", self.parse_not())
        return self.parse_cmp()

    def parse_cmp(self):
        left = self.parse_add()
        while self.peek() and self.peek().kind == "word" and self.peek().val in ("==", "!=", "<", "<=", ">", ">="):
            op = self.advance().val
            right = self.parse_add()
            left = ("cmp", op, left, right)
        return left

    def parse_add(self):
        node = self.parse_mul()
        while self.peek() and self.peek().kind == "word" and self.peek().val in ("+", "-"):
            op = self.advance().val
            node = ("add", op, node, self.parse_mul())
        return node

    def parse_mul(self):
        node = self.parse_unary()
        while self.peek() and self.peek().kind == "word" and self.peek().val in ("*", "/", "%"):
            op = self.advance().val
            node = ("mul", op, node, self.parse_unary())
        return node

    def parse_unary(self):
        if self.is_word("-"):
            self.advance()
            return ("neg", self.parse_unary())
        return self.parse_power()

    def parse_power(self):
        base = self.parse_primary()
        if self.is_word("^"):
            self.advance()
            return ("pow", base, self.parse_unary())
        return base

    def parse_primary(self):
        t = self.peek()
        if t is None:
            raise ParseError("SyntaxError")
        if t.kind == "num":
            self.advance()
            return ("num", t.val)
        if t.kind == "sep" and t.val == "(":
            self.advance()
            if self.peek() and self.peek().kind == "sep" and self.peek().val == ")":
                raise ParseError("SyntaxError")
            inner = self.parse_or()
            self.expect_sep(")")
            return inner
        if t.kind == "word" and t.val not in KEYWORDS:
            self.advance()
            if self.peek() and self.peek().kind == "sep" and self.peek().val == "(":
                return self.parse_call_from(t.val)
            return ("var", t.val)
        raise ParseError("SyntaxError")

    def parse_call_from(self, fname):
        p = self
        p.expect_sep("(")
        args = []
        if not (p.peek() and p.peek().kind == "sep" and p.peek().val == ")"):
            args.append(p.expr())
            while p.peek() and p.peek().kind == "sep" and p.peek().val == ",":
                p.advance()
                if p.peek() and p.peek().kind == "sep" and p.peek().val == ")":
                    break
                args.append(p.expr())
        p.expect_sep(")")
        return ("call", fname, args)

    def parse_call(self):
        self.advance()
        self.expect_sep("(")
        args = []
        if not (self.peek() and self.peek().kind == "sep" and self.peek().val == ")"):
            args.append(self.parse_or())
            while self.peek() and self.peek().kind == "sep" and self.peek().val == ",":
                self.advance()
                if self.peek() and self.peek().kind == "sep" and self.peek().val == ")":
                    break
                args.append(self.parse_or())
        self.expect_sep(")")
        return ("call", "f", args)


class Interp:
    def __init__(self):
        self.globals = {}
        self.funcs = {}
        self.cur_line = 1
        self.fn_depth = 0

    def run(self, src):
        tokens = tokenize(src)
        parser = Parser(tokens)
        stmts = parser.parse_block()
        out = []
        for stmt in stmts:
            if not stmt:
                continue
            self.cur_line = stmt[0].line
            try:
                self.exec_stmt(stmt, out)
            except CError as e:
                out.append("Error: %s (line %s)" % (e.kind, e.line))
                return out
            except ZeroDivisionError:
                out.append("Error: ZeroDivisionError (line %d)" % self.cur_line)
                return out
            except RecursionError:
                out.append("Error: RecursionError (line %d)" % self.cur_line)
                return out
        return out

    def exec_stmt(self, stmt, out):
        first = stmt[0]
        if first.kind == "word":
            w = first.val
            if w == "let":
                self.exec_let(stmt)
                return
            if w == "print":
                self.exec_print(stmt, out)
                return
            if w == "fn":
                self.exec_fn(stmt)
                return
            if w == "if":
                self.exec_if(stmt, out)
                return
            raise ParseError("SyntaxError", first.line)
        name_tok = first
        if len(stmt) >= 2 and stmt[1].kind == "sep" and stmt[1].val == "=":
            name = name_tok.val
            if name not in self.globals:
                raise CError("NameError", name_tok.line)
            self.globals[name] = self.eval(expr_of(stmt[2:]))
            return
        raise ParseError("SyntaxError", first.line)

    def expr_of(self, toks):
        parser = Parser(toks)
        parser.pos = 0
        return parser.expr()

    def exec_let(self, stmt):
        name_tok = stmt[1]
        name = self.expect_ident_from(name_tok)
        rest = stmt[2:]
        if rest and rest[0].kind == "sep" and rest[0].val == "=":
            rest = rest[1:]
        parser = Parser(rest)
        parser.pos = 0
        self.globals[name] = self.eval(parser.expr())

    def expect_ident_from(self, t):
        return t.val

    def exec_print(self, stmt, out):
        parser = Parser(stmt[1:])
        parser.pos = 0
        out.append(self.fmt(self.eval(parser.expr())))

    def exec_fn(self, stmt):
        name = stmt[1].val
        p = Parser(stmt)
        p.pos = 2
        params = []
        p.expect_sep("(")
        if not (p.peek() and p.peek().kind == "sep" and p.peek().val == ")"):
            params.append(self.expect_ident_at(p))
            while p.peek() and p.peek().kind == "sep" and p.peek().val == ",":
                p.advance()
                params.append(self.expect_ident_at(p))
        p.expect_sep(")")
        p.expect_sep("=")
        body = p.expr()
        if name in self.funcs and params:
            raise ParseError("SyntaxError")
        self.funcs[name] = {"params": params, "body": body}

    def expect_word_at(self, p, w):
        if not p.is_word(w):
            raise ParseError("SyntaxError")
        return p.advance().val

    def expect_ident_at(self, p):
        t = p.peek()
        if t is None or t.kind != "word" or t.val in KEYWORDS:
            raise ParseError("SyntaxError", t.line if t else None)
        return p.advance().val

    def exec_if(self, stmt, out):
        p = Parser(stmt)
        p.pos = 1  # skip 'if'
        cond = p.expr()
        p.expect_word("then")
        if p.is_word("else"):
            p.advance()
            branch = p.expr()
            take = self.truth(self.eval(cond))
        else:
            branch = p.expr()
            take = not self.truth(self.eval(cond))
        # parse entire if as expression: cond then A else B
        p = Parser(stmt)
        p.pos = 1
        cond_node = p.expr()
        # now at 'then'
        if p.is_word("then"):
            p.advance()
            then_node = p.expr()
        else:
            raise ParseError("SyntaxError")
        else_node = None
        if p.is_word("else"):
            p.advance()
            else_node = p.expr()
        val = self.eval(cond_node) if take else self.eval(else_node)
        if val is not None:
            out.append(self.fmt(val))

    def fmt(self, v):
        if isinstance(v, Fraction):
            if v.denominator == 1:
                return str(v.numerator)
            return "%d/%d" % (v.numerator, v.denominator)
        return str(v)

    def eval(self, node):
        if node is None:
            return None
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "var":
            name = node[1]
            if name not in self.globals:
                raise CError("NameError")
            return self.globals[name]
        if kind == "neg":
            return -self.eval(node[1])
        if kind == "not":
            return self.truth(self.eval(node[1]))
        if kind == "add":
            return self.binop(node[1], self.eval(node[2]), self.eval(node[3]))
        if kind == "mul":
            return self.binop(node[1], self.eval(node[2]), self.eval(node[3]))
        if kind == "pow":
            return self.power(self.eval(node[1]), self.eval(node[2]))
        if kind == "cmp":
            return self.compare(node[1], self.eval(node[2]), self.eval(node[3]))
        if kind == "or":
            return 1 if self.truth(self.eval(node[1])) else self.eval(node[2])
        if kind == "and":
            return 0 if not self.truth(self.eval(node[1])) else self.eval(node[2])
        if kind == "call":
            return self.eval_call(node)
        if kind == "seq":
            return self.eval(node[1])
        raise CError("TypeError")

    def truth(self, v):
        return v != 0

    def compare(self, op, a, b):
        try:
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
            elif op == ">=":
                r = a >= b
            else:
                raise CError("TypeError")
        except TypeError:
            raise CError("TypeError")
        return 1 if r else 0

    def binop(self, op, a, b):
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if b == 0:
                raise CError("ZeroDivisionError")
            return a / b
        if op == "%":
            if not (isinstance(a, Fraction) and isinstance(b, Fraction)):
                raise CError("TypeError")
            if b == 0:
                raise CError("ZeroDivisionError")
            if a.denominator != 1 or b.denominator != 1:
                raise CError("TypeError")
            return a % b
        raise CError("TypeError")

    def power(self, base, exp):
        if isinstance(exp, bool):
            raise CError("TypeError")
        if isinstance(exp, Fraction):
            if exp.denominator != 1:
                raise CError("TypeError")
            exp = exp.numerator
        if not isinstance(exp, int):
            raise CError("TypeError")
        if abs(exp) > 1000:
            raise CError("ValueError")
        b = self.to_fraction(base)
        if exp < 0:
            if b == 0:
                raise CError("ZeroDivisionError")
            return Fraction(b.denominator, b.numerator ** (-exp))
        return b ** exp

    def to_fraction(self, v):
        if isinstance(v, Fraction):
            return v
        if isinstance(v, int):
            return Fraction(v)
        raise CError("TypeError")

    def eval_call(self, node):
        fname = node[1]
        args = [self.eval(a) for a in node[2]]
        if fname in self.funcs:
            fn = self.funcs[fname]
            params = fn["params"]
            if len(args) != len(params):
                raise CError("TypeError")
            saved = self.globals
            env = {}
            for p, a in zip(params, args):
                if p in env:
                    raise ParseError("SyntaxError")
                env[p] = a
            self.globals = dict(saved)
            self.globals.update(env)
            self.fn_depth += 1
            try:
                result = self.eval(fn["body"])
            finally:
                self.fn_depth -= 1
                self.globals = saved
            return result
        if fname in BUILTINS:
            return BUILTINS[fname](args)
        raise CError("NameError")


BUILTINS = {
    "abs": lambda args: abs(args[0]),
    "min": lambda args: min(args),
    "max": lambda args: max(args),
}


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        src = f.read()
    print("\n".join(Interp().run(src)))


if __name__ == "__main__":
    main()
