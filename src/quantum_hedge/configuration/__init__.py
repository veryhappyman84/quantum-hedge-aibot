"""Versioned YAML configuration with strict Pydantic validation."""

from quantum_hedge.configuration.loader import ConfigBundle, load_config_bundle

__all__ = ["ConfigBundle", "load_config_bundle"]
