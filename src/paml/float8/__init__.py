from __future__ import annotations
import ctypes
import struct
from typing import Tuple, Optional

from paml import mathlib, Float8Type

positiveZero = 0b00000000
negativeZero = 0b10000000           # 0x80
positiveInfinity = 0b01111000       # 0x78
negativeInfinity = 0b11111000       # 0xF8

def float32_bits_big_endian(f: float) -> int:
    # '>' ensures big-endian byte ordering
    # 'f' = 32-bit float, 'I' = 32-bit unsigned integer
    return struct.unpack('>I', struct.pack('>f', f))[0]

class Float8Error(Exception):
    """Generic Error for Float8 operations."""
    
    def __init__(self, message: str, value: Float8 = None):
        self.message = message
        self.value = value
        super().__init__(self.message)

class Float8PositiveOverflowError(Float8Error):
    """Float exceeded 1e6."""
    pass

class Float8NegivateOverflowError(Float8Error):
    """Float exceeded -1e6."""
    pass

class Float8UnderflowError(Float8Error):
    """Float smaller than 1e6."""
    pass

class Float8():
    def __init__(self, f: float):
        self.__lossy = True
        self.__f8 = Float8Type()
        pf = float32_bits_big_endian(f) # math.Float32bits
        i = ctypes.c_uint32(pf)
        float_val = struct.unpack(">f", struct.pack(">I", pf))[0]
        print(f"bits {f}: {hex(i.value)}\tunpacked: {float_val}")
        res = mathlib.to_float8(i, ctypes.byref(self.__f8))
        #print(f"f: {f}\tres: {res}")
        if res == 0:
            raise Float8UnderflowError(f"Small float32: {f}", value = self)
        elif res == 1:
            raise Float8PositiveOverflowError(f"float32 > 1e6: {f}", value = self)
        elif res == 2:
            raise Float8NegivateOverflowError(f"float32 < -1e6: {f}", value = self)
        elif res == 4:
            self.__lossy = False

    @property
    def bits(self) -> int:
        """Returns the bits (int) of the float8"""
        return ctypes.c_uint8(self.__f8.f).value

    @property
    def lossy(self) -> bool:
        """Was the float32 to float8 lossy"""
        return self.__lossy

    @property
    def value(self) -> float:
        """Returns the float8 converted to a float"""
        bits = self.bits
        if bits == 0:
            return 0.0
        if bits == positiveInfinity:
            return float('inf')
        if bits == negativeInfinity:
            return float('-inf')

        sign = (bits >> 7) & 0x01            # Extract sign (1 bit)
        exponent = (bits >> 3) & 0b00001111  # Extract exponent (4 bits)
        
        # adjust exponent from minifloat bias (7) to float32 bias (127
        exponent = exponent - 7 + 127
        print(f"\n{self.bits}:\tsign {sign}")
        #print(f"\texponent {exponent})

        # don't need to check range, float8 should map into float32

        # extract mantissa (3 bits) and shift to convert 3-bit mantissa to 23-bit
        mantissa = (bits & 0b00000111) << 20

        print(f"\tmantissa {mantissa}")
        bit_pattern = (sign << 31) | (exponent << 23) | mantissa
        print(f"\tbit_pattern {bit_pattern}")

        # pack it into to 4 bytes, then unpack as single-precision (32 bit) float
        float_val = struct.unpack(">f", struct.pack(">I", bit_pattern))[0]
        print(f"\tfloat_val {float_val}")
        return float_val

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Float8):
            return self.__f8.f == other.__f8.f

        if isinstance(other, int):
            return self.__f8.f == other

        return NotImplemented

__all__ = [
            "Float8Error", 
            "Float8PositiveOverflowError", "Float8NegivateOverflowError",
            "Float8UnderflowError",
            "positiveInfinity", "negativeInfinity", 
            "positiveZero", "negativeZero",
            "Float8"
           ]