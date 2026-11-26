from __future__ import annotations

import sys
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

KEYWORDS = frozenset({"let", "print", "fn", "if", "then", "else", "and", "or", "not"})
CMP_OPS = frozenset({"==", "!=", "<", "<=", ">", ">="})
MAX_CALL_DEPTH = 200
MAX_EXP = 1000


class _CalcSyntaxError(Exception):
    def __init__(self, line: int) -> None:
        super().__init__(f"SyntaxError (line {line})")
        self.line = line


class _CalcRuntimeError(Exception):
    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


@dataclass(slots=True)
class _Token:
    kind: str
    value: str
    line: int


def _tokenize(source: str) -> list[_Token]:
    text = source.replace("\r\n", "\n")
    tokens: list[_Token] = []
    n = len(text)
    i = 0
    line = 1
    paren_depth = 0

    while i < n:
        ch = text[i]
        if ch == " " or ch == "\t":
            i += 1
            continue
        if ch == "#":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "\n":
            if paren_depth == 0:
                tokens.append(_Token("NEWLINE", "\n", line))
            line += 1
            i += 1
            continue
        if "0" <= ch <= "9":
            start = i
            while i < n and "0" <= text[i] <= "9":
                i += 1
            if i < n and text[i] == ".":
                if i + 1 < n and "0" <= text[i + 1] <= "9":
                    i += 1
                    while i < n and "0" <= text[i] <= "9":
                        i += 1
                else:
                    raise _CalcSyntaxError(line)
            tokens.append(_Token("NUMBER", text[start:i], line))
            continue
        if ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ch == "_":
            start = i
            while i < n and (
                ("a" <= text[i] <= "z")
                or ("A" <= text[i] <= "Z")
                or ("0" <= text[i] <= "9")
                or text[i] == "_"
            ):
                i += 1
            word = text[start:i]
            kind = word if word in KEYWORDS else "IDENT"
            tokens.append(_Token(kind, word, line))
            continue

        two = text[i : i + 2]
        if two in ("==", "!=", "<=", ">="):
            tokens.append(_Token(two, two, line))
            i += 2
            continue

        if ch in ("=", "<", ">", "+", "-", "*", "/", "%", "^", ",", ";"):
            tokens.append(_Token(ch, ch, line))
            i += 1
            continue
        if ch == "(":
            paren_depth += 1
            tokens.append(_Token("(", "(", line))
            i += 1
            continue
        if ch == ")":
            if paren_depth > 0:
                paren_depth -= 1
            tokens.append(_Token(")", ")", line))
            i += 1
            continue

        raise _CalcSyntaxError(line)

    lines_list = text.splitlines()
    eof_line = len(lines_list) if lines_list else 1
    tokens.append(_Token("EOF", "", eof_line))
    return tokens


# --- AST Nodes ---


@dataclass(slots=True)
class _Num:
    val: Fraction


@dataclass(slots=True)
class _Var:
    name: str


@dataclass(slots=True)
class _Unary:
    op: str
    expr: Any


@dataclass(slots=True)
class _BinOp:
    op: str
    left: Any
    right: Any


@dataclass(slots=True)
class _IfExpr:
    cond: Any
    then_branch: Any
    else_branch: Any


@dataclass(slots=True)
class _Call:
    name: str
    args: list[Any]


@dataclass(slots=True)
class _LetStmt:
    line: int
    name: str
    expr: Any


@dataclass(slots=True)
class _AssignStmt:
    line: int
    name: str
    expr: Any


@dataclass(slots=True)
class _PrintStmt:
    line: int
    expr: Any


@dataclass(slots=True)
class _FnStmt:
    line: int
    name: str
    params: list[str]
    body: Any


@dataclass(slots=True)
class _ExprStmt:
    line: int
    expr: Any


class _Parser:
    def __init__(self, tokens: list[_Token]) -> None:
        self.tokens = tokens
        self.pos = 0

    def cur(self) -> _Token:
        return self.tokens[self.pos]

    def peek(self, offset: int = 1) -> _Token:
        idx = self.pos + offset
        if idx < len(self.tokens):
            return self.tokens[idx]
        return self.tokens[-1]

    def advance(self) -> _Token:
        tok = self.tokens[self.pos]
        if self.pos + 1 < len(self.tokens):
            self.pos += 1
        return tok

    def expect(self, kind: str) -> _Token:
        tok = self.cur()
        if tok.kind != kind:
            raise _CalcSyntaxError(tok.line)
        return self.advance()

    def parse_program(self) -> list[Any]:
        stmts: list[Any] = []
        while self.cur().kind != "EOF":
            while self.cur().kind in ("NEWLINE", ";"):
                self.advance()
            if self.cur().kind == "EOF":
                break
            stmts.append(self.parse_stmt())
            tok = self.cur()
            if tok.kind in ("NEWLINE", ";"):
                self.advance()
            elif tok.kind != "EOF":
                raise _CalcSyntaxError(tok.line)
        return stmts

    def parse_stmt(self) -> Any:
        tok = self.cur()
        start_line = tok.line

        if tok.kind == "let":
            self.advance()
            name_tok = self.expect("IDENT")
            self.expect("=")
            expr = self.parse_expr()
            return _LetStmt(start_line, name_tok.value, expr)

        if tok.kind == "print":
            self.advance()
            expr = self.parse_expr()
            return _PrintStmt(start_line, expr)

        if tok.kind == "fn":
            self.advance()
            name_tok = self.expect("IDENT")
            self.expect("(")
            params: list[str] = []
            seen: set[str] = set()
            if self.cur().kind != ")":
                while True:
                    p_tok = self.expect("IDENT")
                    if p_tok.value in seen:
                        raise _CalcSyntaxError(p_tok.line)
                    seen.add(p_tok.value)
                    params.append(p_tok.value)
                    if self.cur().kind == ",":
                        self.advance()
                    else:
                        break
            self.expect(")")
            self.expect("=")
            body = self.parse_expr()
            return _FnStmt(start_line, name_tok.value, params, body)

        if tok.kind == "IDENT" and self.peek().kind == "=":
            name_tok = self.advance()
            self.advance()  # '='
            expr = self.parse_expr()
            return _AssignStmt(start_line, name_tok.value, expr)

        expr = self.parse_expr()
        return _ExprStmt(start_line, expr)

    def parse_expr(self) -> Any:
        if self.cur().kind == "if":
            self.advance()
            cond = self.parse_expr()
            self.expect("then")
            then_branch = self.parse_expr()
            self.expect("else")
            else_branch = self.parse_expr()
            return _IfExpr(cond, then_branch, else_branch)
        return self.parse_or()

    def parse_or(self) -> Any:
        node = self.parse_and()
        while self.cur().kind == "or":
            self.advance()
            right = self.parse_and()
            node = _BinOp("or", node, right)
        return node

    def parse_and(self) -> Any:
        node = self.parse_not()
        while self.cur().kind == "and":
            self.advance()
            right = self.parse_not()
            node = _BinOp("and", node, right)
        return node

    def parse_not(self) -> Any:
        if self.cur().kind == "not":
            self.advance()
            return _Unary("not", self.parse_not())
        return self.parse_cmp()

    def parse_cmp(self) -> Any:
        left = self.parse_add()
        if self.cur().kind in CMP_OPS:
            op = self.advance().kind
            right = self.parse_add()
            if self.cur().kind in CMP_OPS:
                raise _CalcSyntaxError(self.cur().line)
            return _BinOp(op, left, right)
        return left

    def parse_add(self) -> Any:
        node = self.parse_mul()
        while self.cur().kind in ("+", "-"):
            op = self.advance().kind
            right = self.parse_mul()
            node = _BinOp(op, node, right)
        return node

    def parse_mul(self) -> Any:
        node = self.parse_unary()
        while self.cur().kind in ("*", "/", "%"):
            op = self.advance().kind
            right = self.parse_unary()
            node = _BinOp(op, node, right)
        return node

    def parse_unary(self) -> Any:
        if self.cur().kind == "-":
            self.advance()
            return _Unary("-", self.parse_unary())
        return self.parse_pow()

    def parse_pow(self) -> Any:
        base = self.parse_primary()
        if self.cur().kind == "^":
            self.advance()
            exp = self.parse_unary()
            return _BinOp("^", base, exp)
        return base

    def parse_primary(self) -> Any:
        tok = self.cur()
        if tok.kind == "NUMBER":
            self.advance()
            return _Num(Fraction(tok.value))
        if tok.kind == "(":
            self.advance()
            expr = self.parse_expr()
            self.expect(")")
            return expr
        if tok.kind == "IDENT":
            self.advance()
            if self.cur().kind == "(":
                self.advance()
                args: list[Any] = []
                if self.cur().kind != ")":
                    while True:
                        args.append(self.parse_expr())
                        if self.cur().kind == ",":
                            self.advance()
                        else:
                            break
                self.expect(")")
                return _Call(tok.value, args)
            return _Var(tok.value)
        raise _CalcSyntaxError(tok.line)


# --- Custom Bytecode Compiler & Iterative Stack VM (zero Python call recursion!) ---


def _emit_expr(node: Any, code: list[tuple[Any, ...]]) -> None:
    if isinstance(node, _Num):
        code.append(("CONST", node.val))
    elif isinstance(node, _Var):
        code.append(("LOAD", node.name))
    elif isinstance(node, _Unary):
        _emit_expr(node.expr, code)
        if node.op == "-":
            code.append(("NEG",))
        else:
            code.append(("NOT",))
    elif isinstance(node, _BinOp):
        if node.op == "or":
            _emit_expr(node.left, code)
            jmp_idx = len(code)
            code.append(("JMP_IF_TRUE_1", 0))
            _emit_expr(node.right, code)
            code.append(("TO_BOOL",))
            code[jmp_idx] = ("JMP_IF_TRUE_1", len(code))
        elif node.op == "and":
            _emit_expr(node.left, code)
            jmp_idx = len(code)
            code.append(("JMP_IF_FALSE_0", 0))
            _emit_expr(node.right, code)
            code.append(("TO_BOOL",))
            code[jmp_idx] = ("JMP_IF_FALSE_0", len(code))
        else:
            _emit_expr(node.left, code)
            _emit_expr(node.right, code)
            code.append(("BINOP", node.op))
    elif isinstance(node, _IfExpr):
        _emit_expr(node.cond, code)
        jmp_else = len(code)
        code.append(("JMP_IF_FALSE", 0))
        _emit_expr(node.then_branch, code)
        jmp_end = len(code)
        code.append(("JMP", 0))
        code[jmp_else] = ("JMP_IF_FALSE", len(code))
        _emit_expr(node.else_branch, code)
        code[jmp_end] = ("JMP", len(code))
    elif isinstance(node, _Call):
        for arg in node.args:
            _emit_expr(arg, code)
        code.append(("CALL", node.name, len(node.args)))
    else:
        raise RuntimeError(f"Unknown AST node: {node!r}")


def _compile_expr(node: Any) -> list[tuple[Any, ...]]:
    code: list[tuple[Any, ...]] = []
    _emit_expr(node, code)
    code.append(("RET",))
    return code


@dataclass(slots=True)
class _UserFunc:
    params: list[str]
    code: list[tuple[Any, ...]]


_ZERO = Fraction(0)
_ONE = Fraction(1)


def _eval_code(
    entry_code: list[tuple[Any, ...]],
    globals_env: dict[str, Fraction],
    functions: dict[str, _UserFunc],
) -> Fraction:
    # Frame: [code, ip, locals_dict]
    frames: list[list[Any]] = [[entry_code, 0, None]]
    stack: list[Fraction] = []

    while True:
        frame = frames[-1]
        code = frame[0]
        ip = frame[1]
        instr = code[ip]
        frame[1] = ip + 1
        op = instr[0]

        if op == "CONST":
            stack.append(instr[1])
        elif op == "LOAD":
            name = instr[1]
            loc = frame[2]
            if loc is not None and name in loc:
                stack.append(loc[name])
            elif name in globals_env:
                stack.append(globals_env[name])
            else:
                raise _CalcRuntimeError("NameError")
        elif op == "NEG":
            stack[-1] = -stack[-1]
        elif op == "NOT":
            stack[-1] = _ONE if stack[-1] == 0 else _ZERO
        elif op == "TO_BOOL":
            stack[-1] = _ONE if stack[-1] != 0 else _ZERO
        elif op == "JMP":
            frame[1] = instr[1]
        elif op == "JMP_IF_FALSE":
            if stack.pop() == 0:
                frame[1] = instr[1]
        elif op == "JMP_IF_TRUE_1":
            if stack.pop() != 0:
                stack.append(_ONE)
                frame[1] = instr[1]
        elif op == "JMP_IF_FALSE_0":
            if stack.pop() == 0:
                stack.append(_ZERO)
                frame[1] = instr[1]
        elif op == "BINOP":
            b = stack.pop()
            a = stack.pop()
            bop = instr[1]
            if bop == "+":
                stack.append(a + b)
            elif bop == "-":
                stack.append(a - b)
            elif bop == "*":
                stack.append(a * b)
            elif bop == "/":
                if b == 0:
                    raise _CalcRuntimeError("ZeroDivisionError")
                stack.append(a / b)
            elif bop == "%":
                if a.denominator != 1 or b.denominator != 1:
                    raise _CalcRuntimeError("TypeError")
                if b == 0:
                    raise _CalcRuntimeError("ZeroDivisionError")
                stack.append(Fraction(a.numerator % b.numerator))
            elif bop == "^":
                if b.denominator != 1:
                    raise _CalcRuntimeError("TypeError")
                exp = b.numerator
                if exp > MAX_EXP or exp < -MAX_EXP:
                    raise _CalcRuntimeError("ValueError")
                if a == 0 and exp < 0:
                    raise _CalcRuntimeError("ZeroDivisionError")
                stack.append(a**exp)
            elif bop == "==":
                stack.append(_ONE if a == b else _ZERO)
            elif bop == "!=":
                stack.append(_ONE if a != b else _ZERO)
            elif bop == "<":
                stack.append(_ONE if a < b else _ZERO)
            elif bop == "<=":
                stack.append(_ONE if a <= b else _ZERO)
            elif bop == ">":
                stack.append(_ONE if a > b else _ZERO)
            elif bop == ">=":
                stack.append(_ONE if a >= b else _ZERO)
        elif op == "CALL":
            fn_name = instr[1]
            argc = instr[2]
            if argc > 0:
                args = stack[-argc:]
                del stack[-argc:]
            else:
                args = []

            user_fn = functions.get(fn_name)
            if user_fn is not None:
                if len(args) != len(user_fn.params):
                    raise _CalcRuntimeError("TypeError")
                # len(frames) - 1 is current user call depth; entering this call makes it len(frames)
                if len(frames) > MAX_CALL_DEPTH:
                    raise _CalcRuntimeError("RecursionError")
                loc = dict(zip(user_fn.params, args))
                frames.append([user_fn.code, 0, loc])
            elif fn_name == "abs":
                if argc != 1:
                    raise _CalcRuntimeError("TypeError")
                stack.append(abs(args[0]))
            elif fn_name == "min":
                if argc < 1:
                    raise _CalcRuntimeError("TypeError")
                stack.append(min(args))
            elif fn_name == "max":
                if argc < 1:
                    raise _CalcRuntimeError("TypeError")
                stack.append(max(args))
            else:
                raise _CalcRuntimeError("NameError")
        elif op == "RET":
            res = stack.pop()
            frames.pop()
            if not frames:
                return res
            stack.append(res)


def _format_fraction(val: Fraction) -> str:
    if val.denominator == 1:
        return str(val.numerator)
    return f"{val.numerator}/{val.denominator}"


def run(source: str) -> list[str]:
    try:
        tokens = _tokenize(source)
        stmts = _Parser(tokens).parse_program()
    except _CalcSyntaxError as exc:
        return [f"Error: SyntaxError (line {exc.line})"]

    globals_env: dict[str, Fraction] = {}
    functions: dict[str, _UserFunc] = {}
    output: list[str] = []

    for stmt in stmts:
        try:
            if isinstance(stmt, _LetStmt):
                val = _eval_code(_compile_expr(stmt.expr), globals_env, functions)
                globals_env[stmt.name] = val
            elif isinstance(stmt, _AssignStmt):
                val = _eval_code(_compile_expr(stmt.expr), globals_env, functions)
                if stmt.name not in globals_env:
                    raise _CalcRuntimeError("NameError")
                globals_env[stmt.name] = val
            elif isinstance(stmt, _PrintStmt):
                val = _eval_code(_compile_expr(stmt.expr), globals_env, functions)
                output.append(_format_fraction(val))
            elif isinstance(stmt, _FnStmt):
                functions[stmt.name] = _UserFunc(
                    stmt.params, _compile_expr(stmt.body)
                )
            elif isinstance(stmt, _ExprStmt):
                _eval_code(_compile_expr(stmt.expr), globals_env, functions)
        except _CalcRuntimeError as exc:
            output.append(f"Error: {exc.kind} (line {stmt.line})")
            break

    return output


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage: python3 calc.py file.calc", file=sys.stderr)
        return 1
    with open(argv[1], "r", encoding="utf-8") as f:
        source = f.read()
    for line in run(source):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
