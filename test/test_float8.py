# lldb -- uv run pytest -s

import pytest

import ctypes

from paml.float8 import *

def test_ctypes():
    assert ctypes.c_byte(0b0000000) != ctypes.c_byte(0b0000000), "ctypes __eq__ is working?!?"
    assert ctypes.c_byte(0b0000000).value == ctypes.c_byte(0b0000000).value, "value __eq__ not working"
    
def test_float8_exponent():
    # bias is 7 in base2, so range is -7 to 6
   
    with pytest.raises(Float8UnderflowError) as exc_info: 
        f8 = Float8(1e-7)

    f8 = exc_info.value.value
    assert f8.bits == 0, "Should be 0x00!"
    assert f8.lossy == True, "Should be lossy"
    assert f8.value == 0.0

    with pytest.raises(Float8NegivateOverflowError) as exc_info: 
        f8 = Float8(-1e7)

    f8 = exc_info.value.value
    assert f8 == ctypes.c_uint8(negativeInfinity).value, "Should be negative Inf!"
    assert f8.lossy == True, "Should be lossy"
    assert f8.value == float('-inf')

    with pytest.raises(Float8PositiveOverflowError) as exc_info:
        f8 = Float8(1e7)

    f8 = exc_info.value.value
    assert f8 == ctypes.c_uint8(positiveInfinity).value, "Should be positive Inf!"
    assert f8.lossy == True, "Should be lossy"
    assert f8.value == float('inf')

    f8 = Float8(2e0) # base2 exp 7-8 = 1
    # 0x40000000 has exponent=128 => 128 - 127 = 1 thus 1.0 × 2^1 = 2.0
    assert f8.bits == 64, "Should be +2!" # got 64, 0x40, 0b01000000; 1.0 × 2^1
    assert f8.value == float(2.0)
    assert f8.lossy == False

    f8 = Float8(-2e0) 
    assert f8.bits == 192, "Should be -2!"  # got 192, 0xC0, 0b1100000
    assert f8.value == float(-2.0)
    assert f8.lossy == False

def test_float8():
    f8 = Float8(0e2)
    assert f8.bits == 0b00000000, "Should be Postive Zero!"
    assert f8.lossy == False, "Should NOT be lossy, zero == zero"

    f8 = Float8(-0e2)
    assert f8.bits == 0b10000000, "Should be Negative Zero!"

    f8 = Float8(0.01953125)
    assert f8.bits == 0x0A, "Should be 0x0A!"
    assert f8.lossy == True, "Should be True!"
    #print(f"0.01953125 (8): {f8.value}")

    f8 = Float8(0.015625)
    print(f"0.015625 (8): {f8.value}, {f8.bits}") # bits 8 = 8, 0b1000?
    assert f8.value == 0.015625
    assert f8.lossy == False, "Should be False!"
