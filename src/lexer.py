# lexer.py - Tokenizes C source code

import re

KEYWORDS = {
    'int', 'float', 'char', 'void',
    'if', 'else', 'while', 'for', 'return',
    'break', 'continue',
}

TOKEN_PATTERNS = [
    (r'[ \t\r\n]+',         None),
    (r'//[^\n]*',           None),
    (r'/\*.*?\*/',          None),
    (r'\d+\.\d*|\.\d+',    'FLOAT_LIT'),
    (r'\d+',                'INT_LIT'),
    (r"'\\?.'",             'CHAR_LIT'),
    (r'"[^"]*"',            'STRING_LIT'),
    (r'[a-zA-Z_]\w*',      'IDENT'),
    (r'==',                 'EQ'),
    (r'!=',                 'NEQ'),
    (r'<=',                 'LEQ'),
    (r'>=',                 'GEQ'),
    (r'&&',                 'AND'),
    (r'\|\|',               'OR'),
    (r'\+\+',               'INC'),
    (r'--',                 'DEC'),
    (r'<',                  'LT'),
    (r'>',                  'GT'),
    (r'=',                  'ASSIGN'),
    (r'\+',                 'PLUS'),
    (r'-',                  'MINUS'),
    (r'\*',                 'STAR'),
    (r'/',                  'SLASH'),
    (r'%',                  'MOD'),
    (r'!',                  'NOT'),
    (r'&',                  'AMP'),
    (r'\(',                 'LPAREN'),
    (r'\)',                 'RPAREN'),
    (r'\{',                 'LBRACE'),
    (r'\}',                 'RBRACE'),
    (r'\[',                 'LBRACKET'),
    (r'\]',                 'RBRACKET'),
    (r';',                  'SEMI'),
    (r',',                  'COMMA'),
]

COMPILED = [
    (re.compile(pat, re.DOTALL), tok)
    for pat, tok in TOKEN_PATTERNS
]


class Token:
    def __init__(self, type_, value, line):
        self.type  = type_
        self.value = value
        self.line  = line

    def __repr__(self):
        return f'Token({self.type}, {self.value!r}, line={self.line})'


class LexerError(Exception):
    pass


def tokenize(source):
    tokens = []
    pos    = 0
    line   = 1

    while pos < len(source):
        matched = False

        for regex, tok_type in COMPILED:
            m = regex.match(source, pos)
            if m:
                text = m.group(0)
                line += text.count('\n')

                if tok_type is not None:
                    actual_type = tok_type
                    if tok_type == 'IDENT' and text in KEYWORDS:
                        actual_type = f'KW_{text.upper()}'

                    value = text
                    if tok_type == 'INT_LIT':
                        value = int(text)
                    elif tok_type == 'FLOAT_LIT':
                        value = float(text)
                    elif tok_type == 'CHAR_LIT':
                        inner = text[1:-1]
                        escapes = {'n':'\n','t':'\t','r':'\r','0':'\0','\\':'\\'}
                        value = escapes.get(inner[1], inner[1]) if inner.startswith('\\') else inner
                    elif tok_type == 'STRING_LIT':
                        value = text[1:-1]

                    tokens.append(Token(actual_type, value, line))

                pos = m.end()
                matched = True
                break

        if not matched:
            raise LexerError(f"Unknown character {source[pos]!r} at line {line}")

    tokens.append(Token('EOF', None, line))
    return tokens