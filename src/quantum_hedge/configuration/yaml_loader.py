"""Hardened YAML loading.

* ``yaml.SafeLoader`` only - no arbitrary object construction.
* Duplicate mapping keys are rejected (PyYAML silently keeps the last one).
* Only ``true``/``false`` resolve to booleans. YAML 1.1 spellings such as
  ``yes``/``no``/``on``/``off`` stay strings and therefore fail strict boolean
  validation instead of silently flipping a safety flag (or a ticker like ``ON``).
* The document must be a single top-level mapping.
"""

import re
from pathlib import Path
from typing import Any

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode, Node

from quantum_hedge.core.errors import ConfigurationError

MAX_CONFIG_BYTES = 256 * 1024
_BOOL_TAG = "tag:yaml.org,2002:bool"


class StrictSafeLoader(yaml.SafeLoader):
    """SafeLoader with duplicate-key rejection and YAML 1.2-style booleans."""

    def construct_mapping(self, node: Node, deep: bool = False) -> dict[Any, Any]:
        if isinstance(node, MappingNode):
            seen: set[Any] = set()
            for key_node, _ in node.value:
                if key_node.tag == "tag:yaml.org,2002:merge":
                    continue
                key = self.construct_object(key_node, deep=deep)
                if key in seen:
                    raise ConstructorError(
                        "while constructing a mapping",
                        node.start_mark,
                        f"found duplicate key {key!r}",
                        key_node.start_mark,
                    )
                seen.add(key)
        return super().construct_mapping(node, deep=deep)  # type: ignore[arg-type]


StrictSafeLoader.yaml_implicit_resolvers = {
    first: [(tag, rx) for tag, rx in resolvers if tag != _BOOL_TAG]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
StrictSafeLoader.add_implicit_resolver(_BOOL_TAG, re.compile(r"^(?:true|false)$"), list("tf"))


def parse_yaml_text(text: str, *, source: str = "<string>") -> dict[str, Any]:
    """Parse YAML text into a top-level mapping or raise :class:`ConfigurationError`."""
    try:
        data = yaml.load(text, Loader=StrictSafeLoader)  # noqa: S506 - StrictSafeLoader is a SafeLoader
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"{source}: invalid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigurationError(f"{source}: top-level YAML document must be a mapping")
    if not all(isinstance(k, str) for k in data):
        raise ConfigurationError(f"{source}: all top-level keys must be strings")
    return data


def load_yaml_file(path: Path) -> dict[str, Any]:
    """Read and parse a configuration file with size and encoding checks."""
    if not path.is_file():
        raise ConfigurationError(f"missing configuration file: {path}")
    size = path.stat().st_size
    if size > MAX_CONFIG_BYTES:
        raise ConfigurationError(f"{path}: file exceeds {MAX_CONFIG_BYTES} bytes")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ConfigurationError(f"{path}: file is not valid UTF-8") from exc
    return parse_yaml_text(text, source=str(path))
