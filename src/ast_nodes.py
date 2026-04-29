# ast_nodes.py - All AST node classes for the C compiler

class Node:
    """Base class for all AST nodes."""
    pass


# ─── Statements ───────────────────────────────────────────────────────────────

class Program(Node):
    def __init__(self, declarations):
        self.declarations = declarations  # list of FuncDecl | VarDecl

    def __repr__(self):
        return f"Program({self.declarations})"


class FuncDecl(Node):
    def __init__(self, return_type, name, params, body):
        self.return_type = return_type  # str: 'int', 'void', etc.
        self.name = name                # str
        self.params = params            # list of (type, name) tuples
        self.body = body                # Block

    def __repr__(self):
        return f"FuncDecl({self.return_type} {self.name}({self.params}))"


class VarDecl(Node):
    def __init__(self, var_type, name, init=None):
        self.var_type = var_type  # str: 'int', 'char', etc.
        self.name = name          # str
        self.init = init          # expression or None

    def __repr__(self):
        return f"VarDecl({self.var_type} {self.name} = {self.init})"


class Block(Node):
    def __init__(self, stmts):
        self.stmts = stmts  # list of statements

    def __repr__(self):
        return f"Block({self.stmts})"


class IfStmt(Node):
    def __init__(self, condition, then_branch, else_branch=None):
        self.condition = condition
        self.then_branch = then_branch
        self.else_branch = else_branch

    def __repr__(self):
        return f"If({self.condition})"


class WhileStmt(Node):
    def __init__(self, condition, body):
        self.condition = condition
        self.body = body

    def __repr__(self):
        return f"While({self.condition})"


class ForStmt(Node):
    def __init__(self, init, condition, update, body):
        self.init = init
        self.condition = condition
        self.update = update
        self.body = body

    def __repr__(self):
        return f"For(...)"


class ReturnStmt(Node):
    def __init__(self, value=None):
        self.value = value

    def __repr__(self):
        return f"Return({self.value})"


class ExprStmt(Node):
    """A statement that is just an expression (e.g. function call, assignment)."""
    def __init__(self, expr):
        self.expr = expr

    def __repr__(self):
        return f"ExprStmt({self.expr})"


# ─── Expressions ──────────────────────────────────────────────────────────────

class BinOp(Node):
    def __init__(self, op, left, right):
        self.op = op       # str: '+', '-', '*', '/', '==', '<', etc.
        self.left = left
        self.right = right

    def __repr__(self):
        return f"BinOp({self.left} {self.op} {self.right})"


class UnaryOp(Node):
    def __init__(self, op, operand):
        self.op = op          # str: '-', '!', '&', '*'
        self.operand = operand

    def __repr__(self):
        return f"UnaryOp({self.op}{self.operand})"


class Assign(Node):
    def __init__(self, name, value):
        self.name = name    # str (variable name)
        self.value = value  # expression

    def __repr__(self):
        return f"Assign({self.name} = {self.value})"


class Var(Node):
    def __init__(self, name):
        self.name = name

    def __repr__(self):
        return f"Var({self.name})"


class IntLiteral(Node):
    def __init__(self, value):
        self.value = value  # int

    def __repr__(self):
        return f"Int({self.value})"


class FloatLiteral(Node):
    def __init__(self, value):
        self.value = value  # float

    def __repr__(self):
        return f"Float({self.value})"


class CharLiteral(Node):
    def __init__(self, value):
        self.value = value  # str (single char)

    def __repr__(self):
        return f"Char({self.value!r})"


class StringLiteral(Node):
    def __init__(self, value):
        self.value = value  # str

    def __repr__(self):
        return f"String({self.value!r})"


class FuncCall(Node):
    def __init__(self, name, args):
        self.name = name   # str
        self.args = args   # list of expressions

    def __repr__(self):
        return f"Call({self.name}({self.args}))"