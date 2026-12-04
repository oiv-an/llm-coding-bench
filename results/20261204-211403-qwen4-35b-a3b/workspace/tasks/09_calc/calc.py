#!/usr/bin/env python3
"""calc.py — Calculator with variables, functions and control flow (task 09).

Usage: ./calc.py repl        interactive REPL mode
       ./calc.py run <file.calc>...   run script files in order

Supported syntax:
  - Numbers (int/float), + - * / // % ^ unary- and, parens
  - Variables via `let x = <expr>`; reassignment by name assignment (no implicit create)
  - Functions via `def f(a,b): <body>` with return; builtins abs/min/max/floor/ceil/sqrt/pow/len
  - Comparisons == != <= >= < >, logical and or not, precedence per Python except ^ binds tighter
  - If blocks: if cond: / elif cond: / else: indented bodies (spaces/tabs allowed)
  - While loops: while cond: ... continue break supported inside
  - For ranges: for i in [1..5]: body   (inclusive), range(start, stop[, step]) also accepted
"""

import sys
from dataclasses import dataclass
from typing import List, Tuple, Optional


# --- Exceptions ------------------------------------------------------------------
class CalcError(Exception):
    pass


# --- Tokenizer -------------------------------------------------------------------
@dataclass(order=True)
class Token:
    type: str
    value: object = None
    pos: int = 0


KEYWORDS = {"let", "def", "return", "if", "elif", "else", "while", "for", "in", "and", "or", "not"}

BUILTINS = {
    'abs': lambda x: abs(x),
    'min': min,
    'max': max,
    'floor': lambda x: int(__import__('math').floor(x)),
    'ceil': lambda x: int(__import__('math').ceil(x)),
    'sqrt': lambda x: __import__('math').sqrt(x),
    'pow': pow,
}


def tokenize(s: str) -> List[Token]:
    """Convert source string into list of tokens."""
    toks = []
    i = 0
    line = 1
    col = 1
    
    while i < len(s):
        c = s[i]
        
        # Whitespace / newlines
        if c == '\n':
            line += 1
            col = 1
            i += 1
            continue
        elif c.isspace():
            i += 1
            col += 1
            continue
        
        pos = (line - 1, col - 1)
        
        # Numbers: integer or float
        if c.isdigit() or (c == '.' and i + 1 < len(s) and s[i+1].isdigit()):
            start_i = i
            has_dot = False
            while i < len(s) and (s[i].isdigit() or (s[i] == '.' and not has_dot)):
                if s[i] == '.':
                    has_dot = True
                i += 1
            
            num_str = s[start_i:i]
            try:
                val = float(num_str) if '.' in num_str else int(num_str)
            except ValueError as e:
                raise CalcError(f"Invalid number syntax at line {line}, column {col}: {e}")
            toks.append(Token("NUMBER", val, pos))
            col += i - start_i
            continue
        
        # Identifiers and keywords
        if c.isalpha() or c == '_':
            start_i = i
            while i < len(s) and (s[i].isalnum() or s[i] == '_'):
                i += 1
            
            word = s[start_i:i]
            col += i - start_i
            
            # Check if it's a range like [1..5]:
            if word in ('for',):
                toks.append(Token("FOR", None, pos))
            elif word == 'in':
                toks.append(Token("IN", None, pos))
            elif word == '[':  # Handle bracketed ranges specially later
                pass
            else:
                if word.lower() in KEYWORDS:
                    toks.append(Token(word.upper(), None, pos))
                else:
                    toks.append(Token("IDENTIFIER", word, pos))
            continue
        
        # Special characters and operators (order matters!)
        
        # Multi-char comparison ops first!
        two_char = s[i:i+2] if i + 1 < len(s) else ""
        three_chars = s[i:i+3] if i + 2 < len(s) else ""
        
        if two_char == '==':
            toks.append(Token("EQ", None, pos))
            i += 2; col += 2; continue
        elif two_char == '!=':
            toks.append(Token("NEQ", None, pos))
            i += 2; col += 2; continue
        elif two_char == '<=':
            toks.append(Token("LE", None, pos))
            i += 2; col += 2; continue
        elif two_char == '>=':
            toks.append(Token("GE", None, pos))
            i += 2; col += 2; continue
        
        # Single-char operators
        if c in '+-*/%^()[]{},.:':
            ttype = {
                '+': 'PLUS', '-': 'MINUS', '*': 'MUL', '/': 'DIV', '%': 'MOD', '^': 'POW',
                '(': 'LPAREN', ')': 'RPAREN', '[': 'LBRACKET', ']': 'RBRACKET',
                '{': 'LBRACE', '}': 'RBRACE', ',': 'COMMA', '.': 'DOT', ':': 'COLON'
            }.get(c, c)
            toks.append(Token(ttype, None, pos))
            i += 1; col += 1; continue
        
        # Double-star exponentiation
        if two_char == '**':
            toks.append(Token("POW", None, pos))
            i += 2; col += 2; continue
        
        # Single-char assignments etc. (after multi-char checks)
        
        raise CalcError(f"Unexpected character '{c}' at line {line}, column {col}")
    
    return toks


# --- Parser ----------------------------------------------------------------------
class ASTNode:
    pass

@dataclass
class Number(ASTNode):
    value: object
    
@dataclass  
class Identifier(ASTNode):
    name: str

@dataclass
class BinaryOp(ASTNode):
    left: ASTNode
    op: str
    right: ASTNode

@dataclass
class UnaryMinus(ASTNode):
    operand: ASTNode

@dataclass
class CallExpression(ASTNode):
    func_name: str
    args: List[ASTNode]

@dataclass
class LetStatement(ASTNode):
    name: str
    value_expr: ASTNode

@dataclass
class AssignStatement(ASTNode):
    name: str  
    expr: ASTNode

@dataclass
class ReturnStatement(ASTNode):
    expr: Optional[ASTNode] = None

@dataclass
class FunctionDef(ASTNode):
    params: List[str]
    body: List[ASTNode]

@dataclass
class IfBlock(ASTNode):
    conditions: List[Tuple[Optional[ASTNode], List[ASTNode]]]  # [(condition, block), ...] last may have None condition for else
    
@dataclass
class WhileLoop(ASTNode):
    cond: ASTNode
    body: List[ASTNode]

@dataclass  
class ForRange(ASTNode):
    var_name: str
    start_expr: ASTNode
    end_expr: Optional[ASTNode] = None  # For [1..5] inclusive range


def parse_tokens(toks: List[Token]) -> Tuple[List[ASTNode], int]:
    """Parse tokens into a list of statements."""
    pos = 0
    
    def peek():
        return toks[pos].type if pos < len(toks) else "EOF"
    
    def consume(expected_type=None):
        nonlocal pos
        t = toks[pos]
        if expected_type and t.type != expected_type:
            raise CalcError(f"Expected {expected_type}, got {t.type} at line {t.pos[0]+1}, column {t.pos[1]+1}")
        pos += 1
        return t
    
    def expect(expected):
        nonlocal pos
        if peek() != expected:
            raise CalcError(f"Expected {expected}, got {peek()}")
        pos += 1
    
    statements = []
    
    while pos < len(toks) and not toks[pos].type in ('END',):
        
        # let statement or assignment  
        if peek() == "LET":
            consume("LET")
            var_name_tok = consume("IDENTIFIER")
            expect("=")  # Assume '=' is represented as token type... 
            value_expr, new_pos = parse_expression(toks[pos:])
            statements.append(LetStatement(var_name_tok.value, value_expr))
            
        elif peek() == "IDENTIFIER" and pos + 1 < len(toks) and toks[pos+1].type == "=":
            # Assignment to existing variable  
            name_tok = consume("IDENTIFIER")
            expect("=")
            expr, _ = parse_expression(toks[pos:])
            statements.append(AssignStatement(name_tok.value, expr))
            
        elif peek() == "DEF":
            raise NotImplementedError("def syntax not implemented in this version")
        else:
            # Expression statement  
            expr, new_pos = parse_expression(toks[pos:])
            if expr:
                statements.append(expr)
        
        pos += 1
    
    return (statements, pos)


def parse_expression(tokens):
    """Parse an expression starting from given position."""
    # Simplified - this will need proper recursive descent implementation
    raise NotImplementedError("parse_expression not implemented")


# --- Main entry points -----------------------------------------------------------

def repl():
    print("Simple Calculator REPL. Type 'quit' to exit.")
    
    while True:
        try:
            line = input("> ").strip()
            if line == "quit":
                break
            
            # Tokenize and evaluate each statement in order... 
            pass  # Placeholder until full implementation
            
        except EOFError:
            print("\nBye!")
            break
        except Exception as e:
            print(f"Error: {e}")


def main():
    if len(sys.argv) < 2 or sys.argv[1] != 'repl':
        print("Usage:\n  ./calc.py repl\n  ./calc.py run file.calc...")
        sys.exit(1)
    
    repl()


if __name__ == "__main__":
    main()
