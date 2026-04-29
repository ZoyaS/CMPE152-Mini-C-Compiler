# lexer.py - Tokenizes C source code into a stream of tokens

import re

# ─── Token types ──────────────────────────────────────────────────────────────

# Keywords
KEYWORDS = {
    'int', 'float', 'char', 'void', 'double', 'long', 'short',
    'if', 'else', 'while', 'for', 'return', 'break', 'continue',
    'struct', 'typedef', 'sizeof', 'const', 'unsigned', 'signed',
}

# Each token is (pattern, token_type)
# Order matters — longer/more specific patterns first
TOKEN_PATTERNS = [
    (r'[ \t\r\n]+',             None),           # whitespace — skip
    (r'//[^\n]*',               None),           # line comment — skip
    (r'/\*.*?\*/',              None),           # block comment — skip (re.DOTALL)
    (r'\d+\.\d*|\.\d+',        'FLOAT_LIT'),    # float literal
    (r'\d+',                    'INT_LIT'),      # integer literal
    (r"'\\?.'",                 'CHAR_LIT'),     # char literal: 'a' or '\n'
    (r'"[^"]*"',                'STRING_LIT'),   # string literal
    (r'[a-zA-Z_]\w*',          'IDENT'),        # identifier / keyword
    (r'==',                     'EQ'),
    (r'!=',                     'NEQ'),
    (r'<=',                     'LEQ'),
    (r'>=',                     'GEQ'),
    (r'&&',                     'AND'),
    (r'\|\|',                   'OR'),
    (r'\+\+',                   'INC'),
    (r'--',                     'DEC'),
    (r'<',                      'LT'),
    (r'>',                      'GT'),
    (r'=',                      'ASSIGN'),
    (r'\+',                     'PLUS'),
    (r'-',                      'MINUS'),
    (r'\*',                     'STAR'),
    (r'/',                      'SLASH'),
    (r'%',                      'MOD'),
    (r'!',                      'NOT'),
    (r'&',                      'AMP'),
    (r'\(',                     'LPAREN'),
    (r'\)',                     'RPAREN'),
    (r'\{',                     'LBRACE'),
    (r'\}',                     'RBRACE'),
    (r'\[',                     'LBRACKET'),
    (r'\]',                     'RBRACKET'),
    (r';',                      'SEMI'),
    (r',',                      'COMMA'),
]

# Compile all patterns once
COMPILED = [
    (re.compile(pat, re.DOTALL), tok)
    for pat, tok in TOKEN_PATTERNS
]


# ─── Token dataclass ──────────────────────────────────────────────────────────

class Token:
    __slots__ = ('type', 'value', 'line')

    def __init__(self, type_, value, line):
        self.type  = type_
        self.value = value
        self.line  = line

    def __repr__(self):
        return f"Token({self.type}, {self.value!r}, line={self.line})"


# ─── Lexer ────────────────────────────────────────────────────────────────────

class LexerError(Exception):
    pass


def tokenize(source: str) -> list[Token]:
    """
    Turn a C source string into a list of Token objects.
    Raises LexerError on unrecognized characters.
    """
    tokens = []
    pos    = 0
    line   = 1
    length = len(source)

    while pos < length:
        matched = False

        for regex, tok_type in COMPILED:
            m = regex.match(source, pos)
            if m:
                text = m.group(0)
                # Count newlines to track line number
                line += text.count('\n')

                if tok_type is not None:
                    # Promote identifiers that are keywords
                    actual_type = tok_type
                    if tok_type == 'IDENT' and text in KEYWORDS:
                        actual_type = f'KW_{text.upper()}'  # e.g. KW_INT

                    # Clean up literal values
                    value = text
                    if tok_type == 'INT_LIT':
                        value = int(text)
                    elif tok_type == 'FLOAT_LIT':
                        value = float(text)
                    elif tok_type == 'CHAR_LIT':
                        # Strip the surrounding quotes; handle \n etc.
                        inner = text[1:-1]
                        if inner.startswith('\\'):
                            escapes = {'n': '\n', 't': '\t', 'r': '\r',
                                       '0': '\0', '\\': '\\', "'": "'"}
                            value = escapes.get(inner[1], inner[1])
                        else:
                            value = inner
                    elif tok_type == 'STRING_LIT':
                        value = text[1:-1]  # strip quotes

                    tokens.append(Token(actual_type, value, line))

                pos = m.end()
                matched = True
                break

        if not matched:
            raise LexerError(
                f"Unexpected character {source[pos]!r} at line {line}"
            )

    tokens.append(Token('EOF', None, line))
    return tokens


# ─── Quick test ───────────────────────────────────────────────────────────────

if __name__ == '__main__':
    sample = """
    int main() {
        int x = 5 + 3;
        if (x > 6) {
            return x;
        }
        return 0;
    }
    """
    for tok in tokenize(sample):
        print(tok)