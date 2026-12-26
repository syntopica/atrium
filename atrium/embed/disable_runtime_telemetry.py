"""Keep the model runtime from reporting to its vendor."""

import os


def disable_runtime_telemetry() -> None:
    """Turn onnxruntime's telemetry off; call it before every import of the library.

    Unless this is set before it loads, onnxruntime reports the machine and the model file
    to Microsoft. It sends no text, but a private memory has no reason to report anything.
    """
    os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
