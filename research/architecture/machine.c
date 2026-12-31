/* A bytecode interpreter. Operands and arithmetic wrap at 8 bits. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>

enum opcode { HALT, PUSH, ADD, MUL };
static int run(const uint8_t *program, size_t length)
{
    uint8_t stack[4];
    size_t pc = 0, sp = 0;
    while (pc < length) {
        const uint8_t op = program[pc++];
        switch (op) {
        case PUSH:
            if (pc == length || sp == sizeof stack) return -1;
            stack[sp++] = program[pc++];
            break;
        case ADD:
        case MUL:
            if (sp < 2) return -1;
            sp--;
            if (op == ADD) stack[sp-1] += stack[sp];
            else stack[sp-1] *= stack[sp];
            break;
        case HALT:
            return sp == 1 && pc == length ? stack[0] : -1;
        default:
            return -1;
        }
    }
    return -1;
}

#define RUN(...) run((uint8_t[]){__VA_ARGS__}, sizeof((uint8_t[]){__VA_ARGS__}))
int main(void)
{
    assert(RUN(PUSH) == -1);
    assert(RUN(PUSH, 1, ADD, HALT) == -1);
    assert(RUN(PUSH, 1, PUSH, 2, PUSH, 3, PUSH, 4, PUSH, 5, HALT) == -1);
    assert(RUN(PUSH, 255, PUSH, 1, ADD, HALT) == 0);
    assert(RUN(PUSH, 1, HALT, 1) == -1);
    assert(RUN(99, HALT) == -1);
    printf("%d\n", RUN(PUSH, 4, PUSH, 2, ADD, PUSH, 7, MUL, HALT));
    return 0;
}
