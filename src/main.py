#!/usr/bin/env python3
# main.py - Compiler entry point
#
# Usage:
#   python3 main.py file.c            -> x86-64 assembly
#   python3 main.py file.c --tokens   -> token stream
#   python3 main.py file.c -o out.s   -> write assembly to file

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexer    import tokenize, LexerError
from parser   import parse,    ParseError
from semantic import analyze,  SemanticError
from codegen  import CodeGen


def main():
    args = sys.argv[1:]
    if not args:
        print("Usage: python3 main.py <file.c> [--tokens | -o out.s]")
        sys.exit(0)

    source_file  = args[0]
    print_tokens = '--tokens' in args
    output_file  = args[args.index('-o') + 1] if '-o' in args else None

    if not os.path.exists(source_file):
        print(f"Error: file not found: {source_file}")
        sys.exit(1)

    source = open(source_file).read()

    # Phase 1 — Lex
    try:
        tokens = tokenize(source)
    except LexerError as e:
        print(f"[Lexer error] {e}"); sys.exit(1)

    if print_tokens:
        for t in tokens:
            print(t)
        return

    # Phase 2 — Parse
    try:
        from parser import Parser
        tree = Parser(tokens).parse()
    except ParseError as e:
        print(f"[Parse error] {e}"); sys.exit(1)

    # Phase 3 — Semantic analysis
    try:
        analyze(tree)
    except SemanticError as e:
        print(f"[Semantic error] {e}"); sys.exit(1)

    # Phase 4 — Code generation
    asm = CodeGen().generate(tree)

    if output_file:
        open(output_file, 'w').write(asm)
        print(f"Written to {output_file}")
    else:
        print(asm)


if __name__ == '__main__':
    main()