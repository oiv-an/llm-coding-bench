import sys
from fractions import Fraction

KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}


class SyntaxErrorExc(Exception):
    pass


class Token:
    __slots__ = ("type", "value", "line", "col")

    def __init__(self, type_, value, line, col=0):
        self.type = type_
        self.value = value
        self.line = line
        self.col = col


def tokenize(source):
    tokens = []
    i = 0
    n = len(source)
    line = 1
    col = 0
    lines = source.split("\n")
    # We'll iterate char by char
    i = 0
    cur_line = 1
    cur_col = 0
    while i < n:
        c = source[i]
        if c == "\n":
            tokens.append(Token("NL", "\n", cur_line, cur_col))
            i += 1
            cur_line += 1
            cur_col = 0
            continue
        if c in " \t\r":
            i += 1
            cur_col += 1
            continue
        if c == "#":
            # comment to EOL
            while i < n and source[i] != "\n":
                i += 1
                cur_col += 1
            continue
        if c.isdigit() or c == ".":
            # number: [0-9]+ or [0-9]+\.[0-9]+
            start = i
            start_line = cur_line
            start_col = cur_col
            # read digits/dot
            # validate
            j = i
            has_dot = False
            # must start digit? spec: .5 нельзя, 5. нельзя => number must have digits before/after with optional dot
            if c == ".":
                raise SyntaxErrorExc(("bad number", cur_line))
            # read
            while j < n and (source[j].isdigit() or source[j] == "."):
                if source[j] == ".":
                    if has_dot:
                        break
                    has_dot = True
                j += 1
                if j >= n or (not (source[j].isdigit() or source[j] == ".")):
                    break
            # Actually simpler: consume contiguous digits/dots
            j = i
            while j < n and (source[j].isdigit() or source[j] == "."):
                j += 1
            numstr = source[i:j]
            # validate format
            if "." in numstr:
                a, b = numstr.split(".")
                if a == "" or b == "":
                    raise SyntaxErrorExc(("bad number", cur_line))
                if not a.isdigit() or not b.isdigit():
                    raise SyntaxErrorExc(("bad number", cur_line))
            else:
                if not numstr.isdigit():
                    raise SyntaxErrorExc(("bad number", cur_line))
            tokens.append(Token("NUM", numstr, cur_line, cur_col))
            # advance
            adv = j - i
            i = j
            cur_col += adv
            continue
        if c.isalpha() or c == "_":
            j = i
            while j < n and (source[j].isalnum() or source[j] == "_"):
                j += 1
            name = source[i:j]
            tokens.append(Token("IDENT", name, cur_line, cur_col))
            adv = j - i
            i = j
            cur_col += adv
            continue
        # two-char ops
        two = source[i:i+2]
        if two in ("==", "!=", "<=", ">="):
            tokens.append(Token("OP", two, cur_line, cur_col))
            i += 2
            cur_col += 2
            continue
        if c in ";(),=+-*/%^<>":
            if c == ";" or c == "," or c == "(" or c == ")" or c == "=":
                tokens.append(Token("PUNCT", c, cur_line, cur_col))
            else:
                tokens.append(Token("OP", c, cur_line, cur_col))
            i += 1
            cur_col += 1
            continue
        # invalid char
        raise SyntaxErrorExc(("bad char", cur_line))
    tokens.append(Token("EOF", None, cur_line, cur_col))
    return tokens


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.max_line = tokens[-1].line if tokens else 1

    def peek(self):
        return self.tokens[self.pos]

    def advance(self):
        t = self.tokens[self.pos]
        self.pos += 1
        return t

    def expect(self, type_, value=None):
        t = self.peek()
        if t.type != type_ or (value is not None and t.value != value):
            raise SyntaxErrorExc(("unexpected", t.line))
        return self.advance()

    # top-level: instructions separated by NL or ;
    def parse_program(self):
        stmts = []
        # skip leading NL
        self.skip_nl()
        while self.peek().type != "EOF":
            stmt = self.parse_stmt()
            stmts.append(stmt)
            # separator
            if self.peek().type == "PUNCT" and self.peek().value in (";",):
                self.advance()
                self.skip_nl()
                continue
            if self.peek().type == "NL":
                self.skip_nl()
                continue
            if self.peek().type == "EOF":
                break
            raise SyntaxErrorExc(("unexpected", self.peek().line))
        return stmts

    def skip_nl(self):
        while self.peek().type == "NL":
            self.advance()

    # statement
    def parse_stmt(self):
        t = self.peek()
        line = t.line
        if t.type == "IDENT" and t.value == "let":
            self.advance()
            name_tok = self.peek()
            if name_tok.type != "IDENT" or name_tok.value in KEYWORDS:
                raise SyntaxErrorExc(("expected name", name_tok.line))
            name = name_tok.value
            self.advance()
            self.expect("PUNCT", "=")
            expr = self.parse_expr_full()
            return ("let", name, expr, line)
        if t.type == "IDENT" and t.value == "print":
            self.advance()
            expr = self.parse_expr_full()
            return ("print", expr, line)
        if t.type == "IDENT" and t.value == "fn":
            self.advance()
            name_tok = self.peek()
            if name_tok.type != "IDENT" or name_tok.value in KEYWORDS:
                raise SyntaxErrorExc(("expected name", name_tok.line))
            name = name_tok.value
            self.advance()
            self.expect("PUNCT", "(")
            params = []
            if not (self.peek().type == "PUNCT" and self.peek().value == ")"):
                # parse params
                while True:
                    self.skip_nl()
                    pt = self.peek()
                    if pt.type != "IDENT" or pt.value in KEYWORDS:
                        raise SyntaxErrorExc(("expected param", pt.line))
                    if pt.value in params:
                        raise SyntaxErrorExc(("dup param", pt.line))
                    params.append(pt.value)
                    self.advance()
                    self.skip_nl()
                    if self.peek().type == "PUNCT" and self.peek().value == ",":
                        self.advance()
                        self.skip_nl()
                        continue
                    break
            self.expect("PUNCT", ")")
            self.skip_nl()
            self.expect("PUNCT", "=")
            # body expression: allow newlines ignored inside parens already; but expression can't span? body is one expr. skip nl?
            self.skip_nl()
            expr = self.parse_expr_full()
            return ("fn", name, params, expr, line)
        # assignment or expression statement
        if t.type == "IDENT":
            # check if followed by = (at this level, maybe with nl? no)
            if self.pos + 1 < len(self.tokens) and self.tokens[self.pos+1].type == "PUNCT" and self.tokens[self.pos+1].value == "=":
                name = t.value
                if name in KEYWORDS:
                    raise SyntaxErrorExc(("keyword name", t.line))
                self.advance()
                self.advance()  # =
                expr = self.parse_expr_full()
                return ("assign", name, expr, line)
        # expression statement
        expr = self.parse_expr_full()
        return ("expr", expr, line)

    def parse_expr_full(self):
        # handles if at top
        return self.parse_if()

    def parse_if(self):
        t = self.peek()
        if t.type == "IDENT" and t.value == "if":
            line = t.line
            self.advance()
            cond = self.parse_or()
            if not (self.peek().type == "IDENT" and self.peek().value == "then"):
                raise SyntaxErrorExc(("expected then", self.peek().line))
            self.advance()
            then_expr = self.parse_if()  # allow nested if? yes expression
            if not (self.peek().type == "IDENT" and self.peek().value == "else"):
                raise SyntaxErrorExc(("expected else", self.peek().line))
            self.advance()
            # else takes as far as possible
            else_expr = self.parse_if()
            return ("if", cond, then_expr, else_expr, line)
        return self.parse_or()

    def parse_or(self):
        node = self.parse_and()
        while self.peek().type == "IDENT" and self.peek().value == "or":
            self.advance()
            rhs = self.parse_and()
            node = ("or", node, rhs)
        return node

    def parse_and(self):
        node = self.parse_not()
        while self.peek().type == "IDENT" and self.peek().value == "and":
            self.advance()
            rhs = self.parse_not()
            node = ("and", node, rhs)
        return node

    def parse_not(self):
        if self.peek().type == "IDENT" and self.peek().value == "not":
            self.advance()
            operand = self.parse_cmp()
            return ("not", operand)
        return self.parse_cmp()

    def parse_cmp(self):
        node = self.parse_add()
        # comparison chain forbidden
        cmp_ops = {"==", "!=", "<", "<=", ">", ">="}
        if self.peek().type == "OP" and self.peek().value in cmp_ops:
            op = self.peek().value
            self.advance()
            rhs = self.parse_add()
            node = ("cmp", op, node, rhs)
            # if another cmp follows -> syntax error
            if self.peek().type == "OP" and self.peek().value in cmp_ops:
                raise SyntaxErrorExc(("chain cmp", self.peek().line))
            return node
        return node

    def parse_add(self):
        node = self.parse_mul()
        while self.peek().type == "OP" and self.peek().value in ("+", "-"):
            op = self.peek().value
            self.advance()
            rhs = self.parse_mul()
            node = ("bin", op, node, rhs)
        return node

    def parse_mul(self):
        node = self.parse_unary()
        while self.peek().type == "OP" and self.peek().value in ("*", "/", "%"):
            op = self.peek().value
            self.advance()
            rhs = self.parse_unary()
            node = ("bin", op, node, rhs)
        return node

    def parse_unary(self):
        if self.peek().type == "OP" and self.peek().value == "-":
            self.advance()
            operand = self.parse_unary()
            return ("neg", operand)
        if self.peek().type == "OP" and self.peek().value == "+":
            self.advance()
            return self.parse_unary()
        return self.parse_pow()

    def parse_pow(self):
        # base ^ exponent, right assoc, exponent is unary-minus level
        base = self.parse_primary()
        if self.peek().type == "OP" and self.peek().value == "^":
            self.advance()
            # exponent: parse_unary? spec: exponent expression level of unary minus. parse_unary handles neg and pow? need avoid left recursion. 
            exp = self.parse_unary()
            # but parse_unary calls parse_pow, which would allow 2^3^2? Let's set exponent to parse_pow? spec: показатель — выражение уровня унарного минуса, и 2^3^2 = 2^(3^2). So exponent should be parse_pow? Actually right assoc: 2^3^2 = 2^(3^2). If exponent = parse_pow, then 3^2 computed. But parse_pow calls primary then ^ ... yes. However parse_unary wraps. Let's do exponent = self.parse_pow() then handle neg outside? Simpler: exponent_str = ...
            node = ("pow", base, exp)
            return node
        return base

    def parse_primary(self):
        self.skip_nl()  # inside parens newlines ignored; general? newlines are separators at top, but inside parens we skip. At expression level, NL should end. But to be safe, skip NL? Could mess. We'll not skip except in parens handling.
        t = self.peek()
        if t.type == "NL":
            # expression ended? 
            raise SyntaxErrorExc(("unexpected nl", t.line))
        if t.type == "NUM":
            self.advance()
            return ("num", t.value)
        if t.type == "IDENT":
            if t.value in KEYWORDS:
                if t.value == "if":
                    # if only full expr; but primary called in contexts where if not allowed? spec: if can be in primary positions? Actually if is full expression; here if appearing as primary after operator like 1 + if... forbidden. But parse_if at top; when parse_add calls parse_mul->parse_unary->parse_pow->parse_primary and sees if, we could reject. Raise syntax error.
                    raise SyntaxErrorExc(("unexpected if", t.line))
                raise SyntaxErrorExc(("unexpected keyword", t.line))
            name = t.value
            self.advance()
            # function call?
            if self.peek().type == "PUNCT" and self.peek().value == "(":
                self.advance()
                args = []
                self.skip_nl()
                if not (self.peek().type == "PUNCT" and self.peek().value == ")"):
                    while True:
                        self.skip_nl()
                        arg = self.parse_if()  # argument is full expression? spec: if can be argument
                        args.append(arg)
                        self.skip_nl()
                        if self.peek().type == "PUNCT" and self.peek().value == ",":
                            self.advance()
                            self.skip_nl()
                            continue
                        break
                self.expect("PUNCT", ")")
                return ("call", name, args)
            return ("var", name)
        if t.type == "PUNCT" and t.value == "(":
            self.advance()
            self.skip_nl()
            expr = self.parse_if()
            self.skip_nl()
            self.expect("PUNCT", ")")
            return expr
        raise SyntaxErrorExc(("unexpected", t.line))


def parse_source(source):
    tokens = tokenize(source)
    parser = Parser(tokens)
    # preprocessing: ignore newlines inside parentheses handled in tokenize? spec: newlines inside parens ignored. Need handle: convert NL tokens inside parens to skip. Let's handle in tokenizer? We'll post-process tokens: remove NL tokens that are inside parentheses.
    # redo with paren tracking
    toks = []
    depth = 0
    for t in tokens:
        if t.type == "PUNCT" and t.value == "(":
            depth += 1
            toks.append(t)
        elif t.type == "PUNCT" and t.value == ")":
            depth = max(0, depth - 1)
            toks.append(t)
        elif t.type == "NL":
            if depth > 0:
                continue
            toks.append(t)
        else:
            toks.append(t)
    parser = Parser(toks)
    stmts = parser.parse_program()
    # ensure consumed
    if parser.peek().type != "EOF":
        raise SyntaxErrorExc(("unexpected", parser.peek().line))
    return stmts


class RuntimeErrorExc(Exception):
    def __init__(self, kind, line):
        self.kind = kind
        self.line = line


class Interpreter:
    def __init__(self):
        self.globals = {}
        self.funcs = {}  # name -> (params, body_expr)
        # builtins
        self.builtin = {
            "abs": ("builtin", 1),
            "min": ("builtin", -1),
            "max": ("builtin", -1),
        }
        self.call_depth = 0

    def fmt_num(self, x):
        # x Fraction
        if x.denominator == 1:
            return str(x.numerator)
        return f"{x.numerator}/{x.denominator}"

    def truthy(self, x):
        return x != 0

    def eval_expr(self, node, env, depth=0):
        if depth > 200:
            # not here
            pass
        kind = node[0]
        if kind == "num":
            s = node[1]
            if "." in s:
                a, b = s.split(".")
                return Fraction(int(a + b), 10 ** len(b))
            return Fraction(int(s))
        if kind == "var":
            name = node[1]
            if name in env:
                return env[name]
            if name in self.globals:
                return self.globals[name]
            raise RuntimeErrorExc("NameError", 0)  # line filled by caller? Need line propagation
        if kind == "neg":
            return -self.eval_expr(node[1], env, depth)
        if kind == "bin":
            op = node[1]
            left = self.eval_expr(node[2], env, depth)
            if op == "+":
                return left + self.eval_expr(node[3], env, depth)
            if op == "-":
                return left - self.eval_expr(node[3], env, depth)
            if op == "*":
                return left * self.eval_expr(node[3], env, depth)
            if op == "/":
                r = self.eval_expr(node[3], env, depth)
                if r == 0:
                    raise RuntimeErrorExc("ZeroDivisionError", 0)
                return left / r
            if op == "%":
                r = self.eval_expr(node[3], env, depth)
                if r == 0:
                    raise RuntimeErrorExc("ZeroDivisionError", 0)
                if left.denominator != 1 or r.denominator != 1:
                    raise RuntimeErrorExc("TypeError", 0)
                return Fraction(left.numerator % r.numerator, 1)  # python modulo
            raise RuntimeErrorExc("TypeError", 0)
        if kind == "pow":
            base = self.eval_expr(node[1], env, depth)
            exp = self.eval_expr(node[2], env, depth)
            if exp.denominator != 1:
                raise RuntimeErrorExc("TypeError", 0)
            e = exp.numerator
            if abs(e) > 1000:
                raise RuntimeErrorExc("ValueError", 0)
            if e >= 0:
                return base ** e
            else:
                if base == 0:
                    raise RuntimeErrorExc("ZeroDivisionError", 0)
                return 1 / (base ** (-e))
        if kind == "cmp":
            op = node[1]
            left = self.eval_expr(node[2], env, depth)
            right = self.eval_expr(node[3], env, depth)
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
        if kind == "not":
            v = self.eval_expr(node[1], env, depth)
            return Fraction(0) if self.truthy(v) else Fraction(1)
        if kind == "and":
            left = self.eval_expr(node[1], env, depth)
            if not self.truthy(left):
                return Fraction(0)
            right = self.eval_expr(node[2], env, depth)
            return Fraction(1) if self.truthy(right) else Fraction(0)
        if kind == "or":
            left = self.eval_expr(node[1], env, depth)
            if self.truthy(left):
                return Fraction(1)
            right = self.eval_expr(node[2], env, depth)
            return Fraction(1) if self.truthy(right) else Fraction(0)
        if kind == "if":
            cond = self.eval_expr(node[1], env, depth)
            if self.truthy(cond):
                return self.eval_expr(node[2], env, depth)
            else:
                return self.eval_expr(node[3], env, depth)
        if kind == "call":
            name = node[1]
            arg_nodes = node[2]
            # evaluate args left to right
            args = [self.eval_expr(a, env, depth) for a in arg_nodes]
            # resolve function
            if name in self.funcs:
                params, body = self.funcs[name]
                if len(params) != len(args):
                    raise RuntimeErrorExc("TypeError", 0)
                if self.call_depth >= 200:
                    raise RuntimeErrorExc("RecursionError", 0)
                self.call_depth += 1
                new_env = dict(env)
                # globals visible: env already contains globals? We'll pass globals as base. Need merge.
                # Actually env is local scope; globals separate. For function body: params + globals at call time.
                # We'll construct env with globals copy then params overlay.
                new_env = dict(self.globals)
                new_env.update(env)  # local? but top-level env is globals? We'll manage: top-level env is self.globals reference
                # Actually simpler: top-level env is self.globals. For function, start from self.globals copy then params.
                new_env = dict(self.globals)
                for i, p in enumerate(params):
                    new_env[p] = args[i]
                try:
                    result = self.eval_expr(body, new_env, depth + 1)
                finally:
                    self.call_depth -= 1
                return result
            # builtin?
            if name == "abs":
                if len(args) != 1:
                    raise RuntimeErrorExc("TypeError", 0)
                return abs(args[0])
            if name == "min":
                if len(args) < 1:
                    raise RuntimeErrorExc("TypeError", 0)
                return min(args)
            if name == "max":
                if len(args) < 1:
                    raise RuntimeErrorExc("TypeError", 0)
                return max(args)
            # user function maybe shadow? if not found
            raise RuntimeErrorExc("NameError", 0)
        raise RuntimeErrorExc("TypeError", 0)

    def run(self, stmts):
        output = []
        for stmt in stmts:
            try:
                self.exec_stmt(stmt, 0)
            except RuntimeErrorExc as e:
                # line = stmt line
                line = stmt[-1] if isinstance(stmt, tuple) else 0
                if e.line:
                    line = e.line
                output.append(f"Error: {e.kind} (line {line})")
                break
            except SyntaxErrorExc as e:
                # shouldn't happen after parse
                line = e.args[1] if len(e.args) > 1 else 0
                output.append(f"Error: SyntaxError (line {line})")
                break
        return output

    def exec_stmt(self, stmt, depth):
        kind = stmt[0]
        line = stmt[-1]
        if kind == "let":
            _, name, expr, ln = stmt
            if name in KEYWORDS:
                raise RuntimeErrorExc("SyntaxError", ln)  # not spec but safety
            val = self.eval_expr_safe(expr, ln)
            self.globals[name] = val
        elif kind == "assign":
            _, name, expr, ln = stmt
            if name not in self.globals:
                raise RuntimeErrorExc("NameError", ln)
            val = self.eval_expr_safe(expr, ln)
            self.globals[name] = val
        elif kind == "print":
            _, expr, ln = stmt
            val = self.eval_expr_safe(expr, ln)
            self.output_append(self.fmt_num(val))
        elif kind == "fn":
            _, name, params, body, ln = stmt
            self.funcs[name] = (params, body)
        elif kind == "expr":
            _, expr, ln = stmt
            self.eval_expr_safe(expr, ln)

    def eval_expr_safe(self, node, line):
        try:
            return self.eval_expr(node, self.globals, 0)
        except RuntimeErrorExc as e:
            if not e.line:
                e.line = line
            # ensure line propagated
            e.line = e.line or line
            # We'll set line externally in run? Need raise with line.
            raise RuntimeErrorExc(e.kind, line)


def run(source):
    # parse
    try:
        stmts = parse_source(source)
    except SyntaxErrorExc as e:
        # line
        line = e.args[1] if (isinstance(e.args, tuple) and len(e.args) > 1) else None
        if line is None:
            line = 1
        # unexpected end -> last line
        last_line = source.count("\n") + (1 if source and not source.endswith("\n") else 0)
        if line > last_line or line == 0:
            line = last_line if last_line > 0 else 1
        return [f"Error: SyntaxError (line {line})"]
    interp = Interpreter()
    output_holder = []
    # monkey patch output
    orig_append = None
    # We'll collect via interp.output list
    interp._output = output_holder
    # patch eval_expr_safe? already calls output_append
    interp.output_append = output_holder.append
    res = interp.run(stmts)
    # run returns output already; but print statements appended? In run we didn't store. Let's adjust: exec_stmt print called output_append -> holder. But run() calls exec_stmt and on error appends. Need ensure holder used.
    # Actually run() appends error to `output` local list, not holder. Rework: make run collect in holder.
    return res

# Redesign run to use holder properly
def _run(source):
    try:
        stmts = parse_source(source)
    except SyntaxErrorExc as e:
        line = e.args[1] if (isinstance(e.args, tuple) and len(e.args) > 1) else 0
        last_line = source.count("\n") + (1 if source and not source.endswith("\n") else 0)
        if not line or line > last_line:
            line = last_line if last_line > 0 else 1
        return [f"Error: SyntaxError (line {line})"]
    interp = Interpreter()
    out = []
    interp.output_append = out.append
    # inject into exec
    orig_exec = interp.exec_stmt
    def exec_stmt(stmt, depth):
        kind = stmt[0]
        # call original but with output collection via monkey already set
        return orig_exec(stmt, depth)
    interp.exec_stmt = exec_stmt
    # override exec_stmt print path uses self.output_append already
    # But exec_stmt references self.output_append? We used self.output_append in code yes.
    for stmt in stmts:
        try:
            interp.exec_stmt(stmt, 0)
        except RuntimeErrorExc as e:
            line = stmt[-1]
            if e.line:
                line = e.line
            out.append(f"Error: {e.kind} (line {line})")
            break
        except SyntaxErrorExc as e:
            line = e.args[1] if (isinstance(e.args, tuple) and len(e.args) > 1) else stmt[-1]
            out.append(f"Error: SyntaxError (line {line})")
            break
    return out


# replace run
run = _run


if __name__ == "__main__":
    if len(sys.argv) >= 2:
        with open(sys.argv[1], encoding="utf-8") as f:
            src = f.read()
        for line in run(src):
            print(line)
