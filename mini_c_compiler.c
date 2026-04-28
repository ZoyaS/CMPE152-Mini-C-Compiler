/*
 * MiniC Compiler - CMPE 152 Compiler Design Project
 *
 * Supported MiniC syntax:
 *   int x;
 *   int y = 10;
 *   x = y + 3 * 2;
 *   print(x);
 *   if (x > 5) { print(x); } else { print(0); }
 *   while (x > 0) { x = x - 1; }
 *
 * Compile:
 *   gcc -std=c11 -Wall -Wextra -pedantic minic_compiler.c -o minic_compiler
 *
 * Run:
 *   ./minic_compiler test1.mc
 */

#include <ctype.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_TOKENS 8192
#define MAX_SYMBOLS 512
#define MAX_CODE 4096
#define MAX_ERRORS 512
#define MAX_AST_LINES 4096
#define MAX_LEXEME 128
#define MAX_TEXT 256

typedef enum {
    TOK_EOF,

    TOK_INT,
    TOK_IF,
    TOK_ELSE,
    TOK_WHILE,
    TOK_PRINT,

    TOK_IDENTIFIER,
    TOK_NUMBER,

    TOK_SEMICOLON,
    TOK_LPAREN,
    TOK_RPAREN,
    TOK_LBRACE,
    TOK_RBRACE,

    TOK_ASSIGN,
    TOK_PLUS,
    TOK_MINUS,
    TOK_STAR,
    TOK_SLASH,
    TOK_LT,
    TOK_GT,
    TOK_LE,
    TOK_GE,
    TOK_EQ,
    TOK_NE,

    TOK_UNKNOWN
} TokenType;

typedef struct {
    TokenType type;
    char lexeme[MAX_LEXEME];
    int line;
    int column;
} Token;

typedef struct {
    int line;
    int column;
    char message[MAX_TEXT];
} CompileError;

typedef struct {
    char name[MAX_LEXEME];
    int address;
} Symbol;

typedef struct {
    char op[32];
    char arg1[64];
    char arg2[64];
    char result[64];
} TACInstruction;

typedef struct {
    int indent;
    char text[MAX_TEXT];
} ASTLine;

static Token tokens[MAX_TOKENS];
static int token_count = 0;
static int current_token = 0;

static CompileError errors[MAX_ERRORS];
static int error_count = 0;

static Symbol symbols[MAX_SYMBOLS];
static int symbol_count = 0;

static TACInstruction code[MAX_CODE];
static int code_count = 0;

static ASTLine ast_lines[MAX_AST_LINES];
static int ast_count = 0;

static int temp_count = 0;
static int label_count = 0;

static char *copy_string(const char *s) {
    size_t len;
    char *copy;

    if (s == NULL) {
        s = "";
    }

    len = strlen(s);
    copy = (char *)malloc(len + 1);

    if (copy == NULL) {
        fprintf(stderr, "Out of memory.\n");
        exit(1);
    }

    strcpy(copy, s);
    return copy;
}

static void safe_copy(char *dest, const char *src, size_t size) {
    if (size == 0) {
        return;
    }

    if (src == NULL) {
        src = "";
    }

    strncpy(dest, src, size - 1);
    dest[size - 1] = '\0';
}

static void add_error(int line, int column, const char *message) {
    if (error_count < MAX_ERRORS) {
        errors[error_count].line = line;
        errors[error_count].column = column;
        safe_copy(errors[error_count].message, message, MAX_TEXT);
        error_count++;
    }
}

static void add_ast_line(int indent, const char *format, ...) {
    va_list args;

    if (ast_count >= MAX_AST_LINES) {
        return;
    }

    ast_lines[ast_count].indent = indent;

    va_start(args, format);
    vsnprintf(ast_lines[ast_count].text, MAX_TEXT, format, args);
    va_end(args);

    ast_count++;
}

static const char *token_name(TokenType type) {
    switch (type) {
        case TOK_EOF: return "EOF";
        case TOK_INT: return "KEYWORD_INT";
        case TOK_IF: return "KEYWORD_IF";
        case TOK_ELSE: return "KEYWORD_ELSE";
        case TOK_WHILE: return "KEYWORD_WHILE";
        case TOK_PRINT: return "KEYWORD_PRINT";
        case TOK_IDENTIFIER: return "IDENTIFIER";
        case TOK_NUMBER: return "NUMBER";
        case TOK_SEMICOLON: return "PUNCTUATION_SEMICOLON";
        case TOK_LPAREN: return "PUNCTUATION_LPAREN";
        case TOK_RPAREN: return "PUNCTUATION_RPAREN";
        case TOK_LBRACE: return "PUNCTUATION_LBRACE";
        case TOK_RBRACE: return "PUNCTUATION_RBRACE";
        case TOK_ASSIGN: return "OPERATOR_ASSIGN";
        case TOK_PLUS: return "OPERATOR_PLUS";
        case TOK_MINUS: return "OPERATOR_MINUS";
        case TOK_STAR: return "OPERATOR_MULTIPLY";
        case TOK_SLASH: return "OPERATOR_DIVIDE";
        case TOK_LT: return "OPERATOR_LESS_THAN";
        case TOK_GT: return "OPERATOR_GREATER_THAN";
        case TOK_LE: return "OPERATOR_LESS_EQUAL";
        case TOK_GE: return "OPERATOR_GREATER_EQUAL";
        case TOK_EQ: return "OPERATOR_EQUAL";
        case TOK_NE: return "OPERATOR_NOT_EQUAL";
        case TOK_UNKNOWN: return "UNKNOWN";
        default: return "UNKNOWN";
    }
}

static const char *token_category(TokenType type) {
    switch (type) {
        case TOK_INT:
        case TOK_IF:
        case TOK_ELSE:
        case TOK_WHILE:
        case TOK_PRINT:
            return "Keyword";

        case TOK_IDENTIFIER:
            return "Identifier";

        case TOK_NUMBER:
            return "Number Literal";

        case TOK_SEMICOLON:
        case TOK_LPAREN:
        case TOK_RPAREN:
        case TOK_LBRACE:
        case TOK_RBRACE:
            return "Punctuation";

        case TOK_ASSIGN:
        case TOK_PLUS:
        case TOK_MINUS:
        case TOK_STAR:
        case TOK_SLASH:
        case TOK_LT:
        case TOK_GT:
        case TOK_LE:
        case TOK_GE:
        case TOK_EQ:
        case TOK_NE:
            return "Operator";

        case TOK_EOF:
            return "End Marker";

        default:
            return "Unknown";
    }
}

static TokenType keyword_type(const char *word) {
    if (strcmp(word, "int") == 0) return TOK_INT;
    if (strcmp(word, "if") == 0) return TOK_IF;
    if (strcmp(word, "else") == 0) return TOK_ELSE;
    if (strcmp(word, "while") == 0) return TOK_WHILE;
    if (strcmp(word, "print") == 0) return TOK_PRINT;
    return TOK_IDENTIFIER;
}

static void add_token(TokenType type, const char *lexeme, int line, int column) {
    if (token_count < MAX_TOKENS) {
        tokens[token_count].type = type;
        safe_copy(tokens[token_count].lexeme, lexeme, MAX_LEXEME);
        tokens[token_count].line = line;
        tokens[token_count].column = column;
        token_count++;
    }
}

static void lex_source(const char *source) {
    int i = 0;
    int line = 1;
    int col = 1;

    while (source[i] != '\0') {
        char c = source[i];

        if (isspace((unsigned char)c)) {
            if (c == '\n') {
                line++;
                col = 1;
            } else {
                col++;
            }
            i++;
            continue;
        }

        if (c == '/' && source[i + 1] == '/') {
            while (source[i] != '\0' && source[i] != '\n') {
                i++;
                col++;
            }
            continue;
        }

        if (c == '/' && source[i + 1] == '*') {
            int start_line = line;
            int start_col = col;

            i += 2;
            col += 2;

            while (source[i] != '\0' && !(source[i] == '*' && source[i + 1] == '/')) {
                if (source[i] == '\n') {
                    line++;
                    col = 1;
                    i++;
                } else {
                    i++;
                    col++;
                }
            }

            if (source[i] == '\0') {
                add_error(start_line, start_col, "Unterminated multi-line comment");
            } else {
                i += 2;
                col += 2;
            }

            continue;
        }

        if (isalpha((unsigned char)c) || c == '_') {
            char buffer[MAX_LEXEME];
            int start_col = col;
            int j = 0;

            while (isalnum((unsigned char)source[i]) || source[i] == '_') {
                if (j < MAX_LEXEME - 1) {
                    buffer[j] = source[i];
                    j++;
                }
                i++;
                col++;
            }

            buffer[j] = '\0';
            add_token(keyword_type(buffer), buffer, line, start_col);
            continue;
        }

        if (isdigit((unsigned char)c)) {
            char buffer[MAX_LEXEME];
            int start_col = col;
            int j = 0;

            while (isdigit((unsigned char)source[i])) {
                if (j < MAX_LEXEME - 1) {
                    buffer[j] = source[i];
                    j++;
                }
                i++;
                col++;
            }

            buffer[j] = '\0';
            add_token(TOK_NUMBER, buffer, line, start_col);
            continue;
        }

        if (c == '=' && source[i + 1] == '=') {
            add_token(TOK_EQ, "==", line, col);
            i += 2;
            col += 2;
            continue;
        }

        if (c == '!' && source[i + 1] == '=') {
            add_token(TOK_NE, "!=", line, col);
            i += 2;
            col += 2;
            continue;
        }

        if (c == '<' && source[i + 1] == '=') {
            add_token(TOK_LE, "<=", line, col);
            i += 2;
            col += 2;
            continue;
        }

        if (c == '>' && source[i + 1] == '=') {
            add_token(TOK_GE, ">=", line, col);
            i += 2;
            col += 2;
            continue;
        }

        switch (c) {
            case ';': add_token(TOK_SEMICOLON, ";", line, col); break;
            case '(': add_token(TOK_LPAREN, "(", line, col); break;
            case ')': add_token(TOK_RPAREN, ")", line, col); break;
            case '{': add_token(TOK_LBRACE, "{", line, col); break;
            case '}': add_token(TOK_RBRACE, "}", line, col); break;
            case '=': add_token(TOK_ASSIGN, "=", line, col); break;
            case '+': add_token(TOK_PLUS, "+", line, col); break;
            case '-': add_token(TOK_MINUS, "-", line, col); break;
            case '*': add_token(TOK_STAR, "*", line, col); break;
            case '/': add_token(TOK_SLASH, "/", line, col); break;
            case '<': add_token(TOK_LT, "<", line, col); break;
            case '>': add_token(TOK_GT, ">", line, col); break;

            default: {
                char bad[2];
                bad[0] = c;
                bad[1] = '\0';

                add_token(TOK_UNKNOWN, bad, line, col);
                add_error(line, col, "Unknown character in source code");
                break;
            }
        }

        i++;
        col++;
    }

    add_token(TOK_EOF, "EOF", line, col);
}

static Token *peek_token(void) {
    return &tokens[current_token];
}

static Token *previous_token(void) {
    if (current_token <= 0) {
        return &tokens[0];
    }

    return &tokens[current_token - 1];
}

static int is_at_end(void) {
    return peek_token()->type == TOK_EOF;
}

static Token *advance_token(void) {
    if (!is_at_end()) {
        current_token++;
    }

    return previous_token();
}

static int check(TokenType type) {
    if (is_at_end()) {
        return type == TOK_EOF;
    }

    return peek_token()->type == type;
}

static int match(TokenType type) {
    if (check(type)) {
        advance_token();
        return 1;
    }

    return 0;
}

static int expect(TokenType type, const char *message) {
    if (match(type)) {
        return 1;
    }

    add_error(peek_token()->line, peek_token()->column, message);
    return 0;
}

static int is_statement_start(TokenType type) {
    return type == TOK_INT ||
           type == TOK_IDENTIFIER ||
           type == TOK_PRINT ||
           type == TOK_IF ||
           type == TOK_WHILE ||
           type == TOK_RBRACE ||
           type == TOK_EOF;
}

static void synchronize(void) {
    while (!is_at_end()) {
        if (previous_token()->type == TOK_SEMICOLON) {
            return;
        }

        if (is_statement_start(peek_token()->type)) {
            return;
        }

        advance_token();
    }
}

static void expect_semicolon(const char *message) {
    if (!expect(TOK_SEMICOLON, message)) {
        synchronize();
    }
}

static int find_symbol(const char *name) {
    int i;

    for (i = 0; i < symbol_count; i++) {
        if (strcmp(symbols[i].name, name) == 0) {
            return i;
        }
    }

    return -1;
}

static void add_symbol(const char *name, int line, int column) {
    if (find_symbol(name) != -1) {
        add_error(line, column, "Variable already declared");
        return;
    }

    if (symbol_count >= MAX_SYMBOLS) {
        add_error(line, column, "Symbol table is full");
        return;
    }

    safe_copy(symbols[symbol_count].name, name, MAX_LEXEME);
    symbols[symbol_count].address = symbol_count * 4;
    symbol_count++;
}

static void emit(const char *op, const char *arg1, const char *arg2, const char *result) {
    if (code_count >= MAX_CODE) {
        return;
    }

    safe_copy(code[code_count].op, op, sizeof(code[code_count].op));
    safe_copy(code[code_count].arg1, arg1, sizeof(code[code_count].arg1));
    safe_copy(code[code_count].arg2, arg2, sizeof(code[code_count].arg2));
    safe_copy(code[code_count].result, result, sizeof(code[code_count].result));

    code_count++;
}

static char *new_temp(void) {
    char buffer[32];

    snprintf(buffer, sizeof(buffer), "t%d", temp_count);
    temp_count++;

    return copy_string(buffer);
}

static char *new_label(void) {
    char buffer[32];

    snprintf(buffer, sizeof(buffer), "L%d", label_count);
    label_count++;

    return copy_string(buffer);
}

static char *parse_expression(void);
static void parse_statement(void);
static void parse_block(int indent);

static char *parse_primary(int indent) {
    if (match(TOK_NUMBER)) {
        add_ast_line(indent, "Number literal: %s", previous_token()->lexeme);
        return copy_string(previous_token()->lexeme);
    }

    if (match(TOK_IDENTIFIER)) {
        char *name = copy_string(previous_token()->lexeme);

        add_ast_line(indent, "Identifier: %s", name);

        if (find_symbol(name) == -1) {
            add_error(previous_token()->line, previous_token()->column, "Use of undeclared variable");
        }

        return name;
    }

    if (match(TOK_LPAREN)) {
        char *value;

        add_ast_line(indent, "Parenthesized expression");
        value = parse_expression();

        expect(TOK_RPAREN, "Expected ')' after expression");

        return value;
    }

    add_error(
        peek_token()->line,
        peek_token()->column,
        "Expected number, identifier, or parenthesized expression"
    );

    if (!is_at_end()) {
        advance_token();
    }

    return copy_string("ERROR");
}

static char *parse_unary(int indent) {
    if (match(TOK_MINUS)) {
        char *right;
        char *temp;

        add_ast_line(indent, "Unary minus");

        right = parse_unary(indent + 1);
        temp = new_temp();

        emit("-", "0", right, temp);

        return temp;
    }

    return parse_primary(indent);
}

static char *parse_factor(int indent) {
    char *left = parse_unary(indent);

    while (check(TOK_STAR) || check(TOK_SLASH)) {
        TokenType op = peek_token()->type;
        char op_text[4];
        char *right;
        char *temp;

        advance_token();
        safe_copy(op_text, previous_token()->lexeme, sizeof(op_text));

        add_ast_line(indent, "Binary operator: %s", op_text);

        right = parse_unary(indent + 1);
        temp = new_temp();

        if (op == TOK_STAR) {
            emit("*", left, right, temp);
        } else {
            emit("/", left, right, temp);
        }

        left = temp;
    }

    return left;
}

static char *parse_term(int indent) {
    char *left = parse_factor(indent);

    while (check(TOK_PLUS) || check(TOK_MINUS)) {
        TokenType op = peek_token()->type;
        char op_text[4];
        char *right;
        char *temp;

        advance_token();
        safe_copy(op_text, previous_token()->lexeme, sizeof(op_text));

        add_ast_line(indent, "Binary operator: %s", op_text);

        right = parse_factor(indent + 1);
        temp = new_temp();

        if (op == TOK_PLUS) {
            emit("+", left, right, temp);
        } else {
            emit("-", left, right, temp);
        }

        left = temp;
    }

    return left;
}

static char *parse_comparison(int indent) {
    char *left = parse_term(indent);

    while (check(TOK_LT) || check(TOK_GT) || check(TOK_LE) || check(TOK_GE)) {
        char op_text[4];
        char *right;
        char *temp;

        advance_token();
        safe_copy(op_text, previous_token()->lexeme, sizeof(op_text));

        add_ast_line(indent, "Comparison operator: %s", op_text);

        right = parse_term(indent + 1);
        temp = new_temp();

        emit(op_text, left, right, temp);

        left = temp;
    }

    return left;
}

static char *parse_equality(int indent) {
    char *left = parse_comparison(indent);

    while (check(TOK_EQ) || check(TOK_NE)) {
        char op_text[4];
        char *right;
        char *temp;

        advance_token();
        safe_copy(op_text, previous_token()->lexeme, sizeof(op_text));

        add_ast_line(indent, "Equality operator: %s", op_text);

        right = parse_comparison(indent + 1);
        temp = new_temp();

        emit(op_text, left, right, temp);

        left = temp;
    }

    return left;
}

static char *parse_expression(void) {
    add_ast_line(2, "Expression");
    return parse_equality(3);
}

static void parse_declaration(int indent) {
    char variable_name[MAX_LEXEME];
    int line;
    int column;

    expect(TOK_INT, "Expected 'int'");

    if (!match(TOK_IDENTIFIER)) {
        add_error(peek_token()->line, peek_token()->column, "Expected identifier after 'int'");
        synchronize();
        return;
    }

    safe_copy(variable_name, previous_token()->lexeme, MAX_LEXEME);

    line = previous_token()->line;
    column = previous_token()->column;

    add_ast_line(indent, "Declaration statement");
    add_ast_line(indent + 1, "Type: int");
    add_ast_line(indent + 1, "Variable: %s", variable_name);

    add_symbol(variable_name, line, column);

    if (match(TOK_ASSIGN)) {
        char *value;

        add_ast_line(indent + 1, "Initializer");

        value = parse_expression();

        emit("=", value, "", variable_name);
    }

    expect_semicolon("Expected ';' after declaration");
}

static void parse_assignment(int indent) {
    char variable_name[MAX_LEXEME];
    char *value;
    int line;
    int column;

    if (!match(TOK_IDENTIFIER)) {
        add_error(peek_token()->line, peek_token()->column, "Expected identifier");
        synchronize();
        return;
    }

    safe_copy(variable_name, previous_token()->lexeme, MAX_LEXEME);

    line = previous_token()->line;
    column = previous_token()->column;

    add_ast_line(indent, "Assignment statement");
    add_ast_line(indent + 1, "Target variable: %s", variable_name);

    if (find_symbol(variable_name) == -1) {
        add_error(line, column, "Assignment to undeclared variable");
    }

    expect(TOK_ASSIGN, "Expected '=' in assignment");

    value = parse_expression();

    expect_semicolon("Expected ';' after assignment");

    emit("=", value, "", variable_name);
}

static void parse_print(int indent) {
    char *value;

    expect(TOK_PRINT, "Expected 'print'");

    add_ast_line(indent, "Print statement");

    expect(TOK_LPAREN, "Expected '(' after print");

    value = parse_expression();

    expect(TOK_RPAREN, "Expected ')' after print expression");
    expect_semicolon("Expected ';' after print statement");

    emit("PRINT", value, "", "");
}

static void parse_if(int indent) {
    char *condition;
    char *else_label;
    char *end_label;

    expect(TOK_IF, "Expected 'if'");

    add_ast_line(indent, "If statement");

    expect(TOK_LPAREN, "Expected '(' after if");

    add_ast_line(indent + 1, "Condition");

    condition = parse_expression();

    expect(TOK_RPAREN, "Expected ')' after if condition");

    else_label = new_label();
    end_label = new_label();

    emit("IF_FALSE_GOTO", condition, "", else_label);

    add_ast_line(indent + 1, "Then block");

    parse_block(indent + 2);

    emit("GOTO", "", "", end_label);
    emit("LABEL", "", "", else_label);

    if (match(TOK_ELSE)) {
        add_ast_line(indent + 1, "Else block");
        parse_block(indent + 2);
    }

    emit("LABEL", "", "", end_label);
}

static void parse_while(int indent) {
    char *start_label;
    char *end_label;
    char *condition;

    expect(TOK_WHILE, "Expected 'while'");

    add_ast_line(indent, "While statement");

    start_label = new_label();
    end_label = new_label();

    emit("LABEL", "", "", start_label);

    expect(TOK_LPAREN, "Expected '(' after while");

    add_ast_line(indent + 1, "Condition");

    condition = parse_expression();

    expect(TOK_RPAREN, "Expected ')' after while condition");

    emit("IF_FALSE_GOTO", condition, "", end_label);

    add_ast_line(indent + 1, "Loop body");

    parse_block(indent + 2);

    emit("GOTO", "", "", start_label);
    emit("LABEL", "", "", end_label);
}

static void parse_block(int indent) {
    expect(TOK_LBRACE, "Expected '{' to start block");

    add_ast_line(indent, "Block");

    while (!check(TOK_RBRACE) && !is_at_end()) {
        parse_statement();
    }

    expect(TOK_RBRACE, "Expected '}' to close block");
}

static void parse_statement(void) {
    if (check(TOK_INT)) {
        parse_declaration(1);
    } else if (check(TOK_IDENTIFIER)) {
        parse_assignment(1);
    } else if (check(TOK_PRINT)) {
        parse_print(1);
    } else if (check(TOK_IF)) {
        parse_if(1);
    } else if (check(TOK_WHILE)) {
        parse_while(1);
    } else if (check(TOK_LBRACE)) {
        parse_block(1);
    } else if (check(TOK_RBRACE)) {
        add_error(peek_token()->line, peek_token()->column, "Unexpected '}' without matching '{'");
        advance_token();
    } else if (check(TOK_UNKNOWN)) {
        add_error(peek_token()->line, peek_token()->column, "Unknown token cannot start a statement");
        advance_token();
        synchronize();
    } else {
        add_error(peek_token()->line, peek_token()->column, "Unexpected token at start of statement");
        advance_token();
        synchronize();
    }
}

static void parse_program(void) {
    add_ast_line(0, "Program");

    while (!is_at_end()) {
        parse_statement();
    }
}

static void print_source(const char *source) {
    printf("\n================ SOURCE CODE ================\n");
    printf("%s\n", source);
}

static void print_tokens(void) {
    int i;

    printf("\n================ TOKEN GENERATION AND CLASSIFICATION ================\n");
    printf("%-6s %-8s %-18s %-30s %-18s\n", "Line", "Column", "Lexeme", "Token Type", "Category");
    printf("--------------------------------------------------------------------------------\n");

    for (i = 0; i < token_count; i++) {
        printf(
            "%-6d %-8d %-18s %-30s %-18s\n",
            tokens[i].line,
            tokens[i].column,
            tokens[i].lexeme,
            token_name(tokens[i].type),
            token_category(tokens[i].type)
        );
    }
}

static void print_errors(void) {
    int i;

    printf("\n================ SYNTAX / SEMANTIC ERRORS ================\n");

    if (error_count == 0) {
        printf("No syntax or semantic errors found.\n");
        return;
    }

    for (i = 0; i < error_count; i++) {
        printf(
            "Line %d, Column %d: %s\n",
            errors[i].line,
            errors[i].column,
            errors[i].message
        );
    }
}

static void print_symbol_table(void) {
    int i;

    printf("\n================ SYMBOL TABLE / MEMORY MANAGEMENT ================\n");
    printf("%-20s %-10s %-10s\n", "Identifier", "Type", "Address");
    printf("---------------------------------------------\n");

    for (i = 0; i < symbol_count; i++) {
        printf("%-20s %-10s %-10d\n", symbols[i].name, "int", symbols[i].address);
    }

    printf("\nMemory rule used: each int variable is assigned 4 bytes.\n");
}

static void print_ast(void) {
    int i;
    int j;

    printf("\n================ ABSTRACT SYNTAX TREE / PARSE OUTLINE ================\n");

    for (i = 0; i < ast_count; i++) {
        for (j = 0; j < ast_lines[i].indent; j++) {
            printf("  ");
        }

        printf("- %s\n", ast_lines[i].text);
    }
}

static void print_intermediate_code(void) {
    int i;

    printf("\n================ THREE-ADDRESS INTERMEDIATE CODE ================\n");

    for (i = 0; i < code_count; i++) {
        TACInstruction inst = code[i];

        if (strcmp(inst.op, "LABEL") == 0) {
            printf("%s:\n", inst.result);
        } else if (strcmp(inst.op, "GOTO") == 0) {
            printf("    goto %s\n", inst.result);
        } else if (strcmp(inst.op, "IF_FALSE_GOTO") == 0) {
            printf("    ifFalse %s goto %s\n", inst.arg1, inst.result);
        } else if (strcmp(inst.op, "PRINT") == 0) {
            printf("    print %s\n", inst.arg1);
        } else if (strcmp(inst.op, "=") == 0) {
            printf("    %s = %s\n", inst.result, inst.arg1);
        } else {
            printf("    %s = %s %s %s\n", inst.result, inst.arg1, inst.op, inst.arg2);
        }
    }
}

static void print_assembly(void) {
    int i;

    printf("\n================ PSEUDO ASSEMBLY CODE ================\n");

    for (i = 0; i < code_count; i++) {
        TACInstruction inst = code[i];

        if (strcmp(inst.op, "LABEL") == 0) {
            printf("%s:\n", inst.result);
        } else if (strcmp(inst.op, "GOTO") == 0) {
            printf("    JMP %s\n", inst.result);
        } else if (strcmp(inst.op, "IF_FALSE_GOTO") == 0) {
            printf("    LOAD R1, %s\n", inst.arg1);
            printf("    JZ R1, %s\n", inst.result);
        } else if (strcmp(inst.op, "PRINT") == 0) {
            printf("    PRINT %s\n", inst.arg1);
        } else if (strcmp(inst.op, "=") == 0) {
            printf("    LOAD R1, %s\n", inst.arg1);
            printf("    STORE %s, R1\n", inst.result);
        } else {
            printf("    LOAD R1, %s\n", inst.arg1);
            printf("    LOAD R2, %s\n", inst.arg2);

            if (strcmp(inst.op, "+") == 0) {
                printf("    ADD R3, R1, R2\n");
            } else if (strcmp(inst.op, "-") == 0) {
                printf("    SUB R3, R1, R2\n");
            } else if (strcmp(inst.op, "*") == 0) {
                printf("    MUL R3, R1, R2\n");
            } else if (strcmp(inst.op, "/") == 0) {
                printf("    DIV R3, R1, R2\n");
            } else if (strcmp(inst.op, "<") == 0) {
                printf("    CMP_LT R3, R1, R2\n");
            } else if (strcmp(inst.op, ">") == 0) {
                printf("    CMP_GT R3, R1, R2\n");
            } else if (strcmp(inst.op, "<=") == 0) {
                printf("    CMP_LE R3, R1, R2\n");
            } else if (strcmp(inst.op, ">=") == 0) {
                printf("    CMP_GE R3, R1, R2\n");
            } else if (strcmp(inst.op, "==") == 0) {
                printf("    CMP_EQ R3, R1, R2\n");
            } else if (strcmp(inst.op, "!=") == 0) {
                printf("    CMP_NE R3, R1, R2\n");
            } else {
                printf("    UNKNOWN_OP R3, R1, R2\n");
            }

            printf("    STORE %s, R3\n", inst.result);
        }
    }
}

static void print_dataflow_analysis(void) {
    int i;

    printf("\n================ SIMPLE DATAFLOW ANALYSIS ================\n");
    printf("This section lists which values each intermediate instruction uses and defines.\n\n");
    printf("%-6s %-35s %-25s %-20s\n", "No.", "Instruction", "Uses", "Defines");
    printf("--------------------------------------------------------------------------------\n");

    for (i = 0; i < code_count; i++) {
        TACInstruction inst = code[i];
        char instruction[MAX_TEXT];
        char uses[MAX_TEXT];
        char defines[MAX_TEXT];

        instruction[0] = '\0';
        uses[0] = '\0';
        defines[0] = '\0';

        if (strcmp(inst.op, "LABEL") == 0) {
            snprintf(instruction, sizeof(instruction), "%s:", inst.result);
            snprintf(uses, sizeof(uses), "none");
            snprintf(defines, sizeof(defines), "label %s", inst.result);
        } else if (strcmp(inst.op, "GOTO") == 0) {
            snprintf(instruction, sizeof(instruction), "goto %s", inst.result);
            snprintf(uses, sizeof(uses), "none");
            snprintf(defines, sizeof(defines), "none");
        } else if (strcmp(inst.op, "IF_FALSE_GOTO") == 0) {
            snprintf(instruction, sizeof(instruction), "ifFalse %s goto %s", inst.arg1, inst.result);
            snprintf(uses, sizeof(uses), "%s", inst.arg1);
            snprintf(defines, sizeof(defines), "none");
        } else if (strcmp(inst.op, "PRINT") == 0) {
            snprintf(instruction, sizeof(instruction), "print %s", inst.arg1);
            snprintf(uses, sizeof(uses), "%s", inst.arg1);
            snprintf(defines, sizeof(defines), "none");
        } else if (strcmp(inst.op, "=") == 0) {
            snprintf(instruction, sizeof(instruction), "%s = %s", inst.result, inst.arg1);
            snprintf(uses, sizeof(uses), "%s", inst.arg1);
            snprintf(defines, sizeof(defines), "%s", inst.result);
        } else {
            snprintf(
                instruction,
                sizeof(instruction),
                "%s = %s %s %s",
                inst.result,
                inst.arg1,
                inst.op,
                inst.arg2
            );

            snprintf(uses, sizeof(uses), "%s, %s", inst.arg1, inst.arg2);
            snprintf(defines, sizeof(defines), "%s", inst.result);
        }

        printf("%-6d %-35s %-25s %-20s\n", i, instruction, uses, defines);
    }

    printf("\nDataflow explanation: values in the Uses column must be available before the instruction runs.\n");
    printf("Values in the Defines column are created or overwritten by the instruction.\n");
}

static void print_regular_language_notes(void) {
    printf("\n================ REGULAR EXPRESSIONS AND DFA NOTES ================\n");
    printf("Identifier regex: [A-Za-z_][A-Za-z0-9_]*\n");
    printf("Number regex:     [0-9]+\n");
    printf("Whitespace regex: [ \\t\\n\\r]+\n");
    printf("Operators:        + - * / = == != < > <= >=\n");
    printf("Punctuation:      ; ( ) { }\n");

    printf("\nDFA for identifiers:\n");
    printf("q0 -- letter or underscore --> q1\n");
    printf("q1 -- letter, digit, or underscore --> q1\n");
    printf("q1 -- other character --> accept identifier\n");
    printf("q0 -- digit or symbol --> reject as identifier\n");
}

static void print_cfg_notes(void) {
    printf("\n================ CFG / CFL NOTES ================\n");
    printf("Program        -> StatementList\n");
    printf("StatementList  -> Statement StatementList | epsilon\n");
    printf("Statement      -> Declaration | Assignment | Print | If | While | Block\n");
    printf("Declaration    -> int Identifier ; | int Identifier = Expression ;\n");
    printf("Assignment     -> Identifier = Expression ;\n");
    printf("Print          -> print ( Expression ) ;\n");
    printf("If             -> if ( Expression ) Block | if ( Expression ) Block else Block\n");
    printf("While          -> while ( Expression ) Block\n");
    printf("Block          -> { StatementList }\n");
    printf("Expression     -> supports arithmetic, comparison, and equality operators\n");

    printf("\nMiniC requires a context-free grammar because nested blocks and expressions cannot be handled by regular expressions alone.\n");
}

static char *read_file(const char *filename) {
    FILE *fp;
    long length;
    char *buffer;
    size_t read_count;

    fp = fopen(filename, "rb");

    if (fp == NULL) {
        fprintf(stderr, "Could not open file: %s\n", filename);
        exit(1);
    }

    fseek(fp, 0, SEEK_END);
    length = ftell(fp);
    rewind(fp);

    if (length < 0) {
        fprintf(stderr, "Could not determine file size.\n");
        fclose(fp);
        exit(1);
    }

    buffer = (char *)malloc((size_t)length + 1);

    if (buffer == NULL) {
        fprintf(stderr, "Out of memory.\n");
        fclose(fp);
        exit(1);
    }

    read_count = fread(buffer, 1, (size_t)length, fp);
    buffer[read_count] = '\0';

    fclose(fp);

    return buffer;
}

int main(int argc, char **argv) {
    char *source;

    if (argc < 2) {
        printf("MiniC Compiler\n");
        printf("Usage: %s <source-file.mc>\n", argv[0]);
        printf("\nExample:\n");
        printf("  %s test1.mc\n", argv[0]);
        return 1;
    }

    source = read_file(argv[1]);

    printf("============================================================\n");
    printf("MiniC Compiler - CMPE 152 Compiler Design Project\n");
    printf("Source file: %s\n", argv[1]);
    printf("============================================================\n");

    print_source(source);

    lex_source(source);
    print_tokens();

    parse_program();

    print_errors();

    if (error_count == 0) {
        print_symbol_table();
        print_ast();
        print_intermediate_code();
        print_assembly();
        print_dataflow_analysis();
        print_regular_language_notes();
        print_cfg_notes();

        printf("\n================ COMPILATION RESULT ================\n");
        printf("Compilation successful. Target/intermediate code was generated.\n");
    } else {
        printf("\n================ COMPILATION RESULT ================\n");
        printf("Compilation failed. Target code was not generated because errors were found.\n");
        printf("The compiler still continued analyzing the input after errors.\n");
    }

    free(source);

    return 0;
}