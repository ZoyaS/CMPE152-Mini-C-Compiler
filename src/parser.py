# parser.py - Recursive descent parser

from lexer import tokenize, Token
from ast_nodes import *


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos    = 0

    def peek(self):
        return self.tokens[self.pos]

    def peek_type(self):
        return self.tokens[self.pos].type

    def advance(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def expect(self, *types):
        tok = self.peek()
        if tok.type not in types:
            raise ParseError(
                f"Line {tok.line}: expected {' or '.join(types)}, got {tok.type}"
            )
        return self.advance()

    def consume_if(self, *types):
        if self.peek_type() in types:
            return self.advance()
        return None

    TYPE_KEYWORDS = {'KW_INT', 'KW_FLOAT', 'KW_CHAR', 'KW_VOID'}

    def is_type_start(self):
        return self.peek_type() in self.TYPE_KEYWORDS

    def parse_type(self):
        tok = self.expect(*self.TYPE_KEYWORDS)
        stars = ''
        while self.consume_if('STAR'):
            stars += '*'
        return tok.value + stars

    def parse(self):
        decls = []
        while self.peek_type() != 'EOF':
            decls.append(self.parse_top_level())
        return Program(decls)

    def parse_top_level(self):
        typ  = self.parse_type()
        name = self.expect('IDENT').value
        if self.peek_type() == 'LPAREN':
            return self.parse_func(typ, name)
        return self.parse_var_tail(typ, name)

    def parse_func(self, return_type, name):
        self.expect('LPAREN')
        params = []
        if not self.consume_if('RPAREN'):
            params.append(self.parse_param())
            while self.consume_if('COMMA'):
                params.append(self.parse_param())
            self.expect('RPAREN')
        body = self.parse_block()
        return FuncDecl(return_type, name, params, body)

    def parse_param(self):
        typ  = self.parse_type()
        name = self.expect('IDENT').value
        return (typ, name)

    def parse_block(self):
        self.expect('LBRACE')
        stmts = []
        while self.peek_type() != 'RBRACE':
            if self.peek_type() == 'EOF':
                raise ParseError("Unexpected EOF inside block")
            stmts.append(self.parse_stmt())
        self.expect('RBRACE')
        return Block(stmts)

    def parse_stmt(self):
        t = self.peek_type()
        if t == 'KW_IF':     return self.parse_if()
        if t == 'KW_WHILE':  return self.parse_while()
        if t == 'KW_FOR':    return self.parse_for()
        if t == 'KW_RETURN': return self.parse_return()
        if t == 'LBRACE':    return self.parse_block()
        if t == 'IDENT' and self.peek().value == 'printf':
            return self.parse_print()
        if self.is_type_start():
            return self.parse_local_var()
        expr = self.parse_expr()
        self.expect('SEMI')
        return ExprStmt(expr)

    def parse_if(self):
        self.expect('KW_IF')
        self.expect('LPAREN')
        cond = self.parse_expr()
        self.expect('RPAREN')
        then = self.parse_stmt()
        else_ = self.parse_stmt() if self.consume_if('KW_ELSE') else None
        return IfStmt(cond, then, else_)

    def parse_while(self):
        self.expect('KW_WHILE')
        self.expect('LPAREN')
        cond = self.parse_expr()
        self.expect('RPAREN')
        return WhileStmt(cond, self.parse_stmt())

    def parse_for(self):
        self.expect('KW_FOR')
        self.expect('LPAREN')
        if self.is_type_start():
            init = self.parse_local_var()
        elif self.peek_type() == 'SEMI':
            self.advance(); init = None
        else:
            init = ExprStmt(self.parse_expr()); self.expect('SEMI')
        cond = None
        if self.peek_type() != 'SEMI':
            cond = self.parse_expr()
        self.expect('SEMI')
        update = None
        if self.peek_type() != 'RPAREN':
            update = self.parse_expr()
        self.expect('RPAREN')
        return ForStmt(init, cond, update, self.parse_stmt())

    def parse_print(self):
        self.advance()
        self.expect('LPAREN')
        val = self.parse_expr()
        self.expect('RPAREN')
        self.expect('SEMI')
        return PrintStmt(val)

    def parse_return(self):
        self.expect('KW_RETURN')
        val = None if self.peek_type() == 'SEMI' else self.parse_expr()
        self.expect('SEMI')
        return ReturnStmt(val)

    def parse_local_var(self):
        typ  = self.parse_type()
        name = self.expect('IDENT').value
        return self.parse_var_tail(typ, name)

    def parse_var_tail(self, typ, name):
        init = self.parse_expr() if self.consume_if('ASSIGN') else None
        self.expect('SEMI')
        return VarDecl(typ, name, init)

    def parse_expr(self):      return self.parse_assign()

    def parse_assign(self):
        left = self.parse_or()
        if self.consume_if('ASSIGN'):
            if not isinstance(left, Var):
                raise ParseError("Left side of assignment must be a variable")
            return Assign(left.name, self.parse_assign())
        return left

    def parse_or(self):
        left = self.parse_and()
        while self.consume_if('OR'):
            left = BinOp('||', left, self.parse_and())
        return left

    def parse_and(self):
        left = self.parse_eq()
        while self.consume_if('AND'):
            left = BinOp('&&', left, self.parse_eq())
        return left

    def parse_eq(self):
        left = self.parse_rel()
        while True:
            if   self.consume_if('EQ'):  left = BinOp('==', left, self.parse_rel())
            elif self.consume_if('NEQ'): left = BinOp('!=', left, self.parse_rel())
            else: break
        return left

    def parse_rel(self):
        left = self.parse_add()
        while True:
            if   self.consume_if('LT'):  left = BinOp('<',  left, self.parse_add())
            elif self.consume_if('GT'):  left = BinOp('>',  left, self.parse_add())
            elif self.consume_if('LEQ'): left = BinOp('<=', left, self.parse_add())
            elif self.consume_if('GEQ'): left = BinOp('>=', left, self.parse_add())
            else: break
        return left

    def parse_add(self):
        left = self.parse_mul()
        while True:
            if   self.consume_if('PLUS'):  left = BinOp('+', left, self.parse_mul())
            elif self.consume_if('MINUS'): left = BinOp('-', left, self.parse_mul())
            else: break
        return left

    def parse_mul(self):
        left = self.parse_unary()
        while True:
            if   self.consume_if('STAR'):  left = BinOp('*', left, self.parse_unary())
            elif self.consume_if('SLASH'): left = BinOp('/', left, self.parse_unary())
            elif self.consume_if('MOD'):   left = BinOp('%', left, self.parse_unary())
            else: break
        return left

    def parse_unary(self):
        if self.consume_if('MINUS'): return UnaryOp('-', self.parse_unary())
        if self.consume_if('NOT'):   return UnaryOp('!', self.parse_unary())
        return self.parse_primary()

    def parse_primary(self):
        tok = self.peek()
        if tok.type == 'INT_LIT':    self.advance(); return IntLiteral(tok.value)
        if tok.type == 'FLOAT_LIT':  self.advance(); return FloatLiteral(tok.value)
        if tok.type == 'CHAR_LIT':   self.advance(); return CharLiteral(tok.value)
        if tok.type == 'STRING_LIT': self.advance(); return StringLiteral(tok.value)
        if tok.type == 'IDENT':
            self.advance()
            if self.consume_if('LPAREN'):
                args = []
                if not self.consume_if('RPAREN'):
                    args.append(self.parse_expr())
                    while self.consume_if('COMMA'):
                        args.append(self.parse_expr())
                    self.expect('RPAREN')
                return FuncCall(tok.value, args)
            return Var(tok.value)
        if tok.type == 'LPAREN':
            self.advance()
            expr = self.parse_expr()
            self.expect('RPAREN')
            return expr
        raise ParseError(f"Line {tok.line}: unexpected token {tok.type}")


def parse(source):
    return Parser(tokenize(source)).parse()