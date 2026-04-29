# optimizer.py - Simple IR optimization passes
#
# Passes implemented:
#   1. Constant folding  — evaluate constant expressions at compile time
#   2. Dead code elim    — remove instructions after unconditional jumps/returns
#   3. Copy propagation  — replace uses of t1 when we know t1 = t2
#   4. Algebraic simp    — x+0, x*1, x*0, etc.

from src.ir_gen import generate_ir


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _is_const(v) -> bool:
    return isinstance(v, (int, float))

def _eval_binop(op: str, l, r):
    """Evaluate a binary operation on two constants. Returns None if not applicable."""
    if not (_is_const(l) and _is_const(r)):
        return None
    try:
        return {
            '+':  lambda: l + r,
            '-':  lambda: l - r,
            '*':  lambda: l * r,
            '/':  lambda: l // r if isinstance(l, int) and isinstance(r, int) else l / r,
            '%':  lambda: l % r,
            '==': lambda: int(l == r),
            '!=': lambda: int(l != r),
            '<':  lambda: int(l < r),
            '>':  lambda: int(l > r),
            '<=': lambda: int(l <= r),
            '>=': lambda: int(l >= r),
            '&&': lambda: int(bool(l) and bool(r)),
            '||': lambda: int(bool(l) or bool(r)),
        }[op]()
    except (KeyError, ZeroDivisionError):
        return None

def _eval_unary(op: str, v):
    if not _is_const(v):
        return None
    return {'-': lambda: -v, '!': lambda: int(not v)}.get(op, lambda: None)()


# ─── Pass 1: Constant folding ─────────────────────────────────────────────────

def constant_folding(instructions: list[tuple]) -> list[tuple]:
    """
    Replace binop/unary instructions where all operands are known constants
    with a simple assign.  Also tracks the current known values of temporaries.
    """
    consts: dict[str, int | float] = {}
    result = []

    for instr in instructions:
        op = instr[0]

        if op == 'assign':
            _, dest, src = instr
            val = consts.get(src, src) if isinstance(src, str) else src
            consts[dest] = val
            result.append(('assign', dest, val))

        elif op == 'binop':
            _, dest, bop, left, right = instr
            l = consts.get(left, left)   if isinstance(left,  str) else left
            r = consts.get(right, right) if isinstance(right, str) else right

            # Algebraic simplifications
            folded = _eval_binop(bop, l, r)
            if folded is None:
                # x + 0, x - 0, x * 1, x / 1
                if bop in ('+', '-') and r == 0:       folded = l
                elif bop == '+' and l == 0:             folded = r
                elif bop in ('*', '/') and r == 1:      folded = l
                elif bop == '*' and l == 1:             folded = r
                elif bop == '*' and (l == 0 or r == 0): folded = 0

            if folded is not None:
                consts[dest] = folded
                result.append(('assign', dest, folded))
            else:
                consts.pop(dest, None)
                result.append(instr)

        elif op == 'unary':
            _, dest, uop, src = instr
            v = consts.get(src, src) if isinstance(src, str) else src
            folded = _eval_unary(uop, v)
            if folded is not None:
                consts[dest] = folded
                result.append(('assign', dest, folded))
            else:
                consts.pop(dest, None)
                result.append(instr)

        elif op in ('func_begin', 'func_end', 'label'):
            # Clear constants at label/function boundaries
            consts.clear()
            result.append(instr)

        else:
            # For other instructions, substitute known constants in operands
            if op == 'cjump':
                _, cond, tl, fl = instr
                cond = consts.get(cond, cond) if isinstance(cond, str) else cond
                result.append(('cjump', cond, tl, fl))
            elif op == 'return':
                _, val = instr
                if isinstance(val, str):
                    val = consts.get(val, val)
                result.append(('return', val))
            elif op == 'param':
                _, src = instr
                src = consts.get(src, src) if isinstance(src, str) else src
                result.append(('param', src))
            else:
                result.append(instr)

    return result


# ─── Pass 2: Dead code elimination ────────────────────────────────────────────

def dead_code_elimination(instructions: list[tuple]) -> list[tuple]:
    """
    Remove instructions that follow an unconditional jump or return
    (up to the next label), since they can never be executed.
    """
    result = []
    skip   = False

    for instr in instructions:
        op = instr[0]

        if op == 'label':
            skip = False        # a label is always reachable (could be jumped to)

        if not skip:
            result.append(instr)

        if op in ('jump', 'return') and op != 'label':
            skip = True         # unreachable until next label

    return result


# ─── Pass 3: Copy propagation ─────────────────────────────────────────────────

def copy_propagation(instructions: list[tuple]) -> list[tuple]:
    """
    If we see  t1 = t2  (a copy of one temp to another), replace later uses
    of t1 with t2 directly.
    """
    copies: dict[str, str] = {}
    result = []

    def resolve(v):
        while isinstance(v, str) and v in copies:
            v = copies[v]
        return v

    for instr in instructions:
        op = instr[0]

        if op == 'assign':
            _, dest, src = instr
            src = resolve(src)
            if isinstance(src, str) and src != dest:
                copies[dest] = src
            else:
                copies.pop(dest, None)
            result.append(('assign', dest, src))

        elif op == 'binop':
            _, dest, bop, left, right = instr
            copies.pop(dest, None)
            result.append(('binop', dest, bop, resolve(left), resolve(right)))

        elif op == 'unary':
            _, dest, uop, src = instr
            copies.pop(dest, None)
            result.append(('unary', dest, uop, resolve(src)))

        elif op == 'cjump':
            _, cond, tl, fl = instr
            result.append(('cjump', resolve(cond), tl, fl))

        elif op == 'return':
            _, val = instr
            result.append(('return', resolve(val) if val is not None else None))

        elif op == 'param':
            _, src = instr
            result.append(('param', resolve(src)))

        elif op in ('func_begin', 'func_end', 'label'):
            copies.clear()
            result.append(instr)

        else:
            result.append(instr)

    return result


# ─── Run all passes ───────────────────────────────────────────────────────────

def optimize(instructions: list[tuple]) -> list[tuple]:
    """Run all optimization passes in sequence."""
    ir = instructions
    ir = constant_folding(ir)
    ir = copy_propagation(ir)
    ir = dead_code_elimination(ir)
    # Second round picks up newly simplified copies
    ir = constant_folding(ir)
    ir = dead_code_elimination(ir)
    return ir


# ─── Quick test ───────────────────────────────────────────────────────────────

if __name__ == '__main__':
    from src.parser import parse
    from src.ir_gen  import generate_ir, pretty_print

    src = """
    int main() {
        int x = 5 + 3;
        int y = x * 1;
        int z = y + 0;
        return z;
    }
    """
    tree = parse(src)
    ir   = generate_ir(tree)
    print("=== Before optimization ===")
    print(pretty_print(ir))

    opt = optimize(ir)
    print("\n=== After optimization ===")
    print(pretty_print(opt))