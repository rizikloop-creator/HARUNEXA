"""Strict architecture detection and compatible HARUNEXA checkpoint loading."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import torch

from training.model import HarunexaGPT, ModelConfig
from training.legacy_model import LegacyHarunexaGPT


LEGACY_ARCHITECTURE = "legacy-layernorm-learned-position-v1"
CURRENT_ARCHITECTURE = "rope-rmsnorm-v2"


def identify_architecture(state_dict: Mapping[str, Any]) -> str:
    """Identify the architecture from stable state-dict signatures."""
    if not isinstance(state_dict, Mapping):
        raise TypeError("checkpoint model_state_dict must be a mapping")
    keys = set(state_dict.keys())
    if "position_embedding.weight" in keys:
        return LEGACY_ARCHITECTURE
    return CURRENT_ARCHITECTURE


def build_model_for_checkpoint(
    config: ModelConfig,
    state_dict: Mapping[str, Any],
    *,
    device: torch.device | str | None = None,
):
    """Instantiate the matching model and load every parameter with strict=True."""
    architecture = identify_architecture(state_dict)
    model_class = LegacyHarunexaGPT if architecture == LEGACY_ARCHITECTURE else HarunexaGPT
    model = model_class(config)
    model.load_state_dict(state_dict, strict=True)
    if device is not None:
        model = model.to(device)
    return model, architecture


def forward_with_optional_cache(model, tokens, targets=None):
    """Normalize the historical (logits, loss) and current 3-value APIs."""
    result = model(tokens, targets)
    if not isinstance(result, (tuple, list)):
        raise TypeError("model forward must return a tuple/list")
    if len(result) == 2:
        logits, loss = result
        return logits, loss, None
    if len(result) == 3:
        logits, loss, caches = result
        return logits, loss, caches
    raise ValueError(f"unsupported model forward return length: {len(result)}")
