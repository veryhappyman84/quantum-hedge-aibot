"""Hardened YAML parsing."""

from pathlib import Path

import pytest

from quantum_hedge.configuration.yaml_loader import (
    MAX_CONFIG_BYTES,
    load_yaml_file,
    parse_yaml_text,
)
from quantum_hedge.core.errors import ConfigurationError


@pytest.mark.acceptance("ST00-001")
def test_parses_mapping() -> None:
    assert parse_yaml_text("a: 1\nb: [x, y]\n") == {"a": 1, "b": ["x", "y"]}


def test_rejects_duplicate_keys() -> None:
    with pytest.raises(ConfigurationError, match="duplicate key 'live'"):
        parse_yaml_text("live: false\nlive: true\n")


def test_rejects_duplicate_nested_keys() -> None:
    with pytest.raises(ConfigurationError, match="duplicate key"):
        parse_yaml_text("execution:\n  a: false\n  a: true\n")


@pytest.mark.parametrize("token", ["yes", "no", "on", "off", "True", "FALSE", "y"])
def test_yaml11_boolean_spellings_stay_strings(token: str) -> None:
    assert parse_yaml_text(f"flag: {token}\n") == {"flag": token}


def test_lowercase_booleans_resolve() -> None:
    assert parse_yaml_text("a: true\nb: false\n") == {"a": True, "b": False}


def test_ticker_on_is_not_a_boolean() -> None:
    assert parse_yaml_text("pair: [ON, NXPI]\n") == {"pair": ["ON", "NXPI"]}


@pytest.mark.parametrize("text", ["- a\n- b\n", "just a string\n", "42\n", ""])
def test_rejects_non_mapping_documents(text: str) -> None:
    with pytest.raises(ConfigurationError, match="must be a mapping"):
        parse_yaml_text(text)


def test_rejects_non_string_keys() -> None:
    with pytest.raises(ConfigurationError, match="keys must be strings"):
        parse_yaml_text("1: a\n")


def test_rejects_invalid_yaml() -> None:
    with pytest.raises(ConfigurationError, match="invalid YAML"):
        parse_yaml_text("a: [1, 2\n")


def test_rejects_python_object_tags() -> None:
    with pytest.raises(ConfigurationError, match="invalid YAML"):
        parse_yaml_text("a: !!python/object/apply:os.system ['echo pwned']\n")


def test_merge_keys_still_work() -> None:
    text = "base: &b {x: 1}\nchild:\n  <<: *b\n  y: 2\n"
    assert parse_yaml_text(text)["child"] == {"x": 1, "y": 2}


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="missing configuration file"):
        load_yaml_file(tmp_path / "absent.yaml")


def test_oversized_file(tmp_path: Path) -> None:
    path = tmp_path / "big.yaml"
    path.write_text("a: " + "x" * (MAX_CONFIG_BYTES + 1), encoding="utf-8")
    with pytest.raises(ConfigurationError, match="exceeds"):
        load_yaml_file(path)


def test_non_utf8_file(tmp_path: Path) -> None:
    path = tmp_path / "latin.yaml"
    path.write_bytes(b"a: \xff\xfe\n")
    with pytest.raises(ConfigurationError, match="UTF-8"):
        load_yaml_file(path)
