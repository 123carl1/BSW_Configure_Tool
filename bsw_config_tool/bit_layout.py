"""DBC signal 位布局计算。"""

from __future__ import annotations


def signal_bit_positions(start_bit: int, bit_length: int, endianness: str) -> tuple[int, ...]:
    """返回信号在 DBC bit 编号空间内占用的物理 bit。

    little-endian 信号从 start_bit 线性递增；Motorola/big-endian 信号从 start_bit
    向低 bit 编号移动，跨 byte 时跳到下一 byte 的 bit7。
    """

    if bit_length <= 0:
        return ()
    if endianness == "little":
        return tuple(range(start_bit, start_bit + bit_length))
    if endianness != "big":
        raise ValueError(f"unsupported endianness: {endianness}")

    bits: list[int] = []
    bit = start_bit
    for _ in range(bit_length):
        bits.append(bit)
        if bit % 8 == 0:
            bit += 15
        else:
            bit -= 1
    return tuple(bits)
