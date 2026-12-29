"""Rewrite ``Gather(DequantizeLinear(table))`` to ``DequantizeLinear(Gather(table))``."""

from atrium.embed.onnx_model_message import onnx_model_message


def lookup_before_dequantize(model: bytes) -> bytes | None:
    """Return the model reading the quantized table first, or None if it has no such lookup.

    As exported, every run expands the whole token table to float32 (262144 x 768,
    768 MB, 0.3-0.45 s for one question) to keep a few rows of it. With one scale
    and zero point for the whole table the two orders give the same numbers. Only
    a constant table whose floats feed one ``Gather`` over axis 0 is rewritten.
    """
    parsed = onnx_model_message().FromString(model)
    graph = parsed.graph
    tensors = {tensor.name: list(tensor.dims) for tensor in graph.initializer}
    uses = [name for node in graph.node for name in node.input]
    uses += [value.name for value in graph.output]
    tables = {
        node.output[0]: node
        for node in graph.node
        if node.op_type == "DequantizeLinear"
        and node.input[0] in tensors
        and tensors.get(node.input[1]) in ([], [1])
        and uses.count(node.output[0]) == 1
    }
    lookups = {
        node.input[0]
        for node in graph.node
        if node.op_type == "Gather"
        and node.input[0] in tables
        and all(attribute.i == 0 for attribute in node.attribute if attribute.name == "axis")
    }
    if not lookups:
        return None
    nodes = []
    for node in graph.node:
        if node.op_type == "DequantizeLinear" and node.output[0] in lookups:
            continue
        nodes.append(node)
        if node.op_type == "Gather" and node.input[0] in lookups:
            dequantize = type(node)()
            dequantize.CopyFrom(tables[node.input[0]])
            rows = node.output[0] + "_quantized"
            dequantize.input[0] = rows
            dequantize.output[0] = node.output[0]
            node.input[0] = tables[node.input[0]].input[0]
            node.output[0] = rows
            nodes.append(dequantize)
    del graph.node[:]
    graph.node.extend(nodes)
    rewritten: bytes = parsed.SerializeToString()
    return rewritten
