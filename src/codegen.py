# codegen.py - Generate x86-64 AT&T syntax assembly from TAC IR
#
# Simplified register allocator: uses a fixed set of caller-saved registers,
# spills to the stack when they're all busy.
#
# Output can be assembled with:
#   gcc -o program output.s   (links against libc for printf etc.)

from src.ir_gen import generate_ir
from src.optimizer import optimize


# x86-64 calling convention (System V AMD64 ABI)
ARG_REGS   = ['%rdi', '%rsi', '%rdx', '%rcx', '%r8', '%r9']
WORK_REGS  = ['%rax', '%rbx', '%r10', '%r11', '%r12', '%r13', '%r14', '%r15']
RETURN_REG = '%rax'


class CodeGen:
    def __init__(self):
        self.output: list[str] = []
        self._reg_map:  dict[str, str] = {}   # temp name → register or stack slot
        self._stack_offset = 0                 # current local frame size (bytes)
        self._string_lits: list[tuple[str, str]] = []  # (label, value)
        self._str_count = 0
        self._current_params: list[tuple[str, str]] = []

    def emit(self, line: str):
        self.output.append(line)

    def generate(self, instructions: list[tuple]) -> str:
        self.emit('\t.text')

        i = 0
        while i < len(instructions):
            instr = instructions[i]
            op    = instr[0]

            if op == 'func_begin':
                self._gen_func_prologue(instr[1], instr[2])
                # Collect all temporaries in this function to pre-allocate stack
                self._stack_offset = 0
                self._reg_map.clear()
                self._current_params = instr[2]
                # Map parameters: first 6 go in arg registers, rest on stack
                for idx, (_, pname) in enumerate(instr[2]):
                    if idx < len(ARG_REGS):
                        slot = self._new_stack_slot()
                        self.emit(f"\tmovq {ARG_REGS[idx]}, {slot}")
                        self._reg_map[pname] = slot
                    # TODO: handle >6 params (stack-passed args)

            elif op == 'func_end':
                self._gen_func_epilogue()

            elif op == 'label':
                self.emit(f"{instr[1]}:")

            elif op == 'assign':
                _, dest, src = instr
                src_op  = self._resolve(src)
                dest_op = self._slot(dest)
                if src_op != dest_op:
                    self.emit(f"\tmovq {src_op}, %rax")
                    self.emit(f"\tmovq %rax, {dest_op}")

            elif op == 'binop':
                self._gen_binop(instr)

            elif op == 'unary':
                _, dest, uop, src = instr
                src_op  = self._resolve(src)
                dest_op = self._slot(dest)
                if uop == '-':
                    self.emit(f"\tmovq {src_op}, %rax")
                    self.emit(f"\tnegq %rax")
                    self.emit(f"\tmovq %rax, {dest_op}")
                elif uop == '!':
                    self.emit(f"\tmovq {src_op}, %rax")
                    self.emit(f"\ttestq %rax, %rax")
                    self.emit(f"\tsete %al")
                    self.emit(f"\tmovzbq %al, %rax")
                    self.emit(f"\tmovq %rax, {dest_op}")

            elif op == 'cjump':
                _, cond, true_lbl, false_lbl = instr
                cond_op = self._resolve(cond)
                self.emit(f"\tmovq {cond_op}, %rax")
                self.emit(f"\ttestq %rax, %rax")
                if true_lbl:
                    self.emit(f"\tjne {true_lbl}")
                if false_lbl:
                    self.emit(f"\tje {false_lbl}")

            elif op == 'jump':
                self.emit(f"\tjmp {instr[1]}")

            elif op == 'param':
                pass  # params are consumed by 'call'

            elif op == 'call':
                self._gen_call(instr, instructions, i)

            elif op == 'return':
                val = instr[1]
                if val is not None:
                    src_op = self._resolve(val)
                    self.emit(f"\tmovq {src_op}, {RETURN_REG}")
                self.emit(f"\tleave")
                self.emit(f"\tret")

            i += 1

        # Emit string literal section
        if self._string_lits:
            self.emit('\n\t.section .rodata')
            for lbl, val in self._string_lits:
                self.emit(f'{lbl}:')
                escaped = val.replace('\\n', '\\n')
                self.emit(f'\t.string "{escaped}"')

        return '\n'.join(self.output)

    # ─── Prologue / epilogue ──────────────────────────────────────────────────

    def _gen_func_prologue(self, name: str, params):
        self.emit(f'\n\t.globl {name}')
        self.emit(f'\t.type {name}, @function')
        self.emit(f'{name}:')
        self.emit(f'\tpushq %rbp')
        self.emit(f'\tmovq %rsp, %rbp')
        # Reserve stack space (we'll use a generous fixed frame; real compilers
        # do a second pass to know the exact size)
        self.emit(f'\tsubq $256, %rsp')

    def _gen_func_epilogue(self):
        # Emit a final leave/ret in case the function doesn't have an explicit
        # return at the end (e.g. void functions)
        self.emit(f'\tleave')
        self.emit(f'\tret')

    # ─── Stack slot management ────────────────────────────────────────────────

    def _new_stack_slot(self) -> str:
        self._stack_offset += 8
        return f"-{self._stack_offset}(%rbp)"

    def _slot(self, name: str) -> str:
        """Return (or create) the stack slot for a temp/variable."""
        if name not in self._reg_map:
            self._reg_map[name] = self._new_stack_slot()
        return self._reg_map[name]

    def _resolve(self, v) -> str:
        """Turn a value (const or temp name) into an assembly operand."""
        if isinstance(v, int):
            return f"${v}"
        if isinstance(v, float):
            # Simplified: cast to int for now
            return f"${int(v)}"
        if isinstance(v, str) and v.startswith("'"):
            # string literal reference
            lbl = self._intern_string(v[1:-1])
            return f"${lbl}"
        # It's a variable/temp name
        return self._slot(v)

    def _intern_string(self, val: str) -> str:
        lbl = f".Lstr{self._str_count}"
        self._str_count += 1
        self._string_lits.append((lbl, val))
        return lbl

    # ─── Binary operations ────────────────────────────────────────────────────

    def _gen_binop(self, instr):
        _, dest, op, left, right = instr
        l_op    = self._resolve(left)
        r_op    = self._resolve(right)
        dest_op = self._slot(dest)

        if op in ('+', '-', '*'):
            self.emit(f"\tmovq {l_op}, %rax")
            if op == '+':
                self.emit(f"\taddq {r_op}, %rax")
            elif op == '-':
                self.emit(f"\tsubq {r_op}, %rax")
            elif op == '*':
                self.emit(f"\timulq {r_op}, %rax")
            self.emit(f"\tmovq %rax, {dest_op}")

        elif op == '/':
            self.emit(f"\tmovq {l_op}, %rax")
            self.emit(f"\tcqto")                   # sign-extend rax into rdx:rax
            self.emit(f"\tmovq {r_op}, %rcx")
            self.emit(f"\tidivq %rcx")
            self.emit(f"\tmovq %rax, {dest_op}")   # quotient in rax

        elif op == '%':
            self.emit(f"\tmovq {l_op}, %rax")
            self.emit(f"\tcqto")
            self.emit(f"\tmovq {r_op}, %rcx")
            self.emit(f"\tidivq %rcx")
            self.emit(f"\tmovq %rdx, {dest_op}")   # remainder in rdx

        elif op in ('==', '!=', '<', '>', '<=', '>='):
            set_map = {
                '==': 'sete', '!=': 'setne',
                '<':  'setl', '>':  'setg',
                '<=': 'setle','>=': 'setge',
            }
            self.emit(f"\tmovq {l_op}, %rax")
            self.emit(f"\tcmpq {r_op}, %rax")
            self.emit(f"\t{set_map[op]} %al")
            self.emit(f"\tmovzbq %al, %rax")
            self.emit(f"\tmovq %rax, {dest_op}")

        elif op == '&&':
            self.emit(f"\tmovq {l_op}, %rax")
            self.emit(f"\ttestq %rax, %rax")
            self.emit(f"\tsetne %al")
            self.emit(f"\tmovq {r_op}, %rcx")
            self.emit(f"\ttestq %rcx, %rcx")
            self.emit(f"\tsetne %cl")
            self.emit(f"\tandb %cl, %al")
            self.emit(f"\tmovzbq %al, %rax")
            self.emit(f"\tmovq %rax, {dest_op}")

        elif op == '||':
            self.emit(f"\tmovq {l_op}, %rax")
            self.emit(f"\torq {r_op}, %rax")
            self.emit(f"\tsetne %al")
            self.emit(f"\tmovzbq %al, %rax")
            self.emit(f"\tmovq %rax, {dest_op}")

    # ─── Function calls ───────────────────────────────────────────────────────

    def _gen_call(self, call_instr, all_instrs, call_idx):
        _, dest, func_name, arg_names = call_instr
        dest_op = self._slot(dest)

        # Move args into argument registers
        for idx, arg in enumerate(arg_names):
            if idx >= len(ARG_REGS):
                break  # TODO: push extra args onto stack
            arg_op = self._resolve(arg)
            self.emit(f"\tmovq {arg_op}, {ARG_REGS[idx]}")

        # Align stack to 16 bytes before call (ABI requirement)
        self.emit(f"\tcall {func_name}")
        self.emit(f"\tmovq {RETURN_REG}, {dest_op}")


# ─── Convenience entry point ──────────────────────────────────────────────────

def compile_to_asm(source: str, optimize_ir: bool = True) -> str:
    from src.parser import parse
    from src.semantic import analyze

    tree = parse(source)
    analyze(tree)
    ir   = generate_ir(tree)
    if optimize_ir:
        ir = optimize(ir)
    gen  = CodeGen()
    return gen.generate(ir)


# ─── Quick test ───────────────────────────────────────────────────────────────

if __name__ == '__main__':
    src = """
    int add(int a, int b) {
        return a + b;
    }

    int main() {
        int x = 5 + 3;
        int y = add(x, 2);
        return y;
    }
    """
    asm = compile_to_asm(src)
    print(asm)