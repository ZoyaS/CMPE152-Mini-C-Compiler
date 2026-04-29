# parser.py - Recursive descent parser for C
# Builds an AST from the token list produced by the lexer.

from src.lexer import tokenize, Token
from src.ast_nodes import *


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos    = 0

    # ─── Helpers ──────────────────────────────────────────────────────────────

    def peek(self) -> Token:
        return self.tokens[self.pos]

    def peek_type(self) -> str:
        return self.tokens[self.pos].type

    def advance(self) -> Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def expect(self, *types) -> Token:
        tok = self.peek()
        if tok.type not in types:
            raise ParseError(
                f"Line {tok.line}: expected {' or '.join(types)}, "
                f"got {tok.type} ({tok.value!r})"
            )
        return self.advance()

    def match(self, *types) -> bool:
        if self.peek_type() in types:
            return True
        return False

    def consume_if(self, *types) -> Token | None:
        if self.match(*types):
            return self.advance()
        return None

    # ─── Type names ───────────────────────────────────────────────────────────

    TYPE_KEYWORDS = {
        'KW_INT', 'KW_FLOAT', 'KW_CHAR', 'KW_VOID',
        'KW_DOUBLE', 'KW_LONG', 'KW_SHORT',
    }

    def parse_type(self) -> str:
        """Parse a type specifier and return it as a string like 'int'."""
        self.consume_if('KW_CONST', 'KW_UNSIGNED', 'KW_SIGNED')  # optional qualifiers
        tok = self.expect(*self.TYPE_KEYWORDS)
        base = tok.value  # e.g. 'int'
        # Handle pointer types
        stars = ''
        while self.consume_if('STAR'):
            stars += '*'
        return base + stars

    def is_type_start(self) -> bool:
        return self.peek_type() in self.TYPE_KEYWORDS or \
               self.peek_type() in {'KW_CONST', 'KW_UNSIGNED', 'KW_SIGNED'}

    # ─── Top-level ────────────────────────────────────────────────────────────

    def parse(self) -> Program:
        decls = []
        while self.peek_type() != 'EOF':
            decls.append(self.parse_top_level_decl())
        return Program(decls)

    def parse_top_level_decl(self) -> FuncDecl | VarDecl:
        """Either a function definition or a global variable declaration."""
        typ  = self.parse_type()
        name = self.expect('IDENT').value

        if self.match('LPAREN'):
            return self.parse_func_decl(typ, name)
        else:
            return self.parse_var_decl_tail(typ, name)

    # ─── Function declaration ─────────────────────────────────────────────────

    def parse_func_decl(self, return_type: str, name: str) -> FuncDecl:
        self.expect('LPAREN')
        params = self.parse_param_list()
        self.expect('RPAREN')
        body = self.parse_block()
        return FuncDecl(return_type, name, params, body)

    def parse_param_list(self) -> list[tuple[str, str]]:
        params = []
        if self.match('RPAREN'):
            return params
        if self.match('KW_VOID') and self.tokens[self.pos + 1].type == 'RPAREN':
            self.advance()  # consume 'void'
            return params
        params.append(self.parse_param())
        while self.consume_if('COMMA'):
            params.append(self.parse_param())
        return params

    def parse_param(self) -> tuple[str, str]:
        typ  = self.parse_type()
        name = self.expect('IDENT').value
        return (typ, name)

    # ─── Block / statements ───────────────────────────────────────────────────

    def parse_block(self) -> Block:
        self.expect('LBRACE')
        stmts = []
        while not self.match('RBRACE'):
            if self.peek_type() == 'EOF':
                raise ParseError("Unexpected EOF inside block")
            stmts.append(self.parse_stmt())
        self.expect('RBRACE')
        return Block(stmts)

    def parse_stmt(self):
        t = self.peek_type()

        if t == 'KW_IF':
            return self.parse_if()
        elif t == 'KW_WHILE':
            return self.parse_while()
        elif t == 'KW_FOR':
            return self.parse_for()
        elif t == 'KW_RETURN':
            return self.parse_return()
        elif t == 'KW_BREAK':
            self.advance()
            self.expect('SEMI')
            return ExprStmt(Var('__break__'))   # simple sentinel
        elif t == 'KW_CONTINUE':
            self.advance()
            self.expect('SEMI')
            return ExprStmt(Var('__continue__'))
        elif t == 'LBRACE':
            return self.parse_block()
        elif self.is_type_start():
            return self.parse_local_var_decl()
        else:
            expr = self.parse_expr()
            self.expect('SEMI')
            return ExprStmt(expr)

    def parse_if(self) -> IfStmt:
        self.expect('KW_IF')
        self.expect('LPAREN')
        cond = self.parse_expr()
        self.expect('RPAREN')
        then = self.parse_stmt()
        else_ = None
        if self.consume_if('KW_ELSE'):
            else_ = self.parse_stmt()
        return IfStmt(cond, then, else_)

    def parse_while(self) -> WhileStmt:
        self.expect('KW_WHILE')
        self.expect('LPAREN')
        cond = self.parse_expr()
        self.expect('RPAREN')
        body = self.parse_stmt()
        return WhileStmt(cond, body)

    def parse_for(self) -> ForStmt:
        self.expect('KW_FOR')
        self.expect('LPAREN')
        # init
        if self.is_type_start():
            init = self.parse_local_var_decl()
        elif self.match('SEMI'):
            self.advance(); init = None
        else:
            init = ExprStmt(self.parse_expr()); self.expect('SEMI')
        # condition
        cond = None if self.match('SEMI') else self.parse_expr()
        self.expect('SEMI')
        # update
        upd = None if self.match('RPAREN') else self.parse_expr()
        self.expect('RPAREN')
        body = self.parse_stmt()
        return ForStmt(init, cond, upd, body)

    def parse_return(self) -> ReturnStmt:
        self.expect('KW_RETURN')
        val = None
        if not self.match('SEMI'):
            val = self.parse_expr()
        self.expect('SEMI')
        return ReturnStmt(val)

    def parse_local_var_decl(self) -> VarDecl:
        typ  = self.parse_type()
        name = self.expect('IDENT').value
        return self.parse_var_decl_tail(typ, name)

    def parse_var_decl_tail(self, typ: str, name: str) -> VarDecl:
        init = None
        if self.consume_if('ASSIGN'):
            init = self.parse_expr()
        self.expect('SEMI')
        return VarDecl(typ, name, init)

    # ─── Expressions (Pratt / precedence climbing) ────────────────────────────

    def parse_expr(self):
        return self.parse_assignment()

    def parse_assignment(self):
        left = self.parse_or()
        if self.consume_if('ASSIGN'):
            if not isinstance(left, Var):
                raise ParseError("Left side of assignment must be a variable")
            right = self.parse_assignment()  # right-associative
            return Assign(left.name, right)
        return left

    def parse_or(self):
        left = self.parse_and()
        while self.consume_if('OR'):
            left = BinOp('||', left, self.parse_and())
        return left

    def parse_and(self):
        left = self.parse_equality()
        while self.consume_if('AND'):
            left = BinOp('&&', left, self.parse_equality())
        return left

    def parse_equality(self):
        left = self.parse_relational()
        while True:
            if self.consume_if('EQ'):
                left = BinOp('==', left, self.parse_relational())
            elif self.consume_if('NEQ'):
                left = BinOp('!=', left, self.parse_relational())
            else:
                break
        return left

    def parse_relational(self):
        left = self.parse_additive()
        while True:
            if   self.consume_if('LT'):  left = BinOp('<',  left, self.parse_additive())
            elif self.consume_if('GT'):  left = BinOp('>',  left, self.parse_additive())
            elif self.consume_if('LEQ'): left = BinOp('<=', left, self.parse_additive())
            elif self.consume_if('GEQ'): left = BinOp('>=', left, self.parse_additive())
            else: break
        return left

    def parse_additive(self):
        left = self.parse_multiplicative()
        while True:
            if   self.consume_if('PLUS'):  left = BinOp('+', left, self.parse_multiplicative())
            elif self.consume_if('MINUS'): left = BinOp('-', left, self.parse_multiplicative())
            else: break
        return left

    def parse_multiplicative(self):
        left = self.parse_unary()
        while True:
            if   self.consume_if('STAR'):  left = BinOp('*', left, self.parse_unary())
            elif self.consume_if('SLASH'): left = BinOp('/', left, self.parse_unary())
            elif self.consume_if('MOD'):   left = BinOp('%', left, self.parse_unary())
            else: break
        return left

    def parse_unary(self):
        if self.consume_if('MINUS'):
            return UnaryOp('-', self.parse_unary())
        if self.consume_if('NOT'):
            return UnaryOp('!', self.parse_unary())
        if self.consume_if('AMP'):
            return UnaryOp('&', self.parse_unary())
        if self.consume_if('STAR'):
            return UnaryOp('*', self.parse_unary())
        return self.parse_postfix()

    def parse_postfix(self):
        left = self.parse_primary()
        while True:
            if self.consume_if('INC'):
                left = UnaryOp('post++', left)
            elif self.consume_if('DEC'):
                left = UnaryOp('post--', left)
            else:
                break
        return left

    def parse_primary(self):
        tok = self.peek()

        if tok.type == 'INT_LIT':
            self.advance(); return IntLiteral(tok.value)
        if tok.type == 'FLOAT_LIT':
            self.advance(); return FloatLiteral(tok.value)
        if tok.type == 'CHAR_LIT':
            self.advance(); return CharLiteral(tok.value)
        if tok.type == 'STRING_LIT':
            self.advance(); return StringLiteral(tok.value)

        if tok.type == 'IDENT':
            self.advance()
            # Function call?
            if self.consume_if('LPAREN'):
                args = []
                if not self.match('RPAREN'):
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

        raise ParseError(
            f"Line {tok.line}: unexpected token {tok.type} ({tok.value!r})"
        )


# ─── Convenience entry point ──────────────────────────────────────────────────

def parse(source: str) -> Program:
    tokens = tokenize(source)
    return Parser(tokens).parse()


# ─── Quick test ───────────────────────────────────────────────────────────────

if __name__ == '__main__':
    import ast as _ast

    src = """
    int add(int a, int b) {
        return a + b;
    }

    int main() {
        int x = 5 + 3;
        int y = add(x, 2);
        if (y > 6) {
            return y;
        }
        return 0;
    }
    """
    tree = parse(src)
    for decl in tree.declarations:
        print(decl)