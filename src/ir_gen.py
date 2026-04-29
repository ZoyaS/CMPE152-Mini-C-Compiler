# ir_gen.py - Generate three-address code (TAC) IR from AST
#
# Each instruction is a tuple, one of:
#   ('assign',  dest, src)               dest = src
#   ('binop',   dest, op, left, right)   dest = left op right
#   ('unary',   dest, op, src)           dest = op src
#   ('copy',    dest, src)               dest = src  (alias for clarity)
#   ('label',   name)                    label:
#   ('jump',    label)                   goto label
#   ('cjump',   cond, true_lbl, false_lbl)  if cond goto true_lbl else false_lbl
#   ('call',    dest, func, [args])      dest = func(args)   (dest may be None)
#   ('param',   src)                     push param
#   ('return',  src | None)              return src
#   ('func_begin', name, params)         function entry
#   ('func_end', name)                   function exit

from src.ast_nodes import *


class IRGen:
    def __init__(self):
        self.instructions: list[tuple] = []
        self._temp_count  = 0
        self._label_count = 0

    # ─── Helpers ──────────────────────────────────────────────────────────────

    def new_temp(self) -> str:
        t = f"t{self._temp_count}"
        self._temp_count += 1
        return t

    def new_label(self, hint: str = 'L') -> str:
        lbl = f"{hint}{self._label_count}"
        self._label_count += 1
        return lbl

    def emit(self, *instr):
        self.instructions.append(instr)

    # ─── Top level ────────────────────────────────────────────────────────────

    def generate(self, program: Program) -> list[tuple]:
        for decl in program.declarations:
            self.gen(decl)
        return self.instructions

    # ─── Visitor dispatch ─────────────────────────────────────────────────────

    def gen(self, node) -> str | None:
        method = f"gen_{type(node).__name__}"
        visitor = getattr(self, method, None)
        if visitor is None:
            raise NotImplementedError(f"No IR gen for {type(node).__name__}")
        return visitor(node)

    # ─── Declarations ─────────────────────────────────────────────────────────

    def gen_Program(self, node: Program):
        for decl in node.declarations:
            self.gen(decl)

    def gen_FuncDecl(self, node: FuncDecl):
        self.emit('func_begin', node.name, node.params)
        self.gen(node.body)
        # Implicit return for void functions
        self.emit('return', None)
        self.emit('func_end', node.name)

    def gen_VarDecl(self, node: VarDecl):
        if node.init is not None:
            src = self.gen(node.init)
            self.emit('assign', node.name, src)
        # If no initializer, variable is declared but not assigned

    # ─── Statements ───────────────────────────────────────────────────────────

    def gen_Block(self, node: Block):
        for stmt in node.stmts:
            self.gen(stmt)

    def gen_ExprStmt(self, node: ExprStmt):
        self.gen(node.expr)

    def gen_IfStmt(self, node: IfStmt):
        cond = self.gen(node.condition)
        else_lbl = self.new_label('else')
        end_lbl  = self.new_label('endif')

        self.emit('cjump', cond, None, else_lbl)  # if false → else
        self.gen(node.then_branch)
        self.emit('jump', end_lbl)
        self.emit('label', else_lbl)
        if node.else_branch:
            self.gen(node.else_branch)
        self.emit('label', end_lbl)

    def gen_WhileStmt(self, node: WhileStmt):
        top_lbl  = self.new_label('while')
        body_lbl = self.new_label('wbody')
        end_lbl  = self.new_label('wend')

        self.emit('label', top_lbl)
        cond = self.gen(node.condition)
        self.emit('cjump', cond, body_lbl, end_lbl)
        self.emit('label', body_lbl)
        self.gen(node.body)
        self.emit('jump', top_lbl)
        self.emit('label', end_lbl)

    def gen_ForStmt(self, node: ForStmt):
        top_lbl = self.new_label('for')
        end_lbl = self.new_label('forend')

        if node.init:
            self.gen(node.init)
        self.emit('label', top_lbl)
        if node.condition:
            cond = self.gen(node.condition)
            self.emit('cjump', cond, None, end_lbl)
        self.gen(node.body)
        if node.update:
            self.gen(node.update)
        self.emit('jump', top_lbl)
        self.emit('label', end_lbl)

    def gen_ReturnStmt(self, node: ReturnStmt):
        val = self.gen(node.value) if node.value else None
        self.emit('return', val)

    # ─── Expressions ──────────────────────────────────────────────────────────

    def gen_Assign(self, node: Assign) -> str:
        src = self.gen(node.value)
        self.emit('assign', node.name, src)
        return node.name

    def gen_BinOp(self, node: BinOp) -> str:
        left  = self.gen(node.left)
        right = self.gen(node.right)
        dest  = self.new_temp()
        self.emit('binop', dest, node.op, left, right)
        return dest

    def gen_UnaryOp(self, node: UnaryOp) -> str:
        src  = self.gen(node.operand)
        dest = self.new_temp()
        self.emit('unary', dest, node.op, src)
        return dest

    def gen_Var(self, node: Var) -> str:
        return node.name

    def gen_IntLiteral(self, node: IntLiteral) -> str:
        dest = self.new_temp()
        self.emit('assign', dest, node.value)
        return dest

    def gen_FloatLiteral(self, node: FloatLiteral) -> str:
        dest = self.new_temp()
        self.emit('assign', dest, node.value)
        return dest

    def gen_CharLiteral(self, node: CharLiteral) -> str:
        dest = self.new_temp()
        self.emit('assign', dest, ord(node.value))
        return dest

    def gen_StringLiteral(self, node: StringLiteral) -> str:
        dest = self.new_temp()
        self.emit('assign', dest, repr(node.value))
        return dest

    def gen_FuncCall(self, node: FuncCall) -> str:
        arg_temps = [self.gen(a) for a in node.args]
        for a in arg_temps:
            self.emit('param', a)
        dest = self.new_temp()
        self.emit('call', dest, node.name, arg_temps)
        return dest


# ─── Pretty printer ───────────────────────────────────────────────────────────

def pretty_print(instructions: list[tuple]) -> str:
    lines = []
    for instr in instructions:
        op = instr[0]
        if op == 'func_begin':
            params = ', '.join(f"{t} {n}" for t, n in instr[2])
            lines.append(f"\n--- func {instr[1]}({params}) ---")
        elif op == 'func_end':
            lines.append(f"--- end {instr[1]} ---\n")
        elif op == 'label':
            lines.append(f"  {instr[1]}:")
        elif op == 'assign':
            lines.append(f"    {instr[1]} = {instr[2]}")
        elif op == 'binop':
            lines.append(f"    {instr[1]} = {instr[3]} {instr[2]} {instr[4]}")
        elif op == 'unary':
            lines.append(f"    {instr[1]} = {instr[2]}{instr[3]}")
        elif op == 'cjump':
            if instr[2]:
                lines.append(f"    if {instr[1]} goto {instr[2]} else {instr[3]}")
            else:
                lines.append(f"    if not {instr[1]} goto {instr[3]}")
        elif op == 'jump':
            lines.append(f"    goto {instr[1]}")
        elif op == 'return':
            lines.append(f"    return {instr[1]}")
        elif op == 'param':
            lines.append(f"    param {instr[1]}")
        elif op == 'call':
            lines.append(f"    {instr[1]} = call {instr[2]}({', '.join(instr[3])})")
        else:
            lines.append(f"    {instr}")
    return '\n'.join(lines)


# ─── Convenience entry point ──────────────────────────────────────────────────

def generate_ir(program: Program) -> list[tuple]:
    gen = IRGen()
    return gen.generate(program)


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
    ir   = generate_ir(tree)
    print(pretty_print(ir))