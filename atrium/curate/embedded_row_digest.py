"""Bind one embedded row to everything that produced it."""

import hashlib
import json

import numpy as np

from atrium.embed.document_prefix import DOCUMENT_PREFIX
from atrium.embed.model_repo import MODEL_REPO


def embedded_row_digest(candidate_id: str, text: str, vector: np.ndarray) -> str:
    """Hash the model and prompt, the candidate, its text and the vector bytes."""
    head = json.dumps([MODEL_REPO, DOCUMENT_PREFIX, candidate_id, text])
    return hashlib.sha256(head.encode() + np.asarray(vector, np.float32).tobytes()).hexdigest()
