#!/usr/bin/env python3
# main.py - C Compiler entry point
#
# Usage:
#   python main.py source.c              → prints x86-64 assembly
#   python main.py source.c -o out.s     → writes assembly to file
#   python main.py source.c --ir         → print IR instead of assembly
#   python main.py source.c --tokens     → print tokens only
#   python main.py source.c --ast        → print AST only
#   python main.py source.c --no-opt     → skip optimizer

import sys
import os

# Make sure all our modules are importable from this directory
sys.path.insert(0, os.path.dirname(__file__))

from src.lexer    import tokenize, LexerError
from src.parser   import parse,    ParseError
from src.semantic import analyze,  SemanticError
from src.ir_gen   import generate_ir, pretty_print as ir_pretty
from src.optimizer import optimize
from src.codegen  import CodeGen


def compile_source(
    source:      str,
    *,
    print_tokens: bool = False,
    print_ast:    bool = False,
    print_ir:     bool = False,
    run_optimizer: bool = True,
) -> str:
    """
    Full compilation pipeline.
    Returns x86-64 assembly as a string (unless an earlier flag short-circuits).
    """

    # ── Phase 1: Lex ──────────────────────────────────────────────────────────
    try:
        tokens = tokenize(source)
    except LexerError as e:
        print(f"[Lexer error] {e}", file=sys.stderr)
        sys.exit(1)

    if print_tokens:
        for tok in tokens:
            print(tok)
        return ''

    # ── Phase 2: Parse ────────────────────────────────────────────────────────
    try:
        from src.parser import Parser
        ast = Parser(tokens).parse()
    except ParseError as e:
        print(f"[Parse error] {e}", file=sys.stderr)
        sys.exit(1)

    if print_ast:
        for decl in ast.declarations:
            _print_ast(decl, 0)
        return ''

    # ── Phase 3: Semantic analysis ────────────────────────────────────────────
    try:
        analyze(ast)
    except SemanticError as e:
        print(f"[Semantic error] {e}", file=sys.stderr)
        sys.exit(1)

    # ── Phase 4: IR generation ────────────────────────────────────────────────
    ir = generate_ir(ast)

    # ── Phase 5: Optimization ─────────────────────────────────────────────────
    if run_optimizer:
        ir = optimize(ir)

    if print_ir:
        print(ir_pretty(ir))
        return ''

    # ── Phase 6: Code generation ──────────────────────────────────────────────
    gen = CodeGen()
    asm = gen.generate(ir)
    return asm


# ─── Simple AST pretty-printer ────────────────────────────────────────────────

def _print_ast(node, depth: int):
    indent = '  ' * depth
    from src.ast_nodes import (
        Program, FuncDecl, VarDecl, Block,
        IfStmt, WhileStmt, ForStmt, ReturnStmt, ExprStmt,
        BinOp, UnaryOp, Assign, Var,
        IntLiteral, FloatLiteral, CharLiteral, StringLiteral, FuncCall,
    )

    if isinstance(node, FuncDecl):
        print(f"{indent}FuncDecl: {node.return_type} {node.name}({node.params})")
        _print_ast(node.body, depth + 1)
    elif isinstance(node, VarDecl):
        print(f"{indent}VarDecl: {node.var_type} {node.name}", end='')
        if node.init: print(f" = ...", end='')
        print()
    elif isinstance(node, Block):
        print(f"{indent}Block:")
        for s in node.stmts: _print_ast(s, depth + 1)
    elif isinstance(node, IfStmt):
        print(f"{indent}If:")
        _print_ast(node.condition,  depth + 1)
        _print_ast(node.then_branch, depth + 1)
        if node.else_branch: _print_ast(node.else_branch, depth + 1)
    elif isinstance(node, WhileStmt):
        print(f"{indent}While:")
        _print_ast(node.condition, depth + 1)
        _print_ast(node.body, depth + 1)
    elif isinstance(node, ReturnStmt):
        print(f"{indent}Return:")
        if node.value: _print_ast(node.value, depth + 1)
    elif isinstance(node, ExprStmt):
        _print_ast(node.expr, depth)
    elif isinstance(node, BinOp):
        print(f"{indent}BinOp({node.op}):")
        _print_ast(node.left,  depth + 1)
        _print_ast(node.right, depth + 1)
    elif isinstance(node, Assign):
        print(f"{indent}Assign({node.name}):")
        _print_ast(node.value, depth + 1)
    elif isinstance(node, FuncCall):
        print(f"{indent}Call({node.name}):")
        for a in node.args: _print_ast(a, depth + 1)
    else:
        print(f"{indent}{node}")


# ─── CLI ──────────────────────────────────────────────────────────────────────

def main():
    args = sys.argv[1:]

    if not args or args[0] in ('-h', '--help'):
        print(__doc__)
        print("""
Options:
  -o <file>     Write assembly output to file (default: stdout)
  --tokens      Stop after lexing, print tokens
  --ast         Stop after parsing, print AST
  --ir          Stop after IR generation, print IR
  --no-opt      Skip optimizer
  -h, --help    Show this help
""")
        sys.exit(0)

    source_file   = args[0]
    output_file   = None
    print_tokens  = '--tokens' in args
    print_ast     = '--ast'    in args
    print_ir      = '--ir'     in args
    run_optimizer = '--no-opt' not in args

    if '-o' in args:
        idx         = args.index('-o')
        output_file = args[idx + 1]

    if not os.path.exists(source_file):
        print(f"Error: file not found: {source_file}", file=sys.stderr)
        sys.exit(1)

    with open(source_file) as f:
        source = f.read()

    result = compile_source(
        source,
        print_tokens  = print_tokens,
        print_ast     = print_ast,
        print_ir      = print_ir,
        run_optimizer = run_optimizer,
    )

    if result:
        if output_file:
            with open(output_file, 'w') as f:
                f.write(result)
            print(f"Assembly written to {output_file}")
        else:
            print(result)


if __name__ == '__main__':
    main()