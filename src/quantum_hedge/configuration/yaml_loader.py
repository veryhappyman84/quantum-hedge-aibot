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

import errno
import os
import re
import stat
from pathlib import Path, PurePosixPath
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


# --------------------------------------------------------------------------------------
# Secure, race-free file reading (AUD-002-R1)
#
# Threat model: the configuration directory itself is trusted and application-owned
# (read-only in the container, git-tracked in development). Within it, no component may
# be a symbolic link, and a file must not be swapped for a link between discovery and
# reading. Path components are opened one by one relative to an already-open directory
# file descriptor with O_NOFOLLOW, so a component replaced by a symlink after discovery
# fails with ELOOP instead of being followed. The opened descriptor is then checked with
# fstat (regular file, single hard link) and read once. Platforms without O_NOFOLLOW or
# dir_fd support fail closed. Parent directories above the configuration directory are
# outside this model and are trusted.
# --------------------------------------------------------------------------------------

_O_NOFOLLOW: Final = getattr(os, "O_NOFOLLOW", 0)
_O_DIRECTORY: Final = getattr(os, "O_DIRECTORY", 0)
_O_CLOEXEC: Final = getattr(os, "O_CLOEXEC", 0)
_O_NONBLOCK: Final = getattr(os, "O_NONBLOCK", 0)
_DIR_FLAGS: Final = os.O_RDONLY | _O_DIRECTORY | _O_NOFOLLOW | _O_CLOEXEC
_FILE_FLAGS: Final = os.O_RDONLY | _O_NOFOLLOW | _O_CLOEXEC | _O_NONBLOCK


def secure_open_supported() -> bool:
    """Whether race-free component-wise opening is available on this platform."""
    return bool(_O_NOFOLLOW and _O_DIRECTORY) and os.open in os.supports_dir_fd


def _require_secure_open() -> None:
    if not secure_open_supported():
        raise ConfigurationError(
            "secure file opening (O_NOFOLLOW with dir_fd) is not supported on this "
            "platform; refusing to load configuration (fail closed)"
        )


def _os_error(source: str, exc: OSError) -> ConfigurationError:
    if exc.errno == errno.ELOOP:
        return ConfigurationError(f"{source}: symbolic links are not permitted in configuration")
    if exc.errno == errno.ENOENT:
        return ConfigurationError(f"missing configuration file: {source}")
    if exc.errno == errno.ENOTDIR:
        return ConfigurationError(f"{source}: path component is not a directory")
    return ConfigurationError(f"{source}: configuration file cannot be read: {exc}")


def open_directory(path: Path) -> int:
    """Open a trusted configuration directory (the final component must not be a link)."""
    _require_secure_open()
    try:
        return os.open(path, _DIR_FLAGS)
    except OSError as exc:
        if exc.errno in {errno.ENOTDIR, errno.ELOOP} and path.is_symlink():
            raise ConfigurationError(
                f"{path}: symbolic links are not permitted in configuration"
            ) from exc
        raise _os_error(str(path), exc) from exc


def _read_open_file(fd: int, source: str) -> bytes:
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode):
        raise ConfigurationError(f"{source}: not a regular file")
    if info.st_nlink != 1:
        raise ConfigurationError(f"{source}: hard-linked files are not permitted in configuration")
    if info.st_size > MAX_CONFIG_BYTES:
        raise ConfigurationError(f"{source}: file exceeds {MAX_CONFIG_BYTES} bytes")
    chunks: list[bytes] = []
    remaining = MAX_CONFIG_BYTES + 1
    while remaining > 0:
        chunk = os.read(fd, min(remaining, 65536))
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    raw = b"".join(chunks)
    if len(raw) > MAX_CONFIG_BYTES:
        raise ConfigurationError(f"{source}: file exceeds {MAX_CONFIG_BYTES} bytes")
    return raw


def _is_symlink_component(current: int, parts: tuple[str, ...], opened: list[int]) -> bool:
    """Diagnose (after a refusal) whether the failing component is a symbolic link."""
    failing = parts[len(opened)] if len(opened) < len(parts) else parts[-1]
    try:
        return stat.S_ISLNK(os.stat(failing, dir_fd=current, follow_symlinks=False).st_mode)
    except OSError:
        return False


def read_relative(dir_fd: int, relative: str) -> bytes:
    """Read ``relative`` beneath ``dir_fd`` once, refusing links at every component."""
    _require_secure_open()
    parts = PurePosixPath(relative).parts
    if (
        not parts
        or PurePosixPath(relative).is_absolute()
        or any(p in {"", ".", ".."} for p in parts)
    ):
        raise ConfigurationError(f"configuration path escapes the config directory: {relative}")
    opened: list[int] = []
    current = dir_fd
    try:
        for part in parts[:-1]:
            current = os.open(part, _DIR_FLAGS, dir_fd=current)
            opened.append(current)
        fd = os.open(parts[-1], _FILE_FLAGS, dir_fd=current)
        opened.append(fd)
        return _read_open_file(fd, relative)
    except OSError as exc:
        if exc.errno in {errno.ENOTDIR, errno.ELOOP} and _is_symlink_component(
            current, parts, opened
        ):
            raise ConfigurationError(
                f"{relative}: symbolic links are not permitted in configuration"
            ) from exc
        raise _os_error(relative, exc) from exc
    finally:
        for descriptor in reversed(opened):
            os.close(descriptor)


def read_bounded(path: Path) -> bytes:
    """Read one file securely: parent opened as a directory, file opened with O_NOFOLLOW."""
    dir_fd = open_directory(path.parent)
    try:
        return read_relative(dir_fd, path.name)
    finally:
        os.close(dir_fd)


def load_yaml_file(path: Path) -> dict[str, Any]:
    """Read and parse one configuration file (single bounded read)."""
    return parse_yaml_bytes(read_bounded(path), source=str(path))
