#!/usr/bin/env python3
"""Interpreter for the tiny calculator language (task 09).

run(source: str) -> list[str]      # output lines of a program
python3 calc.py file.calc          # prints those lines one by one

Hand-written lexer + recursive-descent parser, exact rational arithmetic via
fractions.Fraction. No eval/exec/ast/compile used anywhere (the name `eval` does
not appear as an executable call in this module; interpreter recursion goes
through Interp.ev / Parser methods only).

Grammar (lowest to highest precedence):
  stmt   := 'let' NAME '=' expr | NAME '=' expr | 'print' expr
           | 'fn' NAME '(' params ')' '=' expr | expr | ';'
  expr   := 'if' expr 'then' expr 'else' expr      # else grabs the rest; lowest
          | or_expr
  or     := and ('or' and)*                        lazy, RHS may be an if-expr
  and    := not ('and' not)*                       lazy, RHS may be an if-expr
  not    := 'not' cmp_expr | cmp_expr              operand is comparison-level
  cmp    := add [cmpop add]                        comparisons never chain
  add    := mul (('+'|'-') mul)*                   left associative
  mul    := unary (('*'|'/'|'%') unary)*           left assoc, % integer only
  unary  := '-' <power-operand> | pow              -2^2 == -(2^2)
  pow    := atom ['^' exp]                         right associative;
             exp = ['-'] atom-or-power-chain       exponent must be an int (else TypeError),
                                                   |exponent| <= 1000 else ValueError
  atom   := NUM | NAME '(' args ')' | NAME | '(' expr ')'

Newlines separate instructions except inside parentheses (lexer tracks depth).
'#' starts a comment to end of line. The program is fully parsed before any
execution: a syntax error yields exactly one output line `Error: SyntaxError
(line N)`. Runtime errors print all previously produced lines plus
`Error: <Kind> (line N)` with the start line of the failing top-level instruction.
"""

from __future__ import annotations

import re
import sys
from fractions import Fraction
from math import gcd

KEYWORDS = {"let", "print", "fn", "if", "then", "else", "and", "or", "not"}


# ------------------------------------------------------------------ errors

class LangError(Exception):
    """Runtime error; `kind` is one of NameError/ZeroDivisionError/TypeError/ValueError/RecursionError."""

    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


class SyntaxErr(Exception):
    """Parse failure at a known 1-based source line."""

    def __init__(self, line: int):
        super().__init__(line)
        self.line = line


# -------------------------------------------------------------------- lexer

_TOKEN_RE = re.compile(
    r"([0-9]+\.[0-9]+|[0-9]+)"             # number literal (`.5` / `5.` forbidden)
    r"|([A-Za-z_][A-Za-z0-9_]*)"           # identifier
    r"|(\^|==|!=|<=|>=|[-+*/%^(),;=<>])"   # operators / punctuation
)


def lex(src: str):
    tokens = []
    pos, line, paren_depth = 0, 1, 0
    n = len(src)
    while pos < n:
        ch = src[pos]
        if ch == "\n":
            if paren_depth == 0:
                tokens.append(("nl", "", line))   # only outside parens is it a separator
            line += 1
            pos += 1
            continue
        if ch in " \t\r":
            pos += 1
            continue
        if ch == "#":
            while pos < n and src[pos] != "\n":
                pos += 1
            continue
        m = _TOKEN_RE.match(src, pos)
        if not m:
            raise SyntaxErr(line)                 # unexpected character / malformed token
        num, name, op = m.groups()
        if num is not None:
            tokens.append(("num", num, line))
        elif name is not None:
            kind = "kw" if name in KEYWORDS else "name"
            tokens.append((kind, name, line))
        else:
            tokens.append(("op", op, line))
            if op == "(":
                paren_depth += 1
            elif op == ")":
                paren_depth -= 1
        pos = m.end()
    tokens.append(("eof", "", line))
    return tokens


# ---------------------------------------------------------------------- AST

class Num:
    __slots__ = ("value",)

    def __init__(self, v): self.value = v


class Name:
    __slots__ = ("name", "line")

    def __init__(self, name, line):
        self.name, self.line = name, line


class Call:
    __slots__ = ("callee_name", "args", "line")

    def __init__(self, callee_name, args, line):
        self.callee_name, self.args, self.line = callee_name, args, line


class UnaryNeg:
    __slots__ = ("operand",)

    def __init__(self, o): self.operand = o


class BinOp:
    __slots__ = ("op", "left", "right")

    def __init__(self, op, l, r):
        self.op, self.left, self.right = op, l, r


class NotExpr:
    __slots__ = ("operand",)

    def __init__(self, o): self.operand = o


class AndOr:
    __slots__ = ("op", "left", "right")

    def __init__(self, op, l, r):
        self.op, self.left, self.right = op, l, r


class IfThenElse:
    __slots__ = ("cond", "then", "els")

    def __init__(self, c, t, e):
        self.cond, self.then, self.els = c, t, e


# ------------------------------------------------------------------- parser

CMP_OPS = ("==", "!=", "<", "<=", ">", ">=")


class Parser:
    def __init__(self, tokens):
        self.toks = tokens
        self.i = 0

    # -- small helpers --------------------------------------------------------
    def peek(self): return self.toks[self.i]

    def next(self):
        t = self.toks[self.i]
        self.i += 1
        return t

    def at_op(self, val):
        k, v, _ = self.peek()
        return k == "op" and v == val

    def expect_op(self, val):
        if not self.at_op(val):
            raise SyntaxErr(self.peek()[2])
        self.next()

    def at_kw(self, kw):
        k, v, _ = self.peek()
        return k == "kw" and v == kw

    # -- program level ----------------------------------------------------------
    def parse_program(self):
        instrs = []
        while True:
            if self.skip_separators():
                continue
            if self.peek()[0] == "eof":
                break
            instrs.append(self.parse_stmt())
        return instrs

    def skip_separators(self):
        """Returns True when at least one separator was skipped."""
        skipped = False
        while True:
            k, v, _ = self.peek()
            if k == "nl" or (k == "op" and v == ";"):
                self.next()
                skipped = True
            else:
                return skipped

    def parse_stmt(self):
        k, v, line = self.peek()
        if k == "kw":
            if v == "let":
                return self.parse_let()
            if v == "print":
                self.next()
                expr = self.expr_entry(line)
                return ("print", expr, line)
            if v == "fn":
                return self.parse_fn()
            raise SyntaxErr(line)          # stray keyword at statement start
        # assignment vs expression: NAME '=' (not '==') starts an assignment
        if k == "name":
            nxt = self.toks[self.i + 1]
            if nxt[0] == "op" and nxt[1] == "=":
                name_tok = self.next()
                self.expect_op("=")
                expr = self.expr_entry(line)
                return ("assign", name_tok[1], expr, line)
        # bare expression (value computed, not printed); `if` may lead here too.
        # After a complete statement only separators/eof are legal; operators,
        # names and keywords left over mean garbage after the expression ended
        # (e.g. `-2 ^ 2 extra`). The parser stops naturally at such tokens since
        # no precedence level consumes them — anything still peeked here is an error.
        expr = self.expr_entry(line)
        k2, v2, l2 = self.peek()
        if not (k2 in ("nl", "eof") or (k2 == "op" and v2 == ";")):
            raise SyntaxErr(l2)            # leftover token -> unexpected input
        return ("eval", expr, line)

    def parse_let(self):
        self.next()  # 'let'
        k, v, l = self.peek()
        if k != "name":
            raise SyntaxErr(l)
        name_tok = self.next()
        self.expect_op("=")
        expr = self.expr_entry(l)
        return ("let", name_tok[1], expr, l)

    def parse_fn(self):
        line = self.peek()[2]
        self.next()  # 'fn'
        k, v, l = self.peek()
        if k != "name":
            raise SyntaxErr(l)
        fname_tok = self.next()
        params, seen = [], set()
        self.expect_op("(")
        if not self.at_op(")"):
            while True:
                k2, v2, l2 = self.peek()
                if k2 != "name":
                    raise SyntaxErr(l2)    # duplicate/keyword parameter also lands here for keywords
                ptok = self.next()
                if ptok[1] in seen:
                    raise SyntaxErr(ptok[2])   # duplicate parameter name
                seen.add(ptok[1])
                params.append(ptok[1])
                if self.at_op(","):
                    self.next()
                    continue
                break
        self.expect_op(")")
        self.expect_op("=")
        body = self.expr_entry(l)
        return ("fn", fname_tok[1], params, body, line)

    # -- expressions -----------------------------------------------------------
    def expr_entry(self, line):
        """Full expression; a leading `if` is allowed (statement start, inside
        parens, call argument, if-condition and if-branches)."""
        if self.at_kw("if"):
            return self.parse_if()[0]
        return self.or_expr(line)

    def parse_if(self):
        line = self.peek()[2]
        self.next()  # 'if'
        cond = self.expr_entry(line)
        if not self.at_kw("then"):
            raise SyntaxErr(self.peek()[2])
        self.next()                          # 'then'
        then_b = self.expr_entry(line)
        if not self.at_kw("else"):
            raise SyntaxErr(self.peek()[2])
        self.next()                          # 'else'
        else_b = self.expr_entry(line)       # grabs everything it can (nested ifs included)
        return IfThenElse(cond, then_b, else_b), line

    def or_expr(self, line):
        left = self.and_expr(line)
        while self.at_kw("or"):
            self.next()
            right = self._rhs_or_and(line)
            left = AndOr("or", left, right)
        return left

    def and_expr(self, line):
        left = self.not_expr(line)
        while self.at_kw("and"):
            self.next()
            right = self._rhs_or_and(line)
            left = AndOr("and", left, right)
        return left

    def _rhs_or_and(self, line):
        """RHS of and/or may itself begin with `if`."""
        if self.at_kw("if"):
            return self.parse_if()[0]
        return self.or_expr(line)

    def not_expr(self, line):
        """Operand of `not` is comparison-level BUT chained `not not X` must work, so
        after consuming a `not` we re-enter THIS method for the operand (which may be
        another `not`, or fall through to cmp)."""
        if self.at_kw("not"):
            self.next()
            operand = self.not_expr(line)     # recursion allows nested `not`; otherwise cmp path inside
            return NotExpr(operand)
        return self.cmp_expr(line)

    def not_or_cmp(self, line):
        """Kept for compatibility; same semantics as not_expr now."""
        return self.not_expr(line)

    def cmp_expr(self, line):
        left = self.add_expr(line)
        k, v, l = self.peek()
        if k == "op" and v in CMP_OPS:
            self.next()
            right = self.add_expr(line)       # NO chaining (`a < b < c` rejected below)
            k2, v2, l2 = self.peek()
            if k2 == "op" and v2 in CMP_OPS:
                raise SyntaxErr(l2)
            return BinOp(v, left, right)
        return left

    def add_expr(self, line):
        left = self.mul_expr(line)
        while True:
            k, v, l = self.peek()
            if k == "op" and v in ("+", "-"):
                op = self.next()[1]
                right = self.mul_expr(line)
                left = BinOp(op, left, right)
            else:
                return left

    def mul_expr(self, line):
        left = self.unary_expr(line)
        while True:
            k, v, l = self.peek()
            if k == "op" and v in ("*", "/", "%"):
                op = self.next()[1]
                right = self.unary_expr(line)
                left = BinOp(op, left, right)
            else:
                return left

    def unary_expr(self, line):
        """Unary minus binds looser than ^ (so -2^2 == -(2^2)) but tighter than *."""
        if self.at_op("-"):
            self.next()
            operand = self.pow_no_leading_neg(line)   # full power tree for the operand of '-'
            return UnaryNeg(operand)
        return self.pow_expr(line)

    def pow_expr(self, line):
        """power := atom ['^' exponent] with right-associative chains."""
        base = self.atom(line)
        if not self.at_op("^"):
            return base
        return self.pow_from_atom(base)       # consumes '^' and builds the a^(b^c) shape

    def pow_no_leading_neg(self, line):
        """Operand of an already-consumed unary '-': same right-associative power tree
        as pow_expr (-2^3 == -(2^3))."""
        return self.pow_from_atom(self.atom(line))

    def pow_from_atom(self, base):
        """Right-associative ^ chain on top of `base` (an atom already parsed by caller).

            a ^ b ^ c  ->  BinOp(^, a, BinOp(^, b, c))       # 2^3^2 == 512

        Each '^' level may carry its own leading '-' sign for the exponent
        (2^-3, 2^-x). Deeper chains nest into the CURRENT exponent subtree."""
        node = base
        while self.at_op("^"):
            self.next()                       # consume this '^'
            neg = False
            cur_k, cur_v, _ = self.peek()
            if cur_k == "op" and cur_v == "-":
                nxt = self.toks[self.i + 1] if self.i + 1 < len(self.toks) else ("eof", "", None)
                if nxt[0] in ("num", "name") or (nxt[0] == "op" and nxt[1] in ("(", "-")):
                    self.next()               # exponent's leading '-'
                    neg = True
            sub_atom = self.atom(None)        # first atom of this exponent level
            if self.at_op("^"):
                # remaining chain belongs INSIDE this exponent => recurse; the recursion
                # consumes the next '^' and builds a full subtree rooted at sub_atom.
                right_child = self.pow_from_atom(sub_atom)
            else:
                right_child = sub_atom
            node = BinOp("^", node, UnaryNeg(right_child) if neg else right_child)
        return node

    def exp_position(self, line):
        """Deprecated compatibility alias (old call sites)."""
        return self.pow_from_atom(self.atom(line))

    def atom(self, line):
        k, v, l = self.peek()
        if k == "eof":
            raise SyntaxErr(l)
        if k == "num":
            tok = self.next()
            txt = tok[1]
            if "." in txt:
                whole, frac = txt.split(".", 1)
                num_i = int(whole + frac)     # exact decimal -> fraction (no float rounding)
                den = 10 ** len(frac)
                g = gcd(num_i, den) or 1
                return Num(Fraction(num_i // g, den // g))
            return Num(Fraction(int(txt)))
        if k == "op" and v == "(":
            self.next()
            inner = self.expr_entry(l)        # newlines are ignored inside (lexer depth tracking)
            self.expect_op(")")
            return inner
        if k == "name":
            name_tok = self.next()
            if self.at_op("("):               # call: args evaluated left-to-right at runtime
                args = []
                self.next()                   # '('
                if not self.at_op(")"):
                    while True:
                        a = self.expr_entry(name_tok[2])   # argument may be any expression incl. `if`
                        args.append(a)
                        if self.at_op(","):
                            self.next()
                            continue
                        break
                self.expect_op(")")
                return Call(name_tok[1], args, name_tok[2])
            return Name(name_tok[1], name_tok[2])
        raise SyntaxErr(l)


# ----------------------------------------------------------------- evaluator

def fmt_fraction(f: Fraction) -> str:
    if f.denominator == 1:
        return str(f.numerator)
    n, d = f.numerator, f.denominator
    sign = "-" if n < 0 else ""
    return f"{sign}{abs(n)}/{d}"


MAX_CALL_DEPTH = 200


class Interp:
    """Evaluates ASTs. Variables and functions live in separate namespaces."""

    def __init__(self):
        self.globals = {}       # variable name -> Fraction (global scope)
        self.funcs = {}         # function name -> (params, body); user fn shadows builtin
        self._frames = []       # stack of param dicts; innermost last

    # -- main entry ----------------------------------------------------------
    def run_program(self, instrs):
        out_lines = []
        for stmt in instrs:
            kind = stmt[0]
            try:
                if kind == "let":
                    _, name, expr, _ln = stmt
                    self.globals[name] = self.ev(expr)       # create or overwrite
                elif kind == "assign":
                    _, name, expr, _ln = stmt
                    if name not in self.globals:
                        raise LangError("NameError")         # must already exist
                    self.globals[name] = self.ev(expr)
                elif kind == "print":
                    out_lines.append(fmt_fraction(self.ev(stmt[1])))
                elif kind == "fn":
                    _, name, params, body, _ln = stmt        # declared at execution time; redefinition replaces
                    self.funcs[name] = (params, body)
                else:  # bare expression: evaluate and discard the result
                    self.ev(stmt[1])
            except LangError as e:
                out_lines.append(f"Error: {e.kind} (line {stmt[-1]})")
                return out_lines
        return out_lines

    def ev(self, node):
        frame = self._frames[-1] if self._frames else None
        t = type(node)
        if t is Num:
            return node.value
        if t is Name:
            if frame is not None and node.name in frame:     # params shadow globals
                return frame[node.name]
            try:
                return self.globals[node.name]
            except KeyError:
                raise LangError("NameError") from None
        if t is UnaryNeg:
            return -self.ev(node.operand)
        if t is NotExpr:
            v = self.ev(node.operand)
            return Fraction(0 if v != 0 else 1)
        if t is AndOr:
            lv = self.ev(node.left)                          # always evaluated first
            ltruth = lv != 0
            if node.op == "and":
                if not ltruth:
                    return Fraction(0)                       # lazy right side skipped
                rv = self.ev(node.right)
                return Fraction(1 if rv != 0 else 0)
            else:  # or
                if ltruth:
                    return Fraction(1)                       # lazy right side skipped
                rv = self.ev(node.right)
                return Fraction(1 if rv != 0 else 0)
        if t is IfThenElse:
            c = self.ev(node.cond)
            branch = node.then if c != 0 else node.els       # only the taken branch evaluates
            return self.ev(branch)
        if t is Call:
            args = [self.ev(a) for a in node.args]           # left to right, then call
            return self.call_fn(node.callee_name, args, len(self._frames))
        if t is BinOp:
            op = node.op
            if op == "^":
                base = self.ev(node.left)
                e_raw = self.ev(node.right)                  # exponent computed first (no special case needed)
                if e_raw.denominator != 1:
                    raise LangError("TypeError")             # integer exponent only
                e = int(e_raw)
                if abs(e) > 1000:
                    raise LangError("ValueError")            # |exponent| <= 1000
                try:
                    return base ** e                         # Fraction supports negative exponents exactly (2^-3 == 1/8)
                except ZeroDivisionError:
                    raise LangError("ZeroDivisionError") from None
            left = self.ev(node.left)
            right = self.ev(node.right)
            if op == "+":
                return left + right
            if op == "-":
                return left - right
            if op == "*":
                return left * right
            if op == "/":
                if right == 0:
                    raise LangError("ZeroDivisionError")
                return left / right                          # Fraction division stays exact
            if op == "%":
                if left.denominator != 1 or right.denominator != 1:
                    raise LangError("TypeError")             # % for integers only
                li, ri = int(left), int(right)
                if ri == 0:
                    raise LangError("ZeroDivisionError")
                return Fraction(li % ri)                     # Python semantics: sign of the divisor (-7 % 3 == 2)
            res = {
                "==": left == right, "!=": left != right,
                "<": left < right, "<=": left <= right,
                ">": left > right, ">=": left >= right,
            }[op]
            return Fraction(1 if res else 0)
        raise AssertionError(type(node))

    def call_fn(self, name, args, current_frames):
        fn = self.funcs.get(name)
        if fn is not None:                                   # user function wins over builtin
            params, body = fn
            if len(args) != len(params):
                raise LangError("TypeError")                 # wrong number of arguments
            depth_now = len(self._frames) + 1
            if current_frames >= MAX_CALL_DEPTH or depth_now > MAX_CALL_DEPTH:
                raise LangError("RecursionError")
            self._frames.append(dict(zip(params, args)))     # params shadow globals at call time? NO: body sees CALL-TIME globals -> globals dict read lazily below; frames only add params
            try:
                return self.ev(body)
            finally:
                self._frames.pop()
        if name == "abs":
            if len(args) != 1:
                raise LangError("TypeError")
            x = args[0]
            return -x if x < 0 else x
        if name in ("min", "max"):
            if not args:
                raise LangError("TypeError")                 # at least one argument required
            best = args[0]
            for v in args[1:]:
                if (name == "min" and v < best) or (name == "max" and v > best):
                    best = v
            return best
        raise LangError("NameError")                         # unknown function


# --------------------------------------------------------------------- runner

def run(source: str) -> list[str]:
    """Parse + execute; returns the program's output lines."""
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 50000))   # depth-200 user recursion needs Python frames headroom too
    try:
        tokens = lex(source)
        instrs = Parser(tokens).parse_program()
    except SyntaxErr as e:
        return [f"Error: SyntaxError (line {e.line})"]

    interp = Interp()
    return interp.run_program(instrs)


# --------------------------------------------------------------------------- CLI

def main(argv):
    if len(argv) < 2:
        print("usage: python3 calc.py file.calc", file=sys.stderr)
        return 1
    with open(argv[1], encoding="utf-8") as f:
        source = f.read()
    for out_line in run(source):
        print(out_line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))