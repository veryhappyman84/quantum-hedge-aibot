"""Hardened YAML parsing (AUD-003).

Configuration YAML is restricted to a small, predictable subset:

* ``yaml.SafeLoader`` base - no arbitrary object construction.
* Explicit tags (``!!bool``, ``!!python/...``, ``!custom``) are rejected, so a
  value can never bypass the implicit scalar rules below.
* Anchors, aliases and merge keys (``<<``) are rejected: configuration must be
  explicit, and recursive or exponential alias structures are impossible.
* Duplicate mapping keys are rejected (PyYAML silently keeps the last one).
* Mapping keys must be plain (unquoted, single-line) strings.
* Only ``true``/``false`` resolve to booleans. YAML 1.1 spellings such as
  ``yes``/``no``/``on``/``off`` stay strings and fail strict boolean validation.
* Nesting depth and input size are bounded.
* The document must be a single top-level mapping.

Parsing works on bytes that the caller has already read, so the same bytes can
be validated and fingerprinted (AUD-002).
"""

import re
from pathlib import Path
from typing import Any, Final

import yaml
from yaml.composer import ComposerError
from yaml.constructor import ConstructorError
from yaml.events import (
    AliasEvent,
    CollectionStartEvent,
    MappingStartEvent,
    NodeEvent,
    ScalarEvent,
    SequenceStartEvent,
)
from yaml.nodes import MappingNode, Node, ScalarNode

from quantum_hedge.core.errors import ConfigurationError

MAX_CONFIG_BYTES: Final = 256 * 1024
MAX_NESTING_DEPTH: Final = 16
_BOOL_TAG: Final = "tag:yaml.org,2002:bool"
_STR_TAG: Final = "tag:yaml.org,2002:str"
_MERGE_TAG: Final = "tag:yaml.org,2002:merge"


def _composer_error(problem: str, event: Any) -> ComposerError:  # noqa: ANN401
    return ComposerError(None, None, problem, event.start_mark)


class StrictSafeLoader(yaml.SafeLoader):
    """SafeLoader restricted to explicit, alias-free, tag-free YAML."""

    def __init__(self, stream: str) -> None:
        super().__init__(stream)
        self._depth = 0

    def compose_node(self, parent: Node | None, index: object) -> Node | None:
        event: Any = self.peek_event()  # type: ignore[no-untyped-call]
        if isinstance(event, AliasEvent):
            raise _composer_error("aliases are not permitted", event)
        if isinstance(event, NodeEvent) and event.anchor is not None:
            raise _composer_error("anchors are not permitted", event)
        if isinstance(event, ScalarEvent | SequenceStartEvent | MappingStartEvent) and (
            event.tag not in (None, "!")
        ):
            raise _composer_error(f"explicit tag {event.tag!r} is not permitted", event)
        is_collection = isinstance(event, CollectionStartEvent)
        if is_collection:
            self._depth += 1
            if self._depth > MAX_NESTING_DEPTH:
                raise _composer_error(
                    f"nesting deeper than {MAX_NESTING_DEPTH} levels is not permitted", event
                )
        try:
            return super().compose_node(parent, index)  # type: ignore[arg-type]
        finally:
            if is_collection:
                self._depth -= 1

    def construct_mapping(self, node: Node, deep: bool = False) -> dict[Any, Any]:
        if not isinstance(node, MappingNode):  # pragma: no cover - SafeConstructor guarantees this
            raise ConstructorError(None, None, "expected a mapping node", node.start_mark)
        seen: set[str] = set()
        for key_node, _ in node.value:
            if key_node.tag == _MERGE_TAG:
                raise ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    "merge keys ('<<') are not permitted",
                    key_node.start_mark,
                )
            if (
                not isinstance(key_node, ScalarNode)
                or key_node.tag != _STR_TAG
                or key_node.style is not None
            ):
                raise ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    "mapping keys must be plain strings",
                    key_node.start_mark,
                )
            key = key_node.value
            if key in seen:
                raise ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"found duplicate key {key!r}",
                    key_node.start_mark,
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


StrictSafeLoader.yaml_implicit_resolvers = {
    first: [(tag, rx) for tag, rx in resolvers if tag != _BOOL_TAG]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
StrictSafeLoader.add_implicit_resolver(_BOOL_TAG, re.compile(r"^(?:true|false)$"), list("tf"))


def parse_yaml_text(text: str, *, source: str = "<string>") -> dict[str, Any]:
    """Parse YAML text into a top-level mapping or raise :class:`ConfigurationError`."""
    loader = StrictSafeLoader(text)
    try:
        data = loader.get_single_data()
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"{source}: invalid YAML: {exc}") from exc
    finally:
        loader.dispose()
    if not isinstance(data, dict):
        raise ConfigurationError(f"{source}: top-level YAML document must be a mapping")
    return data


def parse_yaml_bytes(raw: bytes, *, source: str = "<bytes>") -> dict[str, Any]:
    """Parse UTF-8 YAML bytes, enforcing the size limit on the actual bytes."""
    if len(raw) > MAX_CONFIG_BYTES:
        raise ConfigurationError(f"{source}: file exceeds {MAX_CONFIG_BYTES} bytes")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ConfigurationError(f"{source}: file is not valid UTF-8") from exc
    return parse_yaml_text(text, source=source)


def read_bounded(path: Path) -> bytes:
    """Read a file once (at most ``MAX_CONFIG_BYTES + 1`` bytes); reject symlinks and big files."""
    if path.is_symlink():
        raise ConfigurationError(f"{path}: symbolic links are not permitted in configuration")
    if not path.is_file():
        raise ConfigurationError(f"missing configuration file: {path}")
    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_CONFIG_BYTES + 1)
    except OSError as exc:
        raise ConfigurationError(f"{path}: configuration file cannot be read: {exc}") from exc
    if len(raw) > MAX_CONFIG_BYTES:
        raise ConfigurationError(f"{path}: file exceeds {MAX_CONFIG_BYTES} bytes")
    return raw


def load_yaml_file(path: Path) -> dict[str, Any]:
    """Read and parse one configuration file (single bounded read)."""
    return parse_yaml_bytes(read_bounded(path), source=str(path))
