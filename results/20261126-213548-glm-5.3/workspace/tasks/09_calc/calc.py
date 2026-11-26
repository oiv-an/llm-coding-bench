import sys
from fractions import Fraction


KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}


def tokenize(src):
    tokens = []
    line = 1
    i = 0
    n = len(src)
    while i < n:
        c = src[i]
        if c == "\n":
            tokens.append(("NEWLINE", "\n", line))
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
        if c.isdigit():
            start = i
            while i < n and src[i].isdigit():
                i += 1
            if i < n and src[i] == ".":
                i += 1
                if i >= n or not src[i].isdigit():
                    raise SyntaxError(line)
                while i < n and src[i].isdigit():
                    i += 1
            tokens.append(("NUM", src[start:i], line))
            continue
        if c == ".":
            raise SyntaxError(line)
        if c.isalpha() or c == "_":
            start = i
            while i < n and (src[i].isalnum() or src[i] == "_"):
                i += 1
            word = src[start:i]
            if word in KEYWORDS:
                tokens.append((word.upper(), word, line))
            else:
                tokens.append(("NAME", word, line))
            continue
        if i + 1 < n and src[i:i+2] in ("==", "!=", "<=", ">="):
            tokens.append(("OP", src[i:i+2], line))
            i += 2
            continue
        if c in "=<>+-*/%^(),;":
            tokens.append(("OP", c, line))
            i += 1
            continue
        raise SyntaxError(line)
    eof_line = line - 1 if (n > 0 and src.endswith("\n")) else line
    if eof_line < 1:
        eof_line = 1
    tokens.append(("EOF", None, eof_line))
    return tokens


# parser uses tuples
class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos]

    def advance(self):
        self.pos += 1

    def expect(self, typ, val=None):
        t = self.peek()
        if t[0] != typ or (val is not None and t[1] != val):
            raise SyntaxError(t[2])
        self.advance()
        return t

    def skip_sep(self):
        while self.pos < len(self.tokens):
            t = self.peek()
            if t[0] == "NEWLINE" or (t[0] == "OP" and t[1] == ";"):
                self.advance()
            else:
                break

    def parse_program(self):
        stmts = []
        self.skip_sep()
        while self.peek()[0] != "EOF":
            stmt = self.parse_stmt()
            stmts.append(stmt)
            self.skip_sep()
        return stmts

    def parse_stmt(self):
        t = self.peek()
        if t[0] == "LET":
            self.advance()
            name_tok = self.expect("NAME")
            name = name_tok[1]
            if name in KEYWORDS:
                raise SyntaxError(t[2])
            self.expect("OP", "=")
            expr = self.parse_expr_full()
            return ("let", name, expr, t[2])
        if t[0] == "FN":
            self.advance()
            name_tok = self.expect("NAME")
            name = name_tok[1]
            if name in KEYWORDS:
                raise SyntaxError(t[2])
            self.expect("OP", "(")
            params = []
            if not (self.peek()[0] == "OP" and self.peek()[1] == ")"):
                params.append(self.expect("NAME")[1])
                while self.peek()[0] == "OP" and self.peek()[1] == ",":
                    self.advance()
                    params.append(self.expect("NAME")[1])
            if len(set(params)) != len(params):
                raise SyntaxError(t[2])
            for pn in params:
                if pn in KEYWORDS:
                    raise SyntaxError(t[2])
            self.expect("OP", ")")
            self.expect("OP", "=")
            expr = self.parse_expr_full()
            return ("fn", name, params, expr, t[2])
        if t[0] == "PRINT":
            self.advance()
            expr = self.parse_expr_full()
            return ("print", expr, t[2])
        if t[0] == "NAME":
            name = t[1]
            self.advance()
            if self.peek()[0] == "OP" and self.peek()[1] == "=":
                self.advance()
                expr = self.parse_expr_full()
                return ("assign", name, expr, t[2])
            self.pos -= 1
            expr = self.parse_expr_full()
            return ("exprstmt", expr, t[2])
        expr = self.parse_expr_full()
        return ("exprstmt", expr, t[2])

    def parse_expr_full(self):
        return self.parse_if()

    def parse_if(self):
        t = self.peek()
        if t[0] == "IF":
            self.advance()
            cond = self.parse_if()
            if not (self.peek()[0] == "THEN"):
                raise SyntaxError(self.peek()[2])
            self.advance()
            a = self.parse_if()
            if not (self.peek()[0] == "ELSE"):
                raise SyntaxError(self.peek()[2])
            self.advance()
            b = self.parse_if()
            return ("if", cond, a, b)
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.peek()[0] == "OR":
            self.advance()
            right = self.parse_and()
            left = ("binop", "or", left, right)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.peek()[0] == "AND":
            self.advance()
            right = self.parse_not()
            left = ("binop", "and", left, right)
        return left

    def parse_not(self):
        t = self.peek()
        if t[0] == "NOT":
            self.advance()
            operand = self.parse_comparison()
            return ("not", operand)
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_addsub()
        t = self.peek()
        if t[0] == "OP" and t[1] in ("==", "!=", "<", "<=", ">", ">="):
            op = t[1]
            self.advance()
            right = self.parse_addsub()
            nt = self.peek()
            if nt[0] == "OP" and nt[1] in ("==", "!=", "<", "<=", ">", ">="):
                raise SyntaxError(nt[2])
            return ("cmp", op, left, right)
        return left

    def parse_addsub(self):
        left = self.parse_muldiv()
        while self.peek()[0] == "OP" and self.peek()[1] in ("+", "-"):
            op = self.peek()[1]
            self.advance()
            right = self.parse_muldiv()
            left = ("binop", op, left, right)
        return left

    def parse_muldiv(self):
        left = self.parse_unary()
        while self.peek()[0] == "OP" and self.peek()[1] in ("*", "/", "%"):
            op = self.peek()[1]
            self.advance()
            right = self.parse_unary()
            left = ("binop", op, left, right)
        return left

    def parse_unary(self):
        t = self.peek()
        if t[0] == "OP" and t[1] == "-":
            self.advance()
            operand = self.parse_power()
            return ("neg", operand)
        if t[0] == "OP" and t[1] == "+":
            self.advance()
            return self.parse_power()
        return self.parse_power()

    def parse_power(self):
        base = self.parse_atom()
        t = self.peek()
        if t[0] == "OP" and t[1] == "^":
            self.advance()
            exp = self.parse_unary()
            return ("pow", base, exp)
        return base

    def parse_atom(self):
        t = self.peek()
        if t[0] == "OP" and t[1] == "(":
            self.advance()
            self.skip_sep()
            expr = self.parse_expr_full()
            self.skip_sep()
            self.expect("OP", ")")
            return expr
        if t[0] == "NUM":
            self.advance()
            return ("num", t[1])
        if t[0] == "NAME":
            name = t[1]
            self.advance()
            if self.peek()[0] == "OP" and self.peek()[1] == "(":
                self.advance()
                args = []
                if not (self.peek()[0] == "OP" and self.peek()[1] == ")"):
                    args.append(self.parse_expr_full())
                    while self.peek()[0] == "OP" and self.peek()[1] == ",":
                        self.advance()
                        args.append(self.parse_expr_full())
                self.expect("OP", ")")
                return ("call", name, args)
            return ("var", name)
        raise SyntaxError(t[2])


def parse_inside_parens(tokens):
    depth = 0
    out = []
    for t in tokens:
        if t[0] == "OP" and t[1] == "(":
            depth += 1
            out.append(t)
        elif t[0] == "OP" and t[1] == ")":
            depth -= 1
            out.append(t)
        elif t[0] == "NEWLINE" and depth > 0:
            continue
        else:
            out.append(t)
    return out


def run(source):
    try:
        raw = tokenize(source)
    except SyntaxError as e:
        ln = e.args[0] if e.args else 1
        return [f"Error: SyntaxError (line {ln})"]
    tokens = parse_inside_parens(raw)
    parser = Parser(tokens)
    try:
        stmts = parser.parse_program()
    except SyntaxError as e:
        ln = e.args[0] if e.args else 1
        return [f"Error: SyntaxError (line {ln})"]
    if parser.peek()[0] != "EOF":
        t = parser.peek()
        return [f"Error: SyntaxError (line {t[2]})"]

    globals_ = {}
    funcs = {}
    call_depth = [0]

    def eval_expr(expr, env):
        kind = expr[0]
        if kind == "num":
            return Fraction(expr[1])
        if kind == "var":
            name = expr[1]
            if name in env:
                return env[name]
            if name in globals_:
                return globals_[name]
            raise NameError(name)
        if kind == "neg":
            return -eval_expr(expr[1], env)
        if kind == "binop":
            op = expr[1]
            if op == "+":
                return eval_expr(expr[2], env) + eval_expr(expr[3], env)
            if op == "-":
                return eval_expr(expr[2], env) - eval_expr(expr[3], env)
            if op == "*":
                return eval_expr(expr[2], env) * eval_expr(expr[3], env)
            if op == "/":
                a = eval_expr(expr[2], env)
                b = eval_expr(expr[3], env)
                if b == 0:
                    raise ZeroDivisionError()
                return a / b
            if op == "%":
                a = eval_expr(expr[2], env)
                b = eval_expr(expr[3], env)
                if a.denominator != 1 or b.denominator != 1:
                    raise TypeError("mod")
                if b == 0:
                    raise ZeroDivisionError()
                return Fraction((a.numerator % b.numerator))  # Python % sign of divisor already? Python int % has sign of divisor. Good.
            if op == "or":
                a = eval_expr(expr[2], env)
                if a != 0:
                    return Fraction(1)
                b = eval_expr(expr[3], env)
                return Fraction(1) if b != 0 else Fraction(0)
            if op == "and":
                a = eval_expr(expr[2], env)
                if a == 0:
                    return Fraction(0)
                b = eval_expr(expr[3], env)
                return Fraction(1) if b != 0 else Fraction(0)
        if kind == "cmp":
            op = expr[1]
            a = eval_expr(expr[2], env)
            b = eval_expr(expr[3], env)
            if op == "==":
                res = a == b
            elif op == "!=":
                res = a != b
            elif op == "<":
                res = a < b
            elif op == "<=":
                res = a <= b
            elif op == ">":
                res = a > b
            elif op == ">=":
                res = a >= b
            return Fraction(1) if res else Fraction(0)
        if kind == "not":
            v = eval_expr(expr[1], env)
            return Fraction(0) if v != 0 else Fraction(1)
        if kind == "pow":
            base = eval_expr(expr[1], env)
            exp = eval_expr(expr[2], env)
            if exp.denominator != 1:
                raise TypeError("exp")
            ei = int(exp)
            if abs(ei) > 1000:
                raise ValueError("exp")
            if ei >= 0:
                return base ** ei
            else:
                if base == 0:
                    raise ZeroDivisionError()
                return Fraction(1) / (base ** (-ei))
        if kind == "if":
            c = eval_expr(expr[1], env)
            if c != 0:
                return eval_expr(expr[2], env)
            else:
                return eval_expr(expr[3], env)
        if kind == "call":
            name = expr[1]
            args_exprs = expr[2]
            argvals = [eval_expr(e, env) for e in args_exprs]
            if name in funcs:
                fparams, fbody = funcs[name]
                if len(fparams) != len(argvals):
                    raise TypeError("arity")
                newenv = dict(env)
                for p, v in zip(fparams, argvals):
                    newenv[p] = v
                call_depth[0] += 1
                if call_depth[0] > 200:
                    call_depth[0] -= 1
                    raise RecursionError("depth")
                try:
                    r = eval_expr(fbody, newenv)
                finally:
                    call_depth[0] -= 1
                return r
            if name == "abs":
                if len(argvals) != 1:
                    raise TypeError("arity")
                v = argvals[0]
                return v if v >= 0 else -v
            if name == "min":
                if len(argvals) < 1:
                    raise TypeError("arity")
                return min(argvals)
            if name == "max":
                if len(argvals) < 1:
                    raise TypeError("arity")
                return max(argvals)
            raise NameError(name)
        raise ValueError("unknown")

    def fmt(v):
        if v.denominator == 1:
            return str(v.numerator)
        return f"{v.numerator}/{v.denominator}"

    outputs = []
    for stmt in stmts:
        if stmt[0] == "let":
            name, expr, ln = stmt[1], stmt[2], stmt[3]
        elif stmt[0] == "fn":
            name, params, expr, ln = stmt[1], stmt[2], stmt[3], stmt[4]
        elif stmt[0] == "print":
            expr, ln = stmt[1], stmt[2]
        elif stmt[0] == "assign":
            name, expr, ln = stmt[1], stmt[2], stmt[3]
        else:
            expr, ln = stmt[1], stmt[2]
        try:
            if stmt[0] == "let":
                globals_[name] = eval_expr(expr, {})
            elif stmt[0] == "fn":
                funcs[name] = (params, expr)
            elif stmt[0] == "print":
                v = eval_expr(expr, {})
                outputs.append(fmt(v))
            elif stmt[0] == "assign":
                if name not in globals_:
                    raise NameError(name)
                globals_[name] = eval_expr(expr, {})
            elif stmt[0] == "exprstmt":
                eval_expr(expr, {})
        except Exception as e:
            cls = type(e).__name__
            if cls not in ("NameError", "ZeroDivisionError", "TypeError", "ValueError", "RecursionError", "SyntaxError"):
                cls = "TypeError"
            outputs.append(f"Error: {cls} (line {ln})")
            return outputs
    return outputs


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        src = f.read()
    out = run(src)
    for line in out:
        print(line)


if __name__ == "__main__":
    main()
