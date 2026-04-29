# codegen.py - ARM64 assembly for Apple Silicon (M1/M2/M3)
# Uses a hand-written print_int routine instead of printf

from ast_nodes import *

ARG_REGS = ['x0', 'x1', 'x2', 'x3', 'x4', 'x5']
FRAME    = 512

class CodeGen:
    def __init__(self):
        self.output      = []
        self._slots      = {}
        self._offset     = 0
        self._tmp        = 0
        self._label      = 0
        self._fmt_needed = False

    def emit(self, line):
        self.output.append(line)

    def new_temp(self):
        t = f'__t{self._tmp}'; self._tmp += 1; return t

    def new_label(self, hint='L'):
        l = f'{hint}{self._label}'; self._label += 1; return l

    def slot(self, name):
        if name not in self._slots:
            self._offset += 16
            self._slots[name] = self._offset
        return self._slots[name]

    def load(self, name):
        self.emit(f'\tldr x9, [sp, #{self.slot(name)}]')

    def store(self, name):
        self.emit(f'\tstr x9, [sp, #{self.slot(name)}]')

    def generate(self, program):
        self.emit('\t.text')
        for decl in program.declarations:
            self.gen(decl)
        if self._fmt_needed:
            self._emit_print_int()
        return '\n'.join(self.output)

    def _emit_print_int(self):
        """
        Hand-written ARM64 print_int routine.
        Takes integer in x0, converts to decimal string, writes to stdout.
        No external library calls needed.
        """
        self.emit('\n\t.p2align 2')
        self.emit('_print_int:')
        # Prologue
        self.emit('\tsub sp, sp, #48')
        self.emit('\tstp x29, x30, [sp, #32]')
        self.emit('\tadd x29, sp, #32')
        # x0 = number to print
        # Build digits on stack in reverse, then write
        self.emit('\tmov x1, #10')          # divisor
        self.emit('\tmov x2, sp')           # buffer pointer (start)
        self.emit('\tmov x3, #0')           # digit count
        # Handle zero specially
        self.emit('\tcbnz x0, _pi_nonzero')
        self.emit('\tmov x4, #48')          # ASCII '0'
        self.emit('\tstrb w4, [x2]')
        self.emit('\tmov x3, #1')
        self.emit('\tb _pi_write')
        self.emit('_pi_nonzero:')
        # Handle negative
        self.emit('\tmov x5, #0')           # x5 = negative flag
        self.emit('\tcmp x0, #0')
        self.emit('\tbge _pi_positive')
        self.emit('\tmov x5, #1')
        self.emit('\tneg x0, x0')
        self.emit('_pi_positive:')
        self.emit('_pi_loop:')
        self.emit('\tcbz x0, _pi_done')
        self.emit('\tudiv x4, x0, x1')      # x4 = x0 / 10
        self.emit('\tmsub x6, x4, x1, x0') # x6 = x0 - (x4*10)  remainder
        self.emit('\tadd x6, x6, #48')      # to ASCII
        self.emit('\tstrb w6, [x2, x3]')
        self.emit('\tadd x3, x3, #1')
        self.emit('\tmov x0, x4')
        self.emit('\tb _pi_loop')
        self.emit('_pi_done:')
        # Add minus sign if negative
        self.emit('\tcbz x5, _pi_no_neg')
        self.emit('\tmov x4, #45')          # ASCII '-'
        self.emit('\tstrb w4, [x2, x3]')
        self.emit('\tadd x3, x3, #1')
        self.emit('_pi_no_neg:')
        # Reverse the digits in buffer
        self.emit('\tmov x6, #0')           # left index
        self.emit('\tsub x7, x3, #1')       # right index
        self.emit('_pi_rev:')
        self.emit('\tcmp x6, x7')
        self.emit('\tbge _pi_rev_done')
        self.emit('\tldrb w4, [x2, x6]')
        self.emit('\tldrb w8, [x2, x7]')
        self.emit('\tstrb w8, [x2, x6]')
        self.emit('\tstrb w4, [x2, x7]')
        self.emit('\tadd x6, x6, #1')
        self.emit('\tsub x7, x7, #1')
        self.emit('\tb _pi_rev')
        self.emit('_pi_rev_done:')
        # Add newline
        self.emit('_pi_write:')
        self.emit('\tmov x4, #10')          # newline
        self.emit('\tstrb w4, [x2, x3]')
        self.emit('\tadd x3, x3, #1')
        # write(1, buf, len)  — syscall
        self.emit('\tmov x0, #1')           # fd = stdout
        self.emit('\tmov x1, x2')           # buf
        self.emit('\tmov x2, x3')           # len
        self.emit('\tmov x16, #4')          # macOS write syscall
        self.emit('\tsvc #0x80')
        # Epilogue
        self.emit('\tldp x29, x30, [sp, #32]')
        self.emit('\tadd sp, sp, #48')
        self.emit('\tret')

    def gen(self, node):
        return getattr(self, f'gen_{type(node).__name__}')(node)

    def gen_FuncDecl(self, node):
        self._slots  = {}
        self._offset = 0
        self._tmp    = 0
        self.emit(f'\n\t.globl _{node.name}')
        self.emit(f'\t.p2align 2')
        self.emit(f'_{node.name}:')
        self.emit(f'\tsub sp, sp, #{FRAME}')
        self.emit(f'\tstp x29, x30, [sp, #{FRAME - 16}]')
        self.emit(f'\tadd x29, sp, #{FRAME - 16}')
        for i, (_, pname) in enumerate(node.params):
            if i < len(ARG_REGS):
                self._offset += 16
                self._slots[pname] = self._offset
                self.emit(f'\tstr {ARG_REGS[i]}, [sp, #{self._slots[pname]}]')
        self.gen(node.body)
        self.emit(f'\tldp x29, x30, [sp, #{FRAME - 16}]')
        self.emit(f'\tadd sp, sp, #{FRAME}')
        self.emit(f'\tret')

    def gen_VarDecl(self, node):
        if node.init:
            self.gen_expr(node.init)
            self.store(node.name)
        else:
            self.slot(node.name)

    def gen_Block(self, node):
        for stmt in node.stmts:
            self.gen(stmt)

    def gen_ExprStmt(self, node):
        self.gen_expr(node.expr)

    def gen_IfStmt(self, node):
        else_lbl = self.new_label('else')
        end_lbl  = self.new_label('endif')
        self.gen_expr(node.condition)
        self.emit(f'\tcbz x9, {else_lbl}')
        self.gen(node.then_branch)
        self.emit(f'\tb {end_lbl}')
        self.emit(f'\t.p2align 2')
        self.emit(f'{else_lbl}:')
        if node.else_branch:
            self.gen(node.else_branch)
        self.emit(f'\t.p2align 2')
        self.emit(f'{end_lbl}:')

    def gen_WhileStmt(self, node):
        top_lbl = self.new_label('while')
        end_lbl = self.new_label('wend')
        self.emit(f'\t.p2align 2')
        self.emit(f'{top_lbl}:')
        self.gen_expr(node.condition)
        self.emit(f'\tcbz x9, {end_lbl}')
        self.gen(node.body)
        self.emit(f'\tb {top_lbl}')
        self.emit(f'\t.p2align 2')
        self.emit(f'{end_lbl}:')

    def gen_ForStmt(self, node):
        top_lbl = self.new_label('for')
        end_lbl = self.new_label('fend')
        if node.init:
            self.gen(node.init)
        self.emit(f'\t.p2align 2')
        self.emit(f'{top_lbl}:')
        if node.condition:
            self.gen_expr(node.condition)
            self.emit(f'\tcbz x9, {end_lbl}')
        self.gen(node.body)
        if node.update:
            self.gen_expr(node.update)
        self.emit(f'\tb {top_lbl}')
        self.emit(f'\t.p2align 2')
        self.emit(f'{end_lbl}:')

    def gen_PrintStmt(self, node):
        self._fmt_needed = True
        self.gen_expr(node.value)
        self.emit(f'\tmov x0, x9')
        self.emit(f'\tbl _print_int')

    def gen_ReturnStmt(self, node):
        if node.value:
            self.gen_expr(node.value)
            self.emit(f'\tmov x0, x9')
        else:
            self.emit(f'\tmov x0, #0')
        self.emit(f'\tldp x29, x30, [sp, #{FRAME - 16}]')
        self.emit(f'\tadd sp, sp, #{FRAME}')
        self.emit(f'\tret')

    def gen_expr(self, node):
        return getattr(self, f'expr_{type(node).__name__}')(node)

    def expr_IntLiteral(self, node):
        self.emit(f'\tmov x9, #{node.value}')

    def expr_FloatLiteral(self, node):
        self.emit(f'\tmov x9, #{int(node.value)}')

    def expr_CharLiteral(self, node):
        self.emit(f'\tmov x9, #{ord(node.value)}')

    def expr_Var(self, node):
        self.load(node.name)

    def expr_Assign(self, node):
        self.gen_expr(node.value)
        self.store(node.name)

    def expr_BinOp(self, node):
        self.gen_expr(node.left)
        tmp = self.new_temp()
        self.store(tmp)
        self.gen_expr(node.right)
        self.emit(f'\tmov x10, x9')
        self.load(tmp)
        op = node.op
        if   op == '+': self.emit(f'\tadd x9, x9, x10')
        elif op == '-': self.emit(f'\tsub x9, x9, x10')
        elif op == '*': self.emit(f'\tmul x9, x9, x10')
        elif op == '/': self.emit(f'\tsdiv x9, x9, x10')
        elif op == '%':
            self.emit(f'\tsdiv x11, x9, x10')
            self.emit(f'\tmul  x11, x11, x10')
            self.emit(f'\tsub  x9,  x9,  x11')
        elif op in ('==','!=','<','>','<=','>='):
            self.emit(f'\tcmp x9, x10')
            cset = {'==':'eq','!=':'ne','<':'lt',
                    '>':'gt','<=':'le','>=':'ge'}[op]
            self.emit(f'\tcset x9, {cset}')
        elif op == '&&':
            self.emit(f'\tcmp x9,  #0'); self.emit(f'\tcset x9,  ne')
            self.emit(f'\tcmp x10, #0'); self.emit(f'\tcset x10, ne')
            self.emit(f'\tand x9, x9, x10')
        elif op == '||':
            self.emit(f'\torr x9, x9, x10')
            self.emit(f'\tcmp x9, #0')
            self.emit(f'\tcset x9, ne')

    def expr_UnaryOp(self, node):
        self.gen_expr(node.operand)
        if node.op == '-':
            self.emit(f'\tneg x9, x9')
        elif node.op == '!':
            self.emit(f'\tcmp x9, #0')
            self.emit(f'\tcset x9, eq')

    def expr_FuncCall(self, node):
        for i, arg in enumerate(node.args):
            self.gen_expr(arg)
            if i < len(ARG_REGS):
                self.emit(f'\tmov {ARG_REGS[i]}, x9')
        self.emit(f'\tbl _{node.name}')
        self.emit(f'\tmov x9, x0')


def compile_to_asm(source):
    from parser   import parse
    from semantic import analyze
    tree = parse(source)
    analyze(tree)
    return CodeGen().generate(tree)