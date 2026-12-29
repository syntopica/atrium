"""The few ONNX protobuf fields a graph rewrite reads; protobuf keeps all the others."""

from functools import cache
from typing import Any

from google.protobuf import (  # type: ignore[import-untyped]
    descriptor_pb2,
    descriptor_pool,
    message_factory,
)

# message -> (field, number, type, repeated); a type that is not scalar names a message.
_SCHEMA = {
    "Attribute": (("name", 1, "string", False), ("i", 3, "int64", False)),
    "Node": (
        ("input", 1, "string", True),
        ("output", 2, "string", True),
        ("name", 3, "string", False),
        ("op_type", 4, "string", False),
        ("attribute", 5, "Attribute", True),
    ),
    "Tensor": (("dims", 1, "int64", True), ("name", 8, "string", False)),
    "Value": (("name", 1, "string", False),),
    "Graph": (
        ("node", 1, "Node", True),
        ("initializer", 5, "Tensor", True),
        ("output", 12, "Value", True),
    ),
    "Model": (("graph", 7, "Graph", False),),
}


@cache
def onnx_model_message() -> Any:
    """Return a ``ModelProto`` class that round-trips a model it only partly describes."""
    field = descriptor_pb2.FieldDescriptorProto
    scalars = {"string": field.TYPE_STRING, "int64": field.TYPE_INT64}
    file = descriptor_pb2.FileDescriptorProto(name="atrium_onnx.proto", package="atrium_onnx")
    for message_name, fields in _SCHEMA.items():
        message = file.message_type.add(name=message_name)
        for name, number, kind, repeated in fields:
            added = message.field.add(
                name=name,
                number=number,
                type=scalars.get(kind, field.TYPE_MESSAGE),
                label=field.LABEL_REPEATED if repeated else field.LABEL_OPTIONAL,
            )
            if kind not in scalars:
                added.type_name = f".atrium_onnx.{kind}"
    pool = descriptor_pool.DescriptorPool()
    pool.Add(file)
    return message_factory.GetMessageClass(pool.FindMessageTypeByName("atrium_onnx.Model"))
