	.text

	.globl _factorial
	.p2align 2
_factorial:
	sub sp, sp, #512
	stp x29, x30, [sp, #496]
	add x29, sp, #496
	str x0, [sp, #16]
	ldr x9, [sp, #16]
	str x9, [sp, #32]
	mov x9, #1
	mov x10, x9
	ldr x9, [sp, #32]
	cmp x9, x10
	cset x9, le
	cbz x9, else0
	mov x9, #1
	mov x0, x9
	ldp x29, x30, [sp, #496]
	add sp, sp, #512
	ret
	b endif1
	.p2align 2
else0:
	ldr x9, [sp, #16]
	str x9, [sp, #48]
	ldr x9, [sp, #16]
	str x9, [sp, #64]
	mov x9, #1
	mov x10, x9
	ldr x9, [sp, #64]
	sub x9, x9, x10
	mov x0, x9
	bl _factorial
	mov x9, x0
	mov x10, x9
	ldr x9, [sp, #48]
	mul x9, x9, x10
	mov x0, x9
	ldp x29, x30, [sp, #496]
	add sp, sp, #512
	ret
	.p2align 2
endif1:
	ldp x29, x30, [sp, #496]
	add sp, sp, #512
	ret

	.globl _main
	.p2align 2
_main:
	sub sp, sp, #512
	stp x29, x30, [sp, #496]
	add x29, sp, #496
	mov x9, #3
	mov x0, x9
	bl _factorial
	mov x9, x0
	mov x0, x9
	bl _print_int
	mov x9, #5
	mov x0, x9
	bl _factorial
	mov x9, x0
	mov x0, x9
	bl _print_int
	mov x9, #0
	mov x0, x9
	ldp x29, x30, [sp, #496]
	add sp, sp, #512
	ret
	ldp x29, x30, [sp, #496]
	add sp, sp, #512
	ret

	.p2align 2
_print_int:
	sub sp, sp, #48
	stp x29, x30, [sp, #32]
	add x29, sp, #32
	mov x1, #10
	mov x2, sp
	mov x3, #0
	cbnz x0, _pi_nonzero
	mov x4, #48
	strb w4, [x2]
	mov x3, #1
	b _pi_write
_pi_nonzero:
	mov x5, #0
	cmp x0, #0
	bge _pi_positive
	mov x5, #1
	neg x0, x0
_pi_positive:
_pi_loop:
	cbz x0, _pi_done
	udiv x4, x0, x1
	msub x6, x4, x1, x0
	add x6, x6, #48
	strb w6, [x2, x3]
	add x3, x3, #1
	mov x0, x4
	b _pi_loop
_pi_done:
	cbz x5, _pi_no_neg
	mov x4, #45
	strb w4, [x2, x3]
	add x3, x3, #1
_pi_no_neg:
	mov x6, #0
	sub x7, x3, #1
_pi_rev:
	cmp x6, x7
	bge _pi_rev_done
	ldrb w4, [x2, x6]
	ldrb w8, [x2, x7]
	strb w8, [x2, x6]
	strb w4, [x2, x7]
	add x6, x6, #1
	sub x7, x7, #1
	b _pi_rev
_pi_rev_done:
_pi_write:
	mov x4, #10
	strb w4, [x2, x3]
	add x3, x3, #1
	mov x0, #1
	mov x1, x2
	mov x2, x3
	mov x16, #4
	svc #0x80
	ldp x29, x30, [sp, #32]
	add sp, sp, #48
	ret