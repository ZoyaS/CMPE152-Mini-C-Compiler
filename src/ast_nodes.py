# ast_nodes.py - AST node classes

class Node:
    pass

class Program(Node):
    def __init__(self, declarations):
        self.declarations = declarations

class FuncDecl(Node):
    def __init__(self, return_type, name, params, body):
        self.return_type = return_type
        self.name = name
        self.params = params
        self.body = body

class VarDecl(Node):
    def __init__(self, var_type, name, init=None):
        self.var_type = var_type
        self.name = name
        self.init = init

class Block(Node):
    def __init__(self, stmts):
        self.stmts = stmts

class IfStmt(Node):
    def __init__(self, condition, then_branch, else_branch=None):
        self.condition = condition
        self.then_branch = then_branch
        self.else_branch = else_branch

class WhileStmt(Node):
    def __init__(self, condition, body):
        self.condition = condition
        self.body = body

class ForStmt(Node):
    def __init__(self, init, condition, update, body):
        self.init = init
        self.condition = condition
        self.update = update
        self.body = body

class ReturnStmt(Node):
    def __init__(self, value=None):
        self.value = value

class ExprStmt(Node):
    def __init__(self, expr):
        self.expr = expr

class PrintStmt(Node):
    def __init__(self, value):
        self.value = value

class BinOp(Node):
    def __init__(self, op, left, right):
        self.op = op
        self.left = left
        self.right = right

class UnaryOp(Node):
    def __init__(self, op, operand):
        self.op = op
        self.operand = operand

class Assign(Node):
    def __init__(self, name, value):
        self.name = name
        self.value = value

class Var(Node):
    def __init__(self, name):
        self.name = name

class IntLiteral(Node):
    def __init__(self, value):
        self.value = value

class FloatLiteral(Node):
    def __init__(self, value):
        self.value = value

class CharLiteral(Node):
    def __init__(self, value):
        self.value = value

class StringLiteral(Node):
    def __init__(self, value):
        self.value = value

class FuncCall(Node):
    def __init__(self, name, args):
        self.name = name
        self.args = args