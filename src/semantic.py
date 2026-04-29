# semantic.py - Semantic analysis: type checking, scope resolution, symbol table

from src.ast_nodes import *


class SemanticError(Exception):
    pass


# ─── Symbol table ─────────────────────────────────────────────────────────────

class SymbolTable:
    """
    A stack of scopes. Each scope is a dict mapping name → symbol info.
    Symbol info is a dict: {'kind': 'var'|'func', 'type': str, 'params': [...]}
    """

    def __init__(self):
        self.scopes: list[dict] = [{}]  # global scope

    def push(self):
        self.scopes.append({})

    def pop(self):
        self.scopes.pop()

    def declare(self, name: str, info: dict):
        """Declare a name in the current (innermost) scope."""
        current = self.scopes[-1]
        if name in current:
            raise SemanticError(f"'{name}' already declared in this scope")
        current[name] = info

    def lookup(self, name: str) -> dict:
        """Look up a name from innermost to outermost scope."""
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        raise SemanticError(f"Undeclared identifier '{name}'")

    def lookup_current(self, name: str) -> dict | None:
        return self.scopes[-1].get(name)


# ─── Type helpers ─────────────────────────────────────────────────────────────

NUMERIC_TYPES = {'int', 'float', 'double', 'long', 'short', 'char', 'unsigned int'}

def is_numeric(t: str) -> bool:
    return t.strip('*') in NUMERIC_TYPES or t in NUMERIC_TYPES

def wider_type(a: str, b: str) -> str:
    """Return the wider of two numeric types (simplified C promotion rules)."""
    order = ['char', 'short', 'int', 'unsigned int', 'long', 'float', 'double']
    ai = order.index(a) if a in order else 0
    bi = order.index(b) if b in order else 0
    return order[max(ai, bi)]


# ─── Semantic analyzer ────────────────────────────────────────────────────────

class SemanticAnalyzer:
    def __init__(self):
        self.symbols        = SymbolTable()
        self.current_return = None  # return type of the function we're in
        self.errors: list[str] = []

    def error(self, msg: str):
        self.errors.append(msg)

    # ─── Top level ────────────────────────────────────────────────────────────

    def analyze(self, program: Program):
        # First pass: register all function signatures so forward calls work
        for decl in program.declarations:
            if isinstance(decl, FuncDecl):
                self.symbols.declare(decl.name, {
                    'kind':   'func',
                    'type':   decl.return_type,
                    'params': decl.params,
                })

        # Second pass: analyze bodies
        for decl in program.declarations:
            self.visit(decl)

        if self.errors:
            raise SemanticError("Semantic errors:\n" + "\n".join(self.errors))

    # ─── Visitor dispatch ─────────────────────────────────────────────────────

    def visit(self, node) -> str | None:
        method = f"visit_{type(node).__name__}"
        visitor = getattr(self, method, self.generic_visit)
        return visitor(node)

    def generic_visit(self, node):
        raise SemanticError(f"No visitor for {type(node).__name__}")

    # ─── Declarations ─────────────────────────────────────────────────────────

    def visit_Program(self, node: Program):
        for decl in node.declarations:
            self.visit(decl)

    def visit_FuncDecl(self, node: FuncDecl):
        self.current_return = node.return_type
        self.symbols.push()
        for (ptype, pname) in node.params:
            self.symbols.declare(pname, {'kind': 'var', 'type': ptype})
        self.visit(node.body)
        self.symbols.pop()
        self.current_return = None

    def visit_VarDecl(self, node: VarDecl):
        if node.init is not None:
            init_type = self.visit(node.init)
            if init_type and not self._types_compatible(node.var_type, init_type):
                self.error(
                    f"Type mismatch: cannot assign '{init_type}' to '{node.var_type}' "
                    f"variable '{node.name}'"
                )
        self.symbols.declare(node.name, {'kind': 'var', 'type': node.var_type})
        return node.var_type

    # ─── Statements ───────────────────────────────────────────────────────────

    def visit_Block(self, node: Block):
        self.symbols.push()
        for stmt in node.stmts:
            self.visit(stmt)
        self.symbols.pop()

    def visit_IfStmt(self, node: IfStmt):
        cond_type = self.visit(node.condition)
        if cond_type and not is_numeric(cond_type):
            self.error(f"Condition of if must be numeric, got '{cond_type}'")
        self.visit(node.then_branch)
        if node.else_branch:
            self.visit(node.else_branch)

    def visit_WhileStmt(self, node: WhileStmt):
        cond_type = self.visit(node.condition)
        if cond_type and not is_numeric(cond_type):
            self.error(f"Condition of while must be numeric, got '{cond_type}'")
        self.visit(node.body)

    def visit_ForStmt(self, node: ForStmt):
        self.symbols.push()
        if node.init:   self.visit(node.init)
        if node.condition: self.visit(node.condition)
        if node.update:    self.visit(node.update)
        self.visit(node.body)
        self.symbols.pop()

    def visit_ReturnStmt(self, node: ReturnStmt):
        if node.value is None:
            if self.current_return not in (None, 'void'):
                self.error(f"Non-void function must return a value")
        else:
            ret_type = self.visit(node.value)
            if ret_type and self.current_return and \
               not self._types_compatible(self.current_return, ret_type):
                self.error(
                    f"Return type mismatch: function returns '{self.current_return}', "
                    f"got '{ret_type}'"
                )

    def visit_ExprStmt(self, node: ExprStmt):
        self.visit(node.expr)

    # ─── Expressions ──────────────────────────────────────────────────────────

    def visit_Assign(self, node: Assign) -> str:
        sym = self.symbols.lookup(node.name)
        if sym['kind'] != 'var':
            self.error(f"'{node.name}' is not a variable")
        val_type = self.visit(node.value)
        if val_type and not self._types_compatible(sym['type'], val_type):
            self.error(
                f"Cannot assign '{val_type}' to '{sym['type']}' variable '{node.name}'"
            )
        return sym['type']

    def visit_BinOp(self, node: BinOp) -> str:
        lt = self.visit(node.left)
        rt = self.visit(node.right)
        if node.op in ('==', '!=', '<', '>', '<=', '>=', '&&', '||'):
            return 'int'   # comparison always yields int (bool)
        if lt and rt:
            return wider_type(lt, rt)
        return lt or rt or 'int'

    def visit_UnaryOp(self, node: UnaryOp) -> str:
        t = self.visit(node.operand)
        if node.op == '&':
            return (t or 'int') + '*'
        if node.op == '*':
            if t and not t.endswith('*'):
                self.error(f"Cannot dereference non-pointer type '{t}'")
            return t[:-1] if t else 'int'
        return t or 'int'

    def visit_Var(self, node: Var) -> str:
        if node.name in ('__break__', '__continue__'):
            return 'void'
        sym = self.symbols.lookup(node.name)
        return sym['type']

    def visit_FuncCall(self, node: FuncCall) -> str:
        sym = self.symbols.lookup(node.name)
        if sym['kind'] != 'func':
            self.error(f"'{node.name}' is not a function")
            return 'int'
        params = sym['params']
        if len(node.args) != len(params):
            self.error(
                f"Function '{node.name}' expects {len(params)} args, "
                f"got {len(node.args)}"
            )
        for arg, (ptype, _) in zip(node.args, params):
            arg_type = self.visit(arg)
            if arg_type and not self._types_compatible(ptype, arg_type):
                self.error(
                    f"Argument type mismatch in call to '{node.name}': "
                    f"expected '{ptype}', got '{arg_type}'"
                )
        return sym['type']

    def visit_IntLiteral(self, node: IntLiteral) -> str:   return 'int'
    def visit_FloatLiteral(self, node: FloatLiteral) -> str: return 'float'
    def visit_CharLiteral(self, node: CharLiteral) -> str:  return 'char'
    def visit_StringLiteral(self, node: StringLiteral) -> str: return 'char*'

    # ─── Helpers ──────────────────────────────────────────────────────────────

    def _types_compatible(self, target: str, source: str) -> bool:
        """Very simplified C type compatibility check."""
        if target == source:
            return True
        # Numeric promotions are all OK for now
        if is_numeric(target) and is_numeric(source):
            return True
        # void* is compatible with any pointer
        if target == 'void*' or source == 'void*':
            return True
        return False


# ─── Convenience entry point ──────────────────────────────────────────────────

def analyze(program: Program):
    analyzer = SemanticAnalyzer()
    analyzer.analyze(program)
    return analyzer.symbols


# ─── Quick test ───────────────────────────────────────────────────────────────

if __name__ == '__main__':
    from src.parser import parse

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
    syms = analyze(tree)
    print("Semantic analysis passed!")