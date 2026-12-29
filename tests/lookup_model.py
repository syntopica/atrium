"""Write a tiny quantized embedding-lookup ONNX model, in protobuf wire format."""

import numpy as np


def _varint(value: int) -> bytes:
    out = bytearray()
    while value > 127:
        out.append(value & 127 | 128)
        value >>= 7
    out.append(value)
    return bytes(out)


def _message(*fields: tuple[int, int | str | bytes]) -> bytes:
    out = bytearray()
    for number, value in fields:
        if isinstance(value, int):
            out += _varint(number << 3) + _varint(value)
        else:
            raw = value.encode() if isinstance(value, str) else value
            out += _varint(number << 3 | 2) + _varint(len(raw)) + raw
    return bytes(out)


def _tensor(name: str, array: np.ndarray, data_type: int) -> bytes:
    dims = [(1, size) for size in array.shape]
    return _message(*dims, (2, data_type), (8, name), (9, array.tobytes()))


def _value(name: str, data_type: int, dims: list[int]) -> bytes:
    shape = _message(*[(1, _message((1, size))) for size in dims])
    return _message((1, name), (2, _message((1, _message((1, data_type), (2, shape))))))


def _node(op: str, inputs: list[str], output: str) -> bytes:
    return _message(*[(1, name) for name in inputs], (2, output), (3, op + "_node"), (4, op))


def lookup_model(scale_size: int = 1) -> bytes:
    """``output = Gather(DequantizeLinear(table), ids)`` over a 5 x 4 int8 table.

    A ``scale_size`` above one quantizes per row, which the rewrite must leave alone.
    """
    table = np.arange(-10, 10, dtype=np.int8).reshape(5, 4)
    scale = np.full(scale_size, 0.37, dtype=np.float32)
    zero = np.full(scale_size, 3, dtype=np.int8)
    dequantize = _node("DequantizeLinear", ["table", "scale", "zero"], "floats")
    if scale_size > 1:
        dequantize += _message((5, _message((1, "axis"), (3, 0), (20, 2))))
    graph = _message(
        (1, dequantize),
        (1, _node("Gather", ["floats", "ids"], "output")),
        (2, "lookup"),
        (5, _tensor("table", table, 3)),
        (5, _tensor("scale", scale, 1)),
        (5, _tensor("zero", zero, 3)),
        (11, _value("ids", 7, [3])),
        (12, _value("output", 1, [3, 4])),
    )
    return _message((1, 8), (8, _message((2, 13))), (7, graph))
