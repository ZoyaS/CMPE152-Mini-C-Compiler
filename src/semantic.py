# semantic.py - Type checking and symbol table

from ast_nodes import *


class SemanticError(Exception):
    pass


class SymbolTable:
    def __init__(self):
        self.scopes = [{}]

    def push(self):
        self.scopes.append({})

    def pop(self):
        self.scopes.pop()

    def declare(self, name, info):
        if name in self.scopes[-1]:
            raise SemanticError(f"'{name}' already declared in this scope")
        self.scopes[-1][name] = info

    def lookup(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        raise SemanticError(f"Undeclared identifier '{name}'")


NUMERIC = {'int', 'float', 'char'}

def compatible(a, b):
    return a == b or (a in NUMERIC and b in NUMERIC)


class Analyzer:
    def __init__(self):
        self.symbols     = SymbolTable()
        self.return_type = None
        self.errors      = []

    def error(self, msg):
        self.errors.append(msg)

    def analyze(self, program):
        for decl in program.declarations:
            if isinstance(decl, FuncDecl):
                self.symbols.declare(decl.name, {
                    'kind': 'func',
                    'type': decl.return_type,
                    'params': decl.params,
                })
        for decl in program.declarations:
            self.visit(decl)
        if self.errors:
            raise SemanticError("Errors:\n" + "\n".join(self.errors))

    def visit(self, node):
        return getattr(self, f'visit_{type(node).__name__}', self.noop)(node)

    def noop(self, node):
        pass

    def visit_FuncDecl(self, node):
        self.return_type = node.return_type
        self.symbols.push()
        for typ, name in node.params:
            self.symbols.declare(name, {'kind': 'var', 'type': typ})
        self.visit(node.body)
        self.symbols.pop()
        self.return_type = None

    def visit_VarDecl(self, node):
        if node.init:
            t = self.visit(node.init)
            if t and not compatible(node.var_type, t):
                self.error(f"Type mismatch: cannot assign '{t}' to '{node.var_type}'")
        self.symbols.declare(node.name, {'kind': 'var', 'type': node.var_type})

    def visit_Block(self, node):
        self.symbols.push()
        for s in node.stmts:
            self.visit(s)
        self.symbols.pop()

    def visit_IfStmt(self, node):
        self.visit(node.condition)
        self.visit(node.then_branch)
        if node.else_branch:
            self.visit(node.else_branch)

    def visit_WhileStmt(self, node):
        self.visit(node.condition)
        self.visit(node.body)

    def visit_ForStmt(self, node):
        self.symbols.push()
        if node.init:      self.visit(node.init)
        if node.condition: self.visit(node.condition)
        if node.update:    self.visit(node.update)
        self.visit(node.body)
        self.symbols.pop()

    def visit_PrintStmt(self, node):
        self.visit(node.value)

    def visit_ReturnStmt(self, node):
        if node.value:
            t = self.visit(node.value)
            if t and self.return_type and not compatible(self.return_type, t):
                self.error(f"Return type mismatch: expected '{self.return_type}', got '{t}'")

    def visit_ExprStmt(self, node):
        self.visit(node.expr)

    def visit_Assign(self, node):
        sym = self.symbols.lookup(node.name)
        t   = self.visit(node.value)
        if t and not compatible(sym['type'], t):
            self.error(f"Cannot assign '{t}' to '{sym['type']}'")
        return sym['type']

    def visit_BinOp(self, node):
        l = self.visit(node.left)
        r = self.visit(node.right)
        if node.op in ('==', '!=', '<', '>', '<=', '>=', '&&', '||'):
            return 'int'
        return l or r or 'int'

    def visit_UnaryOp(self, node):
        return self.visit(node.operand) or 'int'

    def visit_Var(self, node):
        return self.symbols.lookup(node.name)['type']

    def visit_FuncCall(self, node):
        sym = self.symbols.lookup(node.name)
        if sym['kind'] != 'func':
            self.error(f"'{node.name}' is not a function")
            return 'int'
        if len(node.args) != len(sym['params']):
            self.error(f"'{node.name}' expects {len(sym['params'])} args, got {len(node.args)}")
        for arg in node.args:
            self.visit(arg)
        return sym['type']

    def visit_IntLiteral(self, node):    return 'int'
    def visit_FloatLiteral(self, node):  return 'float'
    def visit_CharLiteral(self, node):   return 'char'
    def visit_StringLiteral(self, node): return 'char*'


def analyze(program):
    a = Analyzer()
    a.analyze(program)
    return a.symbols