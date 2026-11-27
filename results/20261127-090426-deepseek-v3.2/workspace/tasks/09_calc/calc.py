#!/usr/bin/env python3
import sys
import fractions
import math
from fractions import Fraction
from typing import Optional, Union, List, Dict, Tuple, Any


KEYWORDS = {'let', 'print', 'fn', 'if', 'then', 'else', 'and', 'or', 'not'}
BUILTIN_FUNCS = {'abs', 'min', 'max'}


class CalcError(Exception):
    """Базовый класс ошибок интерпретатора."""
    def __init__(self, kind: str, line: int):
        self.kind = kind
        self.line = line
        super().__init__(f'Error: {kind} (line {line})')


class SyntaxError(CalcError):
    pass


class NameError(CalcError):
    pass


class TypeError(CalcError):
    pass


class ValueError(CalcError):
    pass


class ZeroDivisionError(CalcError):
    pass


class RecursionError(CalcError):
    pass


# Токены
class Token:
    __slots__ = ('type', 'value', 'line', 'col')

    def __init__(self, type: str, value: Union[str, int, Fraction], line: int, col: int):
        self.type = type
        self.value = value
        self.line = line
        self.col = col

    def __repr__(self):
        return f'Token({self.type}, {self.value}, {self.line})'


class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.length = len(source)
        self.tokens: List[Token] = []
        self.errors: List[str] = []

    def peek(self) -> str:
        if self.pos >= self.length:
            return ''
        return self.source[self.pos]

    def advance(self) -> str:
        ch = self.peek()
        if ch:
            self.pos += 1
            if ch == '\n':
                self.line += 1
                self.col = 1
            else:
                self.col += 1
        return ch

    def skip_whitespace(self):
        while self.pos < self.length and self.source[self.pos] in ' \t':
            self.advance()

    def skip_comment(self):
        while self.pos < self.length and self.source[self.pos] != '\n':
            self.advance()

    def read_number(self) -> Optional[Fraction]:
        start = self.pos
        while self.pos < self.length and self.source[self.pos].isdigit():
            self.advance()
        if self.peek() == '.':
            self.advance()
            while self.pos < self.length and self.source[self.pos].isdigit():
                self.advance()
        num_str = self.source[start:self.pos]
        if '.' in num_str:
            # десятичная дробь
            integer_part, frac_part = num_str.split('.')
            numerator = int(integer_part) * 10**len(frac_part) + int(frac_part)
            denominator = 10**len(frac_part)
            return Fraction(numerator, denominator)
        else:
            return Fraction(int(num_str), 1)

    def read_name(self) -> str:
        start = self.pos
        ch = self.peek()
        if ch.isalpha() or ch == '_':
            self.advance()
            while self.pos < self.length and (self.source[self.pos].isalnum() or self.source[self.pos] == '_'):
                self.advance()
        return self.source[start:self.pos]

    def tokenize(self) -> List[Token]:
        while self.pos < self.length:
            ch = self.peek()
            if ch in ' \t':
                self.skip_whitespace()
                continue
            elif ch == '\n':
                self.add_token('NEWLINE', '\n')
                self.advance()
                continue
            elif ch == ';':
                self.add_token('SEMICOLON', ';')
                self.advance()
                continue
            elif ch == '#':
                self.skip_comment()
                continue
            elif ch.isdigit():
                frac = self.read_number()
                if frac is not None:
                    self.add_token('NUMBER', frac)
                continue
            elif ch.isalpha() or ch == '_':
                name = self.read_name()
                if name in KEYWORDS:
                    self.add_token(name.upper(), name)
                else:
                    self.add_token('NAME', name)
                continue
            elif ch == '+':
                self.add_token('PLUS', '+')
                self.advance()
            elif ch == '-':
                self.add_token('MINUS', '-')
                self.advance()
            elif ch == '*':
                self.add_token('MUL', '*')
                self.advance()
            elif ch == '/':
                self.add_token('DIV', '/')
                self.advance()
            elif ch == '%':
                self.add_token('MOD', '%')
                self.advance()
            elif ch == '^':
                self.add_token('POW', '^')
                self.advance()
            elif ch == '(':
                self.add_token('LPAREN', '(')
                self.advance()
            elif ch == ')':
                self.add_token('RPAREN', ')')
                self.advance()
            elif ch == ',':
                self.add_token('COMMA', ',')
                self.advance()
            elif ch == '=':
                self.advance()
                if self.peek() == '=':
                    self.advance()
                    self.add_token('EQ', '==')
                else:
                    self.add_token('ASSIGN', '=')
            elif ch == '!':
                self.advance()
                if self.peek() == '=':
                    self.advance()
                    self.add_token('NE', '!=')
                else:
                    # это not? но not это ключевое слово, так что символ '!' не ожидается
                    self.error(f'Unexpected character "!"')
                    break
            elif ch == '<':
                self.advance()
                if self.peek() == '=':
                    self.advance()
                    self.add_token('LE', '<=')
                else:
                    self.add_token('LT', '<')
            elif ch == '>':
                self.advance()
                if self.peek() == '=':
                    self.advance()
                    self.add_token('GE', '>=')
                else:
                    self.add_token('GT', '>')
            elif ch == '&':
                # может быть and? но and ключевое слово, так что '&' не ожидается
                self.error(f'Unexpected character "&"')
                break
            elif ch == '|':
                self.error(f'Unexpected character "|"')
                break
            else:
                self.error(f'Unexpected character "{ch}"')
                break
        self.add_token('EOF', '')
        return self.tokens

    def add_token(self, typ: str, val):
        self.tokens.append(Token(typ, val, self.line, self.col))

    def error(self, msg: str):
        self.errors.append(f'{msg} at line {self.line}, col {self.col}')


class Parser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0
        self.current = tokens[0] if tokens else None
        self.errors: List[str] = []

    def advance(self):
        self.pos += 1
        if self.pos < len(self.tokens):
            self.current = self.tokens[self.pos]
        else:
            self.current = None

    def match(self, typ: str) -> bool:
        if self.current and self.current.type == typ:
            self.advance()
            return True
        return False

    def expect(self, typ: str, err_msg: str) -> Token:
        if self.current and self.current.type == typ:
            tok = self.current
            self.advance()
            return tok
        self.error(err_msg)
        # возвращаем фиктивный токен для продолжения
        return Token(typ, None, 0, 0)

    def error(self, msg: str):
        line = self.current.line if self.current else 0
        self.errors.append(f'Error: SyntaxError (line {line})')

    # грамматика инструкций
    def parse_program(self) -> List[Any]:
        stmts = []
        while self.current and self.current.type != 'EOF':
            if self.current.type in ('NEWLINE', 'SEMICOLON'):
                self.advance()
                continue
            stmt = self.parse_statement()
            if stmt is None:
                break
            stmts.append(stmt)
            # после инструкции ожидается разделитель
            if self.current and self.current.type not in ('NEWLINE', 'SEMICOLON', 'EOF'):
                self.error('Expected newline or semicolon after statement')
                break
        return stmts

    def parse_statement(self):
        if self.current.type == 'LET':
            return self.parse_let()
        elif self.current.type == 'PRINT':
            return self.parse_print()
        elif self.current.type == 'FN':
            return self.parse_fn()
        elif self.current.type == 'NAME':
            # это может быть присваивание или выражение
            name = self.current.value
            save_pos = self.pos
            self.advance()
            if self.current and self.current.type == 'ASSIGN':
                # присваивание существующей переменной
                self.advance()
                expr = self.parse_expr()
                if expr is None:
                    return None
                return ('assign', name, expr)
            else:
                # откат и парсинг как выражения
                self.pos = save_pos
                self.current = self.tokens[save_pos]
                expr = self.parse_expr()
                if expr is None:
                    return None
                return ('expr', expr)
        else:
            # выражение
            expr = self.parse_expr()
            if expr is None:
                return None
            return ('expr', expr)

    def parse_let(self):
        self.expect('LET', 'expected let')
        name = self.expect('NAME', 'expected variable name').value
        self.expect('ASSIGN', 'expected = after let')
        expr = self.parse_expr()
        if expr is None:
            return None
        return ('let', name, expr)

    def parse_print(self):
        self.expect('PRINT', 'expected print')
        expr = self.parse_expr()
        if expr is None:
            return None
        return ('print', expr)

    def parse_fn(self):
        self.expect('FN', 'expected fn')
        name = self.expect('NAME', 'expected function name').value
        self.expect('LPAREN', 'expected ( after function name')
        params = []
        if self.current.type != 'RPAREN':
            while True:
                param = self.expect('NAME', 'expected parameter name').value
                if param in params:
                    self.error(f'Duplicate parameter name "{param}"')
                params.append(param)
                if self.current.type == 'COMMA':
                    self.advance()
                else:
                    break
        self.expect('RPAREN', 'expected ) after parameters')
        self.expect('ASSIGN', 'expected = after function signature')
        body = self.parse_expr()
        if body is None:
            return None
        return ('fn', name, params, body)

    # выражения по приоритетам (рекурсивный спуск)
    def parse_expr(self):
        return self.parse_if()

    def parse_if(self):
        if not self.match('IF'):
            return self.parse_or()
        cond = self.parse_expr()
        if cond is None:
            return None
        self.expect('THEN', 'expected then')
        then_branch = self.parse_expr()
        if then_branch is None:
            return None
        self.expect('ELSE', 'expected else')
        else_branch = self.parse_expr()
        if else_branch is None:
            return None
        return ('if', cond, then_branch, else_branch)

    def parse_or(self):
        expr = self.parse_and()
        while self.match('OR'):
            right = self.parse_and()
            expr = ('or', expr, right)
        return expr

    def parse_and(self):
        expr = self.parse_not()
        while self.match('AND'):
            right = self.parse_not()
            expr = ('and', expr, right)
        return expr

    def parse_not(self):
        if self.match('NOT'):
            expr = self.parse_not()
            return ('not', expr)
        return self.parse_comparison()

    def parse_comparison(self):
        expr = self.parse_addsub()
        ops = ['EQ', 'NE', 'LT', 'LE', 'GT', 'GE']
        while self.current and self.current.type in ops:
            op = self.current.type
            self.advance()
            right = self.parse_addsub()
            expr = (op.lower(), expr, right)
        return expr

    def parse_addsub(self):
        expr = self.parse_muldiv()
        while self.current and self.current.type in ('PLUS', 'MINUS'):
            op = self.current.type
            self.advance()
            right = self.parse_muldiv()
            expr = (op.lower(), expr, right)
        return expr

    def parse_muldiv(self):
        expr = self.parse_unary()
        while self.current and self.current.type in ('MUL', 'DIV', 'MOD'):
            op = self.current.type
            self.advance()
            right = self.parse_unary()
            expr = (op.lower(), expr, right)
        return expr

    def parse_unary(self):
        if self.match('MINUS'):
            expr = self.parse_unary()
            return ('neg', expr)
        return self.parse_power()

    def parse_power(self):
        expr = self.parse_atom()
        while self.match('POW'):
            right = self.parse_unary()  # показатель степени - уровень унарного минуса
            expr = ('pow', expr, right)
        return expr

    def parse_atom(self):
        if self.match('NUMBER'):
            return ('number', self.tokens[self.pos - 1].value)
        if self.match('NAME'):
            name = self.tokens[self.pos - 1].value
            if self.current and self.current.type == 'LPAREN':
                self.advance()
                args = []
                if self.current.type != 'RPAREN':
                    while True:
                        arg = self.parse_expr()
                        args.append(arg)
                        if self.current.type == 'COMMA':
                            self.advance()
                        else:
                            break
                self.expect('RPAREN', 'expected ) after arguments')
                return ('call', name, args)
            else:
                return ('var', name)
        if self.match('LPAREN'):
            expr = self.parse_expr()
            self.expect('RPAREN', 'expected )')
            return expr
        self.error('Expected number, variable, function call, or parentheses')
        return None


class Interpreter:
    def __init__(self, source: str):
        self.source = source
        self.variables: Dict[str, Fraction] = {}
        self.functions: Dict[str, Tuple[List[str], Any]] = {}
        self.builtins = BUILTIN_FUNCS
        self.output: List[str] = []
        self.error = None
        self.call_depth = 0
        self.max_depth = 200

    def run(self) -> List[str]:
        lexer = Lexer(self.source)
        tokens = lexer.tokenize()
        if lexer.errors:
            # синтаксическая ошибка на уровне лексера
            self.output = [f'Error: SyntaxError (line {lexer.line})']
            return self.output
        parser = Parser(tokens)
        stmts = parser.parse_program()
        if parser.errors:
            self.output = [parser.errors[0]]
            return self.output
        try:
            for stmt in stmts:
                self.execute(stmt)
                if self.error:
                    break
        except CalcError as e:
            self.output.append(str(e))
        return self.output

    def execute(self, stmt):
        if self.error:
            return
        kind = stmt[0]
        if kind == 'let':
            _, name, expr = stmt
            value = self.evaluate(expr)
            self.variables[name] = value
        elif kind == 'assign':
            _, name, expr = stmt
            if name not in self.variables:
                raise NameError('NameError', self.current_line(expr))
            value = self.evaluate(expr)
            self.variables[name] = value
        elif kind == 'print':
            _, expr = stmt
            value = self.evaluate(expr)
            self.output.append(self.format_value(value))
        elif kind == 'fn':
            _, name, params, body = stmt
            self.functions[name] = (params, body)
        elif kind == 'expr':
            _, expr = stmt
            self.evaluate(expr)
        else:
            raise RuntimeError(f'Unknown statement {kind}')

    def current_line(self, node) -> int:
        # упрощённо вернём 1
        return 1

    def evaluate(self, node) -> Fraction:
        if self.error:
            return Fraction(0)
        if node is None:
            raise SyntaxError('SyntaxError', 1)
        typ = node[0]
        if typ == 'number':
            return node[1]
        elif typ == 'var':
            name = node[1]
            if name in self.variables:
                return self.variables[name]
            else:
                raise NameError('NameError', self.current_line(node))
        elif typ == 'call':
            _, name, args_nodes = node
            args = [self.evaluate(arg) for arg in args_nodes]
            if name in self.functions:
                params, body = self.functions[name]
                if len(args) != len(params):
                    raise TypeError('TypeError', self.current_line(node))
                # сохраняем предыдущие значения переменных
                old_vars = {}
                for param, arg in zip(params, args):
                    old_vars[param] = self.variables.get(param)
                    self.variables[param] = arg
                self.call_depth += 1
                if self.call_depth > self.max_depth:
                    raise RecursionError('RecursionError', self.current_line(node))
                try:
                    result = self.evaluate(body)
                finally:
                    self.call_depth -= 1
                    for param in params:
                        if param in old_vars:
                            self.variables[param] = old_vars[param]
                        else:
                            del self.variables[param]
                return result
            elif name in self.builtins:
                return self.eval_builtin(name, args, node)
            else:
                raise NameError('NameError', self.current_line(node))
        elif typ == 'if':
            _, cond, then_expr, else_expr = node
            cond_val = self.evaluate(cond)
            if cond_val != 0:
                return self.evaluate(then_expr)
            else:
                return self.evaluate(else_expr)
        elif typ == 'or':
            _, left, right = node
            left_val = self.evaluate(left)
            if left_val != 0:
                return Fraction(1)
            right_val = self.evaluate(right)
            return Fraction(1) if right_val != 0 else Fraction(0)
        elif typ == 'and':
            _, left, right = node
            left_val = self.evaluate(left)
            if left_val == 0:
                return Fraction(0)
            right_val = self.evaluate(right)
            return Fraction(1) if right_val != 0 else Fraction(0)
        elif typ == 'not':
            _, expr = node
            val = self.evaluate(expr)
            return Fraction(1) if val == 0 else Fraction(0)
        elif typ in ('eq', 'ne', 'lt', 'le', 'gt', 'ge'):
            left = self.evaluate(node[1])
            right = self.evaluate(node[2])
            if typ == 'eq':
                result = left == right
            elif typ == 'ne':
                result = left != right
            elif typ == 'lt':
                result = left < right
            elif typ == 'le':
                result = left <= right
            elif typ == 'gt':
                result = left > right
            elif typ == 'ge':
                result = left >= right
            else:
                raise RuntimeError('Unknown comparison')
            return Fraction(1) if result else Fraction(0)
        elif typ == 'plus':
            left = self.evaluate(node[1])
            right = self.evaluate(node[2])
            return left + right
        elif typ == 'minus':
            left = self.evaluate(node[1])
            right = self.evaluate(node[2])
            return left - right
        elif typ == 'mul':
            left = self.evaluate(node[1])
            right = self.evaluate(node[2])
            return left * right
        elif typ == 'div':
            left = self.evaluate(node[1])
            right = self.evaluate(node[2])
            if right == 0:
                raise ZeroDivisionError('ZeroDivisionError', self.current_line(node))
            return left / right
        elif typ == 'mod':
            left = self.evaluate(node[1])
            right = self.evaluate(node[2])
            if not (isinstance(left, Fraction) and left.denominator == 1 and isinstance(right, Fraction) and right.denominator == 1):
                raise TypeError('TypeError', self.current_line(node))
            a = left.numerator
            b = right.numerator
            if b == 0:
                raise ZeroDivisionError('ZeroDivisionError', self.current_line(node))
            # остаток со знаком делителя как в Python
            result = a % b
            return Fraction(result, 1)
        elif typ == 'neg':
            val = self.evaluate(node[1])
            return -val
        elif typ == 'pow':
            base = self.evaluate(node[1])
            exp = self.evaluate(node[2])
            if not (isinstance(exp, Fraction) and exp.denominator == 1):
                raise TypeError('TypeError', self.current_line(node))
            e = exp.numerator
            if abs(e) > 1000:
                raise ValueError('ValueError', self.current_line(node))
            if e < 0:
                return Fraction(1) / (base ** -e)
            return base ** e
        else:
            raise RuntimeError(f'Unknown node type {typ}')

    def eval_builtin(self, name: str, args: List[Fraction], node) -> Fraction:
        if name == 'abs':
            if len(args) != 1:
                raise TypeError('TypeError', self.current_line(node))
            return abs(args[0])
        elif name == 'min':
            if not args:
                raise TypeError('TypeError', self.current_line(node))
            return min(args)
        elif name == 'max':
            if not args:
                raise TypeError('TypeError', self.current_line(node))
            return max(args)
        else:
            raise NameError('NameError', self.current_line(node))

    def format_value(self, val: Fraction) -> str:
        if val.denominator == 1:
            return str(val.numerator)
        else:
            # несократимая дробь, знак только у числителя
            if val.numerator < 0:
                return f'-{-val.numerator}/{val.denominator}'
            else:
                return f'{val.numerator}/{val.denominator}'


def run(source: str) -> List[str]:
    interp = Interpreter(source)
    return interp.run()


def main():
    if len(sys.argv) != 2:
        print('Usage: python3 calc.py file.calc')
        sys.exit(1)
    with open(sys.argv[1], 'r', encoding='utf-8') as f:
        source = f.read()
    output = run(source)
    for line in output:
        print(line)


if __name__ == '__main__':
    main()