"""Deeply immutable containers for validated configuration (AUD-001).

Validated configuration must not change after validation, otherwise the
configuration fingerprint would no longer describe the effective settings.
Pydantic ``frozen=True`` only blocks attribute assignment; nested ``list`` and
``dict`` values would still be mutable. These types make every container in a
validated model immutable:

* ``FrozenList[T]`` - accepts a YAML/JSON list (or tuple) and stores a ``tuple``.
* ``FrozenMap[K, V]`` - accepts a mapping and stores a read-only, hashable
  :class:`FrozenDict` built from a private copy, so no reference to the caller's
  input is retained.

Element validation stays strict: only the container type is converted.
"""

from collections.abc import Iterator, Mapping
from typing import Annotated, Any, NoReturn

from pydantic import AfterValidator, BeforeValidator, SerializerFunctionWrapHandler, WrapSerializer


class FrozenDict[K, V](Mapping[K, V]):
    """Read-only, hashable mapping. Holds a private copy of its input."""

    __slots__ = ("_data", "_hash")

    _data: dict[K, V]
    _hash: int | None

    def __init__(self, data: Mapping[K, V] | None = None) -> None:
        object.__setattr__(self, "_data", dict(data or {}))
        object.__setattr__(self, "_hash", None)

    def __getitem__(self, key: K) -> V:
        return self._data[key]

    def __iter__(self) -> Iterator[K]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __repr__(self) -> str:
        return f"FrozenDict({self._data!r})"

    def __hash__(self) -> int:
        if self._hash is None:
            object.__setattr__(self, "_hash", hash(frozenset(self._data.items())))
        return self._hash  # type: ignore[return-value]

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Mapping):
            return dict(self.items()) == dict(other.items())
        return NotImplemented

    def __setattr__(self, name: str, value: object) -> NoReturn:
        msg = "FrozenDict is immutable"
        raise TypeError(msg)

    def __delattr__(self, name: str) -> NoReturn:
        msg = "FrozenDict is immutable"
        raise TypeError(msg)

    def __reduce__(self) -> tuple[type["FrozenDict[K, V]"], tuple[dict[K, V]]]:
        return (type(self), (dict(self._data),))


def _list_to_tuple(value: Any) -> Any:  # noqa: ANN401 - pre-validation hook receives raw input
    return tuple(value) if isinstance(value, list) else value


def _freeze_mapping(value: Mapping[Any, Any]) -> FrozenDict[Any, Any]:
    return FrozenDict(value)


def _serialize_mapping(value: Any, handler: SerializerFunctionWrapHandler) -> Any:  # noqa: ANN401
    return handler(dict(value))


TupleInput = BeforeValidator(_list_to_tuple)
"""Pre-validator converting list input to tuple (for fixed-size tuple fields)."""

type FrozenList[T] = Annotated[tuple[T, ...], BeforeValidator(_list_to_tuple)]
type FrozenMap[K, V] = Annotated[
    Mapping[K, V], AfterValidator(_freeze_mapping), WrapSerializer(_serialize_mapping)
]
