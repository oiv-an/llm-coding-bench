import sys
from fractions import Fraction

KEYWORDS = {'let', 'print', 'fn', 'if', 'then', 'else', 'and', 'or', 'not'}

TT_NUM = 'NUM'
TT_NAME = 'NAME'
TT_OP = 'OP'
TT_LPAREN = '('
TT_RPAREN = ')'
TT_COMMA = ','
TT_ASSIGN = '='
TT_SEMI = ';'
TT_EOF = 'EOF'


class CalcError(Exception):
    def __init__(self, kind, line):
        self.kind = kind
        self.line = line
        super().__init__(kind)


def tokenize(source):
    tokens = []
    i = 0
    line = 1
    n = len(source)
    while i < n:
        c = source[i]
        if c == '\n':
            line += 1
            i += 1
        elif c in ' \t\r':
            i += 1
        elif c == '#':
            while i < n and source[i] != '\n':
                i += 1
        elif c.isdigit():
            j = i
            while j < n and source[j].isdigit():
                j += 1
            if j < n and source[j] == '.':
                if j + 1 < n and source[j + 1].isdigit():
                    j += 1
                    while j < n and source[j].isdigit():
                        j += 1
                else:
                    raise CalcError('SyntaxError', line)
            num = source[i:j]
            if '.' in num:
                whole, frac = num.split('.')
                tokens.append((TT_NUM, Fraction(int(whole) * (10 ** len(frac)) + int(frac), 10 ** len(frac)), line))
            else:
                tokens.append((TT_NUM, Fraction(int(num)), line))
            i = j
        elif c.isalpha() or c == '_':
            j = i
            while j < n and (source[j].isalnum() or source[j] == '_'):
                j += 1
            tokens.append((TT_NAME, source[i:j], line))
            i = j
        elif c == '(':
            tokens.append((TT_LPAREN, c, line))
            i += 1
        elif c == ')':
            tokens.append((TT_RPAREN, c, line))
            i += 1
        elif c == ',':
            tokens.append((TT_COMMA, c, line))
            i += 1
        elif c == ';':
            tokens.append((TT_SEMI, c, line))
            i += 1
        elif c == '=':
            if i + 1 < n and source[i + 1] == '=':
                tokens.append((TT_OP, '==', line))
                i += 2
            else:
                tokens.append((TT_ASSIGN, '=', line))
                i += 1
        elif c == '!':
            if i + 1 < n and source[i + 1] == '=':
                tokens.append((TT_OP, '!=', line))
                i += 2
            else:
                raise CalcError('SyntaxError', line)
        elif c == '<':
            if i + 1 < n and source[i + 1] == '=':
                tokens.append((TT_OP, '<=', line))
                i += 2
            else:
                tokens.append((TT_OP, '<', line))
                i += 1
        elif c == '>':
            if i + 1 < n and source[i + 1] == '=':
                tokens.append((TT_OP, '>=', line))
                i += 2
            else:
                tokens.append((TT_OP, '>', line))
                i += 1
        elif c in '+-*/%^':
            tokens.append((TT_OP, c, line))
            i += 1
        else:
            raise CalcError('SyntaxError', line)
    tokens.append((TT_EOF, None, line))
    return tokens


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos]

    def advance(self):
        t = self.tokens[self.pos]
        self.pos += 1
        return t

    def expect(self, kind, value=None):
        t = self.peek()
        if t[0] != kind or (value is not None and t[1] != value):
            raise CalcError('SyntaxError', t[2])
        return self.advance()

    def parse_program(self):
        stmts = []
        while self.peek()[0] != TT_EOF:
            stmts.append(self.parse_stmt())
            while self.peek()[0] == TT_SEMI:
                self.advance()
        return stmts

    def parse_stmt(self):
        t = self.peek()
        if t[0] == TT_NAME and t[1] == 'let':
            self.advance()
            name = self.expect(TT_NAME)[1]
            if name in KEYWORDS:
                raise CalcError('SyntaxError', t[2])
            self.expect(TT_ASSIGN)
            expr = self.parse_expr()
            return ('let', name, expr, t[2])
        if t[0] == TT_NAME and t[1] == 'print':
            self.advance()
            expr = self.parse_expr()
            return ('print', expr, t[2])
        if t[0] == TT_NAME and t[1] == 'fn':
            self.advance()
            name = self.expect(TT_NAME)[1]
            if name in KEYWORDS:
                raise CalcError('SyntaxError', t[2])
            self.expect(TT_LPAREN)
            params = []
            if self.peek()[0] != TT_RPAREN:
                while True:
                    p = self.expect(TT_NAME)[1]
                    if p in KEYWORDS:
                        raise CalcError('SyntaxError', t[2])
                    if p in params:
                        raise CalcError('SyntaxError', t[2])
                    params.append(p)
                    if self.peek()[0] == TT_COMMA:
                        self.advance()
                    else:
                        break
            self.expect(TT_RPAREN)
            self.expect(TT_ASSIGN)
            body = self.parse_expr()
            return ('fn', name, params, body, t[2])
        if t[0] == TT_NAME and self.tokens[self.pos + 1][0] == TT_ASSIGN:
            name = self.advance()[1]
            if name in KEYWORDS:
                raise CalcError('SyntaxError', t[2])
            self.advance()
            expr = self.parse_expr()
            return ('assign', name, expr, t[2])
        expr = self.parse_expr()
        return ('expr', expr, t[2])

    def parse_expr(self):
        if self.peek() == (TT_NAME, 'if', self.peek()[2]):
            return self.parse_if()
        return self.parse_or()

    def parse_if(self):
        line = self.advance()[2]
        cond = self.parse_expr()
        self.expect(TT_NAME, 'then')
        a = self.parse_expr()
        self.expect(TT_NAME, 'else')
        b = self.parse_expr()
        return ('if', cond, a, b, line)

    def parse_or(self):
        left = self.parse_and()
        while self.peek() == (TT_NAME, 'or', self.peek()[2]):
            line = self.advance()[2]
            right = self.parse_and()
            left = ('or', left, right, line)
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.peek() == (TT_NAME, 'and', self.peek()[2]):
            line = self.advance()[2]
            right = self.parse_not()
            left = ('and', left, right, line)
        return left

    def parse_not(self):
        if self.peek() == (TT_NAME, 'not', self.peek()[2]):
            line = self.advance()[2]
            operand = self.parse_not()
            return ('not', operand, line)
        return self.parse_cmp()

    def parse_cmp(self):
        left = self.parse_add()
        t = self.peek()
        if t[0] == TT_OP and t[1] in ('==', '!=', '<', '<=', '>', '>='):
            op = self.advance()[1]
            right = self.parse_add()
            t2 = self.peek()
            if t2[0] == TT_OP and t2[1] in ('==', '!=', '<', '<=', '>', '>='):
                raise CalcError('SyntaxError', t2[2])
            return ('cmp', op, left, right, t[2])
        return left

    def parse_add(self):
        left = self.parse_mul()
        while self.peek()[0] == TT_OP and self.peek()[1] in ('+', '-'):
            op = self.advance()[1]
            right = self.parse_mul()
            left = ('binop', op, left, right)
        return left

    def parse_mul(self):
        left = self.parse_unary()
        while self.peek()[0] == TT_OP and self.peek()[1] in ('*', '/', '%'):
            op = self.advance()[1]
            right = self.parse_unary()
            left = ('binop', op, left, right)
        return left

    def parse_unary(self):
        if self.peek()[0] == TT_OP and self.peek()[1] == '-':
            line = self.advance()[2]
            operand = self.parse_unary()
            return ('neg', operand, line)
        return self.parse_pow()

    def parse_pow(self):
        base = self.parse_primary()
        if self.peek()[0] == TT_OP and self.peek()[1] == '^':
            self.advance()
            exp = self.parse_unary()
            return ('pow', base, exp)
        return base

    def parse_primary(self):
        t = self.peek()
        if t[0] == TT_NUM:
            self.advance()
            return ('num', t[1], t[2])
        if t[0] == TT_NAME and t[1] == 'if':
            return self.parse_if()
        if t[0] == TT_NAME:
            name = self.advance()[1]
            if name in KEYWORDS:
                raise CalcError('SyntaxError', t[2])
            if self.peek()[0] == TT_LPAREN:
                self.advance()
                args = []
                if self.peek()[0] != TT_RPAREN:
                    while True:
                        args.append(self.parse_expr())
                        if self.peek()[0] == TT_COMMA:
                            self.advance()
                        else:
                            break
                self.expect(TT_RPAREN)
                return ('call', name, args, t[2])
            return ('var', name, t[2])
        if t[0] == TT_LPAREN:
            self.advance()
            expr = self.parse_expr()
            self.expect(TT_RPAREN)
            return expr
        raise CalcError('SyntaxError', t[2])


class Interpreter:
    def __init__(self):
        self.vars = {}
        self.funcs = {}
        self.builtins = {'abs', 'min', 'max'}
        self.depth = 0
        self.max_depth = 200
        self.output = []

    def truth(self, v):
        return v != 0

    def eval(self, node, local=None):
        kind = node[0]
        if kind == 'num':
            return node[1]
        if kind == 'var':
            name = node[1]
            if local is not None and name in local:
                return local[name]
            if name in self.vars:
                return self.vars[name]
            raise CalcError('NameError', node[2])
        if kind == 'neg':
            return -self.eval(node[1], local)
        if kind == 'binop':
            op = node[1]
            if op == '+':
                return self.eval(node[2], local) + self.eval(node[3], local)
            if op == '-':
                return self.eval(node[2], local) - self.eval(node[3], local)
            if op == '*':
                return self.eval(node[2], local) * self.eval(node[3], local)
            if op == '/':
                b = self.eval(node[3], local)
                if b == 0:
                    raise CalcError('ZeroDivisionError', node[2][2] if isinstance(node[2], tuple) else 1)
                return self.eval(node[2], local) / b
            if op == '%':
                a = self.eval(node[2], local)
                b = self.eval(node[3], local)
                if b == 0:
                    raise CalcError('ZeroDivisionError', node[2][2] if isinstance(node[2], tuple) else 1)
                if a.denominator != 1 or b.denominator != 1:
                    raise CalcError('TypeError', node[2][2] if isinstance(node[2], tuple) else 1)
                return Fraction(a.numerator % b.numerator)
        if kind == 'pow':
            base = self.eval(node[1], local)
            exp = self.eval(node[2], local)
            if exp.denominator != 1:
                raise CalcError('TypeError', node[1][2] if isinstance(node[1], tuple) else 1)
            e = exp.numerator
            if abs(e) > 1000:
                raise CalcError('ValueError', node[1][2] if isinstance(node[1], tuple) else 1)
            if base == 0 and e < 0:
                raise CalcError('ZeroDivisionError', node[1][2] if isinstance(node[1], tuple) else 1)
            return base ** e
        if kind == 'cmp':
            op = node[1]
            a = self.eval(node[2], local)
            b = self.eval(node[3], local)
            if op == '==':
                return Fraction(1 if a == b else 0)
            if op == '!=':
                return Fraction(1 if a != b else 0)
            if op == '<':
                return Fraction(1 if a < b else 0)
            if op == '<=':
                return Fraction(1 if a <= b else 0)
            if op == '>':
                return Fraction(1 if a > b else 0)
            if op == '>=':
                return Fraction(1 if a >= b else 0)
        if kind == 'not':
            return Fraction(0 if self.truth(self.eval(node[1], local)) else 1)
        if kind == 'and':
            a = self.eval(node[1], local)
            if not self.truth(a):
                return Fraction(0)
            b = self.eval(node[2], local)
            return Fraction(1 if self.truth(b) else 0)
        if kind == 'or':
            a = self.eval(node[1], local)
            if self.truth(a):
                return Fraction(1)
            b = self.eval(node[2], local)
            return Fraction(1 if self.truth(b) else 0)
        if kind == 'if':
            cond = self.eval(node[1], local)
            if self.truth(cond):
                return self.eval(node[2], local)
            return self.eval(node[3], local)
        if kind == 'call':
            name = node[1]
            args = [self.eval(a, local) for a in node[2]]
            if name in self.funcs:
                params, body = self.funcs[name]
                if len(args) != len(params):
                    raise CalcError('TypeError', node[3])
                self.depth += 1
                if self.depth > self.max_depth:
                    self.depth -= 1
                    raise CalcError('RecursionError', node[3])
                new_local = dict(zip(params, args))
                try:
                    result = self.eval(body, new_local)
                finally:
                    self.depth -= 1
                return result
            if name in self.builtins:
                if name == 'abs':
                    if len(args) != 1:
                        raise CalcError('TypeError', node[3])
                    return abs(args[0])
                if name in ('min', 'max'):
                    if len(args) < 1:
                        raise CalcError('TypeError', node[3])
                    return min(args) if name == 'min' else max(args)
            raise CalcError('NameError', node[3])
        raise CalcError('SyntaxError', 1)

    def run_stmt(self, stmt):
        kind = stmt[0]
        if kind == 'let':
            self.vars[stmt[1]] = self.eval(stmt[2])
        elif kind == 'assign':
            name = stmt[1]
            if name not in self.vars:
                raise CalcError('NameError', stmt[3])
            self.vars[name] = self.eval(stmt[2])
        elif kind == 'print':
            v = self.eval(stmt[1])
            self.output.append(self.format_num(v))
        elif kind == 'fn':
            self.funcs[stmt[1]] = (stmt[2], stmt[3])
        elif kind == 'expr':
            self.eval(stmt[1])

    def format_num(self, v):
        if v.denominator == 1:
            return str(v.numerator)
        return f'{v.numerator}/{v.denominator}'

    def execute(self, stmts):
        sys.setrecursionlimit(10000)
        for stmt in stmts:
            line = stmt[-1]
            try:
                self.run_stmt(stmt)
            except CalcError as e:
                if e.kind == 'SyntaxError':
                    raise
                raise CalcError(e.kind, line)
        return self.output


def run(source):
    try:
        tokens = tokenize(source)
        parser = Parser(tokens)
        stmts = parser.parse_program()
    except CalcError as e:
        if e.kind == 'SyntaxError':
            return [f'Error: SyntaxError (line {e.line})']
        raise
    interp = Interpreter()
    try:
        return interp.execute(stmts)
    except CalcError as e:
        interp.output.append(f'Error: {e.kind} (line {e.line})')
        return interp.output


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('Usage: python3 calc.py file.calc', file=sys.stderr)
        sys.exit(1)
    with open(sys.argv[1], 'r', encoding='utf-8') as f:
        source = f.read()
    for line in run(source):
        print(line)
