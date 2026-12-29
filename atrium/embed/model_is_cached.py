"""Report whether the embedding model is already on this machine."""

from huggingface_hub import try_to_load_from_cache

from atrium.embed.embedder_files import EMBEDDER_FILES
from atrium.embed.model_repo import MODEL_REPO


def model_is_cached() -> bool:
    """True when the model can be loaded without reaching the network.

    Every file the load reaches for counts: the weights alone would call an
    interrupted first run "cached" and then stall on the external data file.

    `try_to_load_from_cache` returns the path on a hit and a sentinel object
    otherwise, and never contacts the Hub, so asking is free.
    """
    return all(isinstance(try_to_load_from_cache(MODEL_REPO, name), str) for name in EMBEDDER_FILES)
