// Based on https://github.com/kshard/float8/
// Also see https://en.wikipedia.org/wiki/Minifloat
.global _main
.global _to_float8
.align 2
.balign 4

.include "src/paml/macros.s"

// On Mach-o systems, C functions require an underscore prefix in assembly 
.extern _malloc
.extern _free
.extern _printf

.EQU test1, 0x3C23D70A          // 1e-7, -7 => 0x78
.EQU test2, 0x4B189680          // 1e7, 7 => 0x96
.EQU test3, 0xCB189680          // -1e7, 7 => 0x96
.EQU test4, 0x3CA00000          // 0.01953125 => 0x79
.EQU signMask, 0b10000000       // 0x80
.EQU exponentMask, 0b01111000   // 0x78
.EQU mantissaMask, 0b00000111   // 0x07
.EQU mantissaLen, 3
.EQU mantissaShift, 20

// See https://en.wikipedia.org/wiki/Exponent_bias
//
// Base 2
// bias = 2^(|exponent|-1) - 1
// high = 2^|exponent| - 1
.EQU exponentBias, 7
.EQU exponentHi, 15             // 0 < exp < 15
.EQU exponentLo, 0              // this was -7

.EQU float32Bias, 0x7F          // 0x7F, 127
.EQU float32pOne, 0x3F800000
.EQU pZero, 0b00000000
.EQU nZero, 0b10000000          // 0x80

// Infinity = 0x7F | mantissaMask = 0x7F (0b01111111)?
.EQU pInfinity, 0b01111000      // 0x78
.EQU nInfinity, 0b11111000      // 0xF8

// Inputs:
//   float32         = x0; passing in a float goes to s0
//   float8Struct    = x1 (ptr)
// Output:
//   x0 = 0 underflow, 1 positive overflow, 2 negivate overflow, 3 lossy, 4 exact
_to_float8: 
    // Extract mantissa/significand  (23 bits)
    // The the implicit leading 1 (bit 24) is not added because it shouldn't be stored
    // plus `mantissaMask` removes it
    // mantissa := int(bits & 0x7FFFFF)
    and w7, w0, #0x7FFFFF           // 0111 1111 1111 1111 1111 1111, 23 bits

to_float8_mantissa_nz:
    PUSH1 x7

    // x4, uint8 sign (1 bit)
    // sign := uint8((bits >> 31) & 0x01)
    lsr x3, x0, #31
    and x4, x3, #0x01               // mov x3, #0x01; and x4, x3, x0, LSL #31; might be faster

to_float8_exponent:
    // x5, exp float32 (8 bits)
    // w6, exp minifloat

    // exponent := int((bits >> 23) & 0xFF); should be unsigned
    lsr w3, w0, #23
    and w5, w3, #0x00FF

    // exponent == 0 && mantissa == 0
    cbnz w5, to_float8_exponent_bias
    cbnz w7, to_float8_exponent_bias

    // sign << 7, +/- 0
    lsl w8, w4, #7
    strb w8, [x1, #0]
    mov w0, #4                          // not lossy, nothing to lose
    ret

to_float8_exponent_bias:
    // adjust exponent from float32 bias (127) to minifloat bias (7)
    // exponent = exponent - float32Bias + exponentBias

    // float32Bias - exponentBias (pre calculate?)
    movz x7, #(float32Bias >> 16) & 0xffff, lsl #16
    movk x7, #float32Bias & 0xffff, lsl #0
    movz x8, #(exponentBias >> 16) & 0xffff, lsl #16
    movk x8, #exponentBias & 0xffff, lsl #0
    sub w9, w7, w8
    
    // expontent = expontent - (float32Bias - exponentBias)
    subs w6, w5, w9

    // if exponent < 0
    b.lo to_float8_underflow

to_float8_overflow:
    // Handle overflow, check sign (positive/negivate)
	// exponent > exponentHi               
    movz x3, #(exponentHi >> 16) & 0xffff, lsl #16
    movk x3, #exponentHi & 0xffff, lsl #0      // 0x0F
    cmp w6, w3
    b.lo to_float8_check_mantissa       // branch if a <= b
    
    // overflow
    cbz w4, to_float8_pos_overflow

    // negivate
    movz x3, #(nInfinity >> 16) & 0xffff, lsl #16
    movk x3, #nInfinity & 0xffff, lsl #0
    strb w3, [x1, #0]
    mov w0, #2
    ret

to_float8_pos_overflow:
    //ldr x3, =pInfinity                // This expands into instructions 
                                        // that use x1 as a scratch register! 
                                        // Result: x1 becomes 0x0!
    movz x3, #(pInfinity >> 16) & 0xffff, lsl #16
    movk x3, #pInfinity & 0xffff, lsl #0
    strb w3, [x1, #0]
    mov w0, #1
    ret

to_float8_underflow:
    mov w3, #0
    strb w3, [x1, #0]
    mov w0, #0
    ret

to_float8_check_mantissa:
    // is exp in range
    POP1 x7         // w7, base10 biased now in x7 transform to base2 bias

    // w9, lossy is not zero
    mov w3, #0x7FFFFF       // 0111 1111 1111 1111 1111 1111, 23 bits
    and  w9, w7, w3 

    // Normalize mantissa to fit into 3 bits
    lsr w7, w7, #(mantissaShift)
    mov x3, #mantissaMask
    and w7, w7, w3

    // assemble the float8
    // (sign << 7) | (uint8(exponent) << 3) | uint8(mantissa)
    lsl w4, w4, #7
    lsl w6, w6, #3
    orr w8, w4, w6
    orr w8, w8, w7
    strb w8, [x1, #0]
                
    cbnz w9, to_float8_mantissa_lossy

to_float8_mantissa_not_lossy:
    // exp lossy covered by underflow/overflow
    mov w0, #4
    ret

to_float8_mantissa_lossy:
    mov w0, #3
    ret
