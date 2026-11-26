import sys
import json
from fractions import Fraction

KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}
KEYWORDS_ALL = KEYWORDS

OPS2 = {"==", "!=", "<=", ">="}


class Token:
    __slots__ = ("type", "value", "line")
    def __init__(self, type, value, line):
        self.type = type
        self.value = value
        self.line = line


def tokenize(src):
    tokens = []
    i = 0
    n = len(src)
    line = 1
    paren = 0
    while i < n:
        ch = src[i]
        if ch == "\n":
            if paren == 0:
                # emit newline separator if previous not separator
                if tokens and tokens[-1].type not in ("NL", "SEMI"):
                    tokens.append(Token("NL", "\n", line))
            line += 1
            i += 1
            continue
        if ch in " \t\r":
            i += 1
            continue
        if ch == "#":
            # skip to end of line
            while i < n and src[i] != "\n":
                i += 1
            continue
        if ch == ";":
            if tokens and tokens[-1].type not in ("NL", "SEMI"):
                tokens.append(Token("SEMI", ";", line))
            i += 1
            continue
        if ch == "(":
            paren += 1
            tokens.append(Token("LPAREN", "(", line))
            i += 1
            continue
        if ch == ")":
            paren -= 1
            if paren < 0:
                raise SyntaxError("unexpected )")
            tokens.append(Token("RPAREN", ")", line))
            i += 1
            continue
        if ch == ",":
            tokens.append(Token("COMMA", ",", line))
            i += 1
            continue
        if ch == "=":
            # could be == ?
            if i + 1 < n and src[i+1] == "=":
                tokens.append(Token("OP", "==", line))
                i += 2
                continue
            tokens.append(Token("ASSIGN", "=", line))
            i += 1
            continue
        if ch in "<>":
            if i + 1 < n and src[i+1] == "=":
                tokens.append(Token("OP", ch + "=", line))
                i += 2
                continue
            tokens.append(Token("OP", ch, line))
            i += 1
            continue
        if ch == "!":
            if i + 1 < n and src[i+1] == "=":
                tokens.append(Token("OP", "!=", line))
                i += 2
                continue
            raise SyntaxError("unexpected !")
        if ch in "+-*/%^":
            tokens.append(Token("OP", ch, line))
            i += 1
            continue
        if ch.isdigit():
            j = i
            while j < n and src[j].isdigit():
                j += 1
            if j < n and src[j] == ".":
                j += 1
                start = j
                while j < n and src[j].isdigit():
                    j += 1
                if j == start:
                    raise SyntaxError("bad number")
                tokens.append(Token("NUM", src[i:j], line))
                i = j
                continue
            tokens.append(Token("NUM", src[i:j], line))
            i = j
            continue
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"):
                j += 1
            word = src[i:j]
            if word in KEYWORDS:
                tokens.append(Token(word.upper(), word, line))
            else:
                tokens.append(Token("NAME", word, line))
            i = j
            continue
        raise SyntaxError(f"unexpected char {ch!r}")
    if paren != 0:
        raise SyntaxError("unbalanced parens")
    return tokens


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.last_line = tokens[-1].line if tokens else 1

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def advance(self):
        t = self.peek()
        self.pos += 1
        return t

    def expect(self, type_, value=None):
        t = self.peek()
        if t is None or t.type != type_ or (value is not None and t.value != value):
            raise SyntaxError("unexpected token")
        self.pos += 1
        return t

    def parse_program(self):
        stmts = []
        # skip leading separators
        self.skip_sep()
        while self.peek() is not None:
            stmt = self.parse_stmt()
            stmts.append(stmt)
            self.skip_sep()
        return stmts

    def skip_sep(self):
        while self.peek() is not None and self.peek().type in ("NL", "SEMI"):
            self.advance()

    def parse_stmt(self):
        t = self.peek()
        if t is None:
            raise SyntaxError("unexpected end")
        line = t.line
        if t.type == "LET":
            self.advance()
            name_tok = self.expect("NAME")
            self.expect("ASSIGN")
            expr = self.parse_expr()
            return ("let", name_tok.value, expr, line)
        if t.type == "PRINT":
            self.advance()
            expr = self.parse_expr()
            return ("print", expr, line)
        if t.type == "FN":
            self.advance()
            name_tok = self.expect("NAME")
            self.expect("LPAREN")
            params = []
            if self.peek() and self.peek().type == "RPAREN":
                self.advance()
            else:
                pt = self.expect("NAME")
                params.append(pt.value)
                while self.peek() and self.peek().type == "COMMA":
                    self.advance()
                    pt = self.expect("NAME")
                    params.append(pt.value)
                self.expect("RPAREN")
            # uniqueness
            if len(set(params)) != len(params):
                raise SyntaxError("dup params")
            self.expect("ASSIGN")
            body = self.parse_expr()
            return ("fn", name_tok.value, params, body, line)
        # assignment or expr
        if t.type == "NAME":
            # lookahead for =
            if self.pos + 1 < len(self.tokens) and self.tokens[self.pos+1].type == "ASSIGN":
                name = t.value
                if name in KEYWORDS:
                    raise SyntaxError("keyword as name")
                self.advance()
                self.advance()  # =
                expr = self.parse_expr()
                return ("assign", name, expr, line)
        expr = self.parse_expr()
        return ("expr", expr, line)

    def parse_expr(self):
        t = self.peek()
        if t is not None and t.type == "IF":
            self.advance()
            cond = self.parse_or()
            if not (self.peek() and self.peek().type == "THEN"):
                raise SyntaxError("expected then")
            self.advance()
            a = self.parse_expr()
            if not (self.peek() and self.peek().type == "ELSE"):
                raise SyntaxError("expected else")
            self.advance()
            b = self.parse_expr()
            return ("if", cond, a, b)
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.peek() and self.peek().type == "OR":
            self.advance()
            right = self.parse_and()
            left = ("or", left, right)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.peek() and self.peek().type == "AND":
            self.advance()
            right = self.parse_not()
            left = ("and", left, right)
        return left

    def parse_not(self):
        if self.peek() and self.peek().type == "NOT":
            self.advance()
            operand = self.parse_not()
            return ("not", operand)
        return self.parse_cmp()

    def parse_cmp(self):
        left = self.parse_add()
        t = self.peek()
        if t is not None and t.type == "OP" and t.value in ("==", "!=", "<", "<=", ">", ">="):
            op = t.value
            self.advance()
            right = self.parse_add()
            # chained check
            t2 = self.peek()
            if t2 is not None and t2.type == "OP" and t2.value in ("==", "!=", "<", "<=", ">", ">="):
                raise SyntaxError("chained comparison")
            return ("cmp", op, left, right)
        return left

    def parse_add(self):
        left = self.parse_mul()
        while self.peek() and self.peek().type == "OP" and self.peek().value in ("+", "-"):
            op = self.advance().value
            right = self.parse_mul()
            left = ("bin", op, left, right)
        return left

    def parse_mul(self):
        left = self.parse_unary()
        while self.peek() and self.peek().type == "OP" and self.peek().value in ("*", "/", "%"):
            op = self.advance().value
            right = self.parse_unary()
            left = ("bin", op, left, right)
        return left

    def parse_unary(self):
        if self.peek() and self.peek().type == "OP" and self.peek().value == "-":
            self.advance()
            operand = self.parse_power()
            return ("neg", operand)
        return self.parse_power()

    def parse_power(self):
        base = self.parse_primary()
        if self.peek() and self.peek().type == "OP" and self.peek().value == "^":
            self.advance()
            exp = self.parse_unary()
            return ("pow", base, exp)
        return base

    def parse_primary(self):
        t = self.peek()
        if t is None:
            raise SyntaxError("unexpected end")
        if t.type == "NUM":
            self.advance()
            # validate number format: integer or decimal with digits both sides
            v = t.value
            if "." in v:
                a, b = v.split(".")
                if not (a.isdigit() and b.isdigit() and a != "" and b != ""):
                    raise SyntaxError("bad number")
            else:
                if not v.isdigit():
                    raise SyntaxError("bad number")
            return ("num", v)
        if t.type == "NAME":
            if t.value in KEYWORDS:
                raise SyntaxError("keyword as name")
            self.advance()
            if self.peek() and self.peek().type == "LPAREN":
                self.advance()
                args = []
                if not (self.peek() and self.peek().type == "RPAREN"):
                    args.append(self.parse_expr())
                    while self.peek() and self.peek().type == "COMMA":
                        self.advance()
                        args.append(self.parse_expr())
                self.expect("RPAREN")
                return ("call", t.value, args)
            return ("var", t.value)
        if t.type == "LPAREN":
            self.advance()
            expr = self.parse_expr()
            self.expect("RPAREN")
            return expr
        raise SyntaxError("unexpected token")


def parse_num_str(s):
    if "." in s:
        a, b = s.split(".")
        return Fraction(int(a), 1) + Fraction(int(b), 10 ** len(b))
    return Fraction(int(s), 1)


def to_str(val):
    # val Fraction
    if val.denominator == 1:
        return str(val.numerator)
    # sign on numerator
    return f"{val.numerator}/{val.denominator}"


class Env:
    def __init__(self, parent=None):
        self.vars = {}
        self.parent = parent
        self.funcs = {}  # shared? we'll use global funcs

MAX_DEPTH = 200


def eval_expr(node, globals_vars, funcs, depth):
    # depth: number of user function calls currently
    t = node[0]
    if t == "num":
        return parse_num_str(node[1])
    if t == "var":
        name = node[1]
        if name in locals_placeholder:
            pass
        # search globals (functions env includes locals handled separately)
        # This eval_expr is called with a locals dict via closure? We'll pass env
        pass
    # We need restructure: pass env object
    raise RuntimeError("bad")


# Rework eval with env dict


def run(source):
    # tokenize+parse
    try:
        tokens = tokenize(source)
    except SyntaxError as e:
        # determine line
        # last token?
        line = 1
        if tokens:
            line = tokens[-1].line
        # spec: first unexpected token line; for unexpected end -> last line
        # We'll just use message? Need line number. We'll store in exception? Use custom.
        # Re-tokenize impossible. Just try parse line from source lines count
        line = source.count("\n") + 1 if source else 1
        # but if syntax error during tokenize, estimate
        return [f"Error: SyntaxError (line {line})"]
    # parse
    try:
        parser = Parser(tokens)
        stmts = parser.parse_program()
    except SyntaxError:
        # line: first unexpected token line; parser didn't track. Use tokens pos
        # approximate: if pos < len, line = tokens[pos].line else last token line
        # But parser lost. We'll create parser again to get pos? Re-run parse
        parser2 = Parser(tokens)
        try:
            parser2.parse_program()
        except SyntaxError:
            pos = parser2.pos
            if pos < len(tokens):
                line = tokens[pos].line
            else:
                line = tokens[-1].line if tokens else 1
        return [f"Error: SyntaxError (line {line})"]

    # execution
    out = []
    gvars = {}
    funcs = {}
    # recursion depth
    import sys as _sys
    _sys.setrecursionlimit(10000)

    class RuntimeErrorKind(Exception):
        def __init__(self, kind, line):
            self.kind = kind
            self.line = line

    def is_truthy(v):
        return v != 0

    def eval_expr(node, env, depth):
        if depth > MAX_DEPTH + 1:
            raise RuntimeErrorKind("RecursionError", None)
        kind = node[0]
        if kind == "num":
            return parse_num_str(node[1])
        if kind == "var":
            name = node[1]
            # env is dict of locals or globals; check locals first
            if name in env:
                return env[name]
            if name in gvars:
                return gvars[name]
            raise RuntimeErrorKind("NameError", None)
        if kind == "neg":
            return -eval_expr(node[1], env, depth)
        if kind == "bin":
            op = node[1]
            l = eval_expr(node[2], env, depth)
            if op == "+":
                r = eval_expr(node[3], env, depth)
                if isinstance(l, Fraction) and isinstance(r, Fraction):
                    return l + r
                raise RuntimeErrorKind("TypeError", None)
            if op == "-":
                r = eval_expr(node[3], env, depth)
                return l - r
            if op == "*":
                r = eval_expr(node[3], env, depth)
                return l * r
            if op == "/":
                r = eval_expr(node[3], env, depth)
                if r == 0:
                    raise RuntimeErrorKind("ZeroDivisionError", None)
                return l / r
            if op == "%":
                r = eval_expr(node[3], env, depth)
                if not (isinstance(l, Fraction) and l.denominator == 1 and isinstance(r, Fraction) and r.denominator == 1):
                    raise RuntimeErrorKind("TypeError", None)
                if r == 0:
                    raise RuntimeErrorKind("ZeroDivisionError", None)
                # Python modulo sign of divisor
                li = l.numerator
                ri = r.numerator
                res = li % ri
                return Fraction(res, 1)
            raise RuntimeErrorKind("TypeError", None)
        if kind == "cmp":
            op = node[1]
            l = eval_expr(node[2], env, depth)
            r = eval_expr(node[3], env, depth)
            if op == "==":
                return Fraction(1) if l == r else Fraction(0)
            if op == "!=":
                return Fraction(1) if l != r else Fraction(0)
            if op == "<":
                return Fraction(1) if l < r else Fraction(0)
            if op == "<=":
                return Fraction(1) if l <= r else Fraction(0)
            if op == ">":
                return Fraction(1) if l > r else Fraction(0)
            if op == ">=":
                return Fraction(1) if l >= r else Fraction(0)
        if kind == "and":
            l = eval_expr(node[1], env, depth)
            if l == 0:
                return Fraction(0)
            r = eval_expr(node[2], env, depth)
            return Fraction(1) if r != 0 else Fraction(0)
        if kind == "or":
            l = eval_expr(node[1], env, depth)
            if l != 0:
                return Fraction(1)
            r = eval_expr(node[2], env, depth)
            return Fraction(1) if r != 0 else Fraction(0)
        if kind == "not":
            v = eval_expr(node[1], env, depth)
            return Fraction(1) if v == 0 else Fraction(0)
        if kind == "if":
            c = eval_expr(node[1], env, depth)
            if c != 0:
                return eval_expr(node[2], env, depth)
            return eval_expr(node[3], env, depth)
        if kind == "pow":
            base = eval_expr(node[1], env, depth)
            exp = eval_expr(node[2], env, depth)
            # exponent must be integer
            if not (isinstance(exp, Fraction) and exp.denominator == 1):
                raise RuntimeErrorKind("TypeError", None)
            eint = exp.numerator
            if abs(eint) > 1000:
                raise RuntimeErrorKind("ValueError", None)
            # compute exact rational
            if eint >= 0:
                return base ** eint
            else:
                # base nonzero
                if base == 0:
                    raise RuntimeErrorKind("ZeroDivisionError", None)
                return Fraction(1, 1) / (base ** (-eint))
        if kind == "call":
            fname = node[1]
            args_nodes = node[2]
            # eval args left to right
            argvals = [eval_expr(an, env, depth) for an in args_nodes]
            # builtin?
            if fname in funcs:
                f = funcs[fname]
                params = f[1]
                body = f[2]
                if len(params) != len(argvals):
                    raise RuntimeErrorKind("TypeError", None)
                new_env = dict(env)
                # globals visible; env already may be locals+globals mixed? We use env as locals+? 
                # We'll pass gvars separately? Simplify: env includes all visible names; make child copy
                for pname, aval in zip(params, argvals):
                    new_env[pname] = aval
                return eval_expr(body, new_env, depth + 1)
            # builtins
            if fname == "abs":
                if len(argvals) != 1:
                    raise RuntimeErrorKind("TypeError", None)
                v = argvals[0]
                return abs(v)
            if fname == "min":
                if len(argvals) < 1:
                    raise RuntimeErrorKind("TypeError", None)
                return min(argvals)
            if fname == "max":
                if len(argvals) < 1:
                    raise RuntimeErrorKind("TypeError", None)
                return max(argvals)
            raise RuntimeErrorKind("NameError", None)
        raise RuntimeErrorKind("TypeError", None)

    def exec_program():
        _sys.setrecursionlimit(100000)
        out = []
        try:
            for stmt in stmts:
                stype = stmt[0]
                line = stmt[-1]
                try:
                    if stype == "let":
                        gvars[stmt[1]] = eval_expr(stmt[2], gvars, 0)
                    elif stype == "assign":
                        name = stmt[1]
                        if name not in gvars:
                            raise RuntimeErrorKind("NameError", line)
                        gvars[name] = eval_expr(stmt[2], gvars, 0)
                    elif stype == "print":
                        out.append(to_str(eval_expr(stmt[1], gvars, 0)))
                    elif stype == "fn":
                        funcs[stmt[1]] = (stmt[1], stmt[2], stmt[3])
                    elif stype == "expr":
                        eval_expr(stmt[1], gvars, 0)
                except RuntimeErrorKind as e:
                    raise RuntimeErrorKind(e.kind, line)
                except ZeroDivisionError:
                    raise RuntimeErrorKind("ZeroDivisionError", line)
                except TypeError:
                    raise RuntimeErrorKind("TypeError", line)
                except ValueError:
                    raise RuntimeErrorKind("ValueError", line)
                except RecursionError:
                    raise RuntimeErrorKind("RecursionError", line)
        except RuntimeErrorKind as e:
            out.append("Error: %s (line %d)" % (e.kind, e.line if e.line is not None else 1))
        except RecursionError:
            out.append("Error: RecursionError (line 1)")
        return out

    return exec_program()


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        src = f.read()
    res = run(src)
    for r in res:
        print(r)


if __name__ == "__main__":
    main()
