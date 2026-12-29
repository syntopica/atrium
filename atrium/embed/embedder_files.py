"""The files of the pinned repository that loading the embedder opens."""

# The ``onnx/`` ones are made real files before the load (``materialized_model_file``).
EMBEDDER_FILES = (
    "onnx/model_quantized.onnx",
    "onnx/model_quantized.onnx_data",
    "tokenizer.json",
)
