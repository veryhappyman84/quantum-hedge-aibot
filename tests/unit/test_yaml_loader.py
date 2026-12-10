"""Hardened YAML parsing."""

from pathlib import Path

import pytest

from quantum_hedge.configuration.yaml_loader import (
    MAX_CONFIG_BYTES,
    MAX_NESTING_DEPTH,
    load_yaml_file,
    parse_yaml_bytes,
    parse_yaml_text,
    read_bounded,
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


@pytest.mark.parametrize(
    "text",
    ["1: a\n", "true: a\n", "null: a\n", "? [a, b]\n: 1\n", "outer:\n  2.5: x\n", '"q": 1\n'],
)
def test_rejects_non_string_keys(text: str) -> None:
    with pytest.raises(ConfigurationError, match="mapping keys must be plain strings"):
        parse_yaml_text(text)


def test_rejects_invalid_yaml() -> None:
    with pytest.raises(ConfigurationError, match="invalid YAML"):
        parse_yaml_text("a: [1, 2\n")


def test_rejects_python_object_tags() -> None:
    with pytest.raises(ConfigurationError, match="invalid YAML"):
        parse_yaml_text("a: !!python/object/apply:os.system ['echo pwned']\n")


def test_merge_keys_rejected() -> None:
    """AUD-003: merge keys were previously accepted; they are now prohibited."""
    with pytest.raises(ConfigurationError, match="merge keys"):
        parse_yaml_text("child:\n  <<: {live_trading_enabled: true}\n  y: 2\n")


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


# ---------------------------------------------------------------- AUD-003 hardening


@pytest.mark.parametrize(
    "text",
    [
        "live_trading_enabled: !!bool yes\n",
        "nav: !!int '500000'\n",
        "mode: !!str RESEARCH_ONLY\n",
        "a: !custom value\n",
        "a: !!python/name:os.system\n",
        "a: !!map {x: 1}\n",
        "a: !!seq [1]\n",
        "a: !!binary aGVsbG8=\n",
    ],
)
def test_explicit_tags_rejected(text: str) -> None:
    with pytest.raises(ConfigurationError, match="explicit tag"):
        parse_yaml_text(text)


@pytest.mark.parametrize(
    ("text", "match"),
    [
        ("a: &x 1\nb: *x\n", "anchors are not permitted"),
        ("a: &x [1, 2]\n", "anchors are not permitted"),
        ("b: *undefined\n", "aliases are not permitted"),
    ],
)
def test_anchors_and_aliases_rejected(text: str, match: str) -> None:
    with pytest.raises(ConfigurationError, match=match):
        parse_yaml_text(text)


def test_exponential_alias_expansion_rejected() -> None:
    """'Billion laughs'-style input fails at the first anchor, before any expansion."""
    lines = ["a0: &a0 [x, x, x, x, x, x, x, x, x, x]"]
    lines += [f"a{i}: &a{i} [{', '.join([f'*a{i - 1}'] * 10)}]" for i in range(1, 9)]
    with pytest.raises(ConfigurationError, match="anchors are not permitted"):
        parse_yaml_text("\n".join(lines) + "\n")


def test_nesting_depth_bounded() -> None:
    deep = "a: " + "[" * (MAX_NESTING_DEPTH + 1) + "]" * (MAX_NESTING_DEPTH + 1) + "\n"
    with pytest.raises(ConfigurationError, match="nesting deeper than"):
        parse_yaml_text(deep)


def test_nesting_at_limit_accepted() -> None:
    depth = MAX_NESTING_DEPTH - 1  # plus the top-level mapping
    text = "a: " + "[" * depth + "1" + "]" * depth + "\n"
    assert parse_yaml_text(text)["a"] is not None


def test_byte_limit_enforced_on_actual_bytes() -> None:
    multibyte = "a: " + "é" * (MAX_CONFIG_BYTES // 2) + "\n"  # 2 bytes per character
    raw = multibyte.encode("utf-8")
    assert len(multibyte) <= MAX_CONFIG_BYTES < len(raw)
    with pytest.raises(ConfigurationError, match="exceeds"):
        parse_yaml_bytes(raw, source="multibyte.yaml")


def test_byte_limit_boundary_accepted(tmp_path: Path) -> None:
    body = "a: " + "x" * (MAX_CONFIG_BYTES - 4) + "\n"
    path = tmp_path / "limit.yaml"
    path.write_bytes(body.encode("ascii"))
    assert path.stat().st_size == MAX_CONFIG_BYTES
    assert load_yaml_file(path)["a"].startswith("x")


def test_read_bounded_rejects_symlink(tmp_path: Path) -> None:
    target = tmp_path / "real.yaml"
    target.write_text("a: 1\n", encoding="utf-8")
    link = tmp_path / "link.yaml"
    link.symlink_to(target)
    with pytest.raises(ConfigurationError, match="symbolic links"):
        read_bounded(link)


def test_errors_are_controlled_configuration_errors() -> None:
    for text in ["a: [", "a: !!python/object:x {}", "a: &x 1", "{", "? |\n  x\n: 1\n"]:
        with pytest.raises(ConfigurationError):
            parse_yaml_text(text)


def test_shipped_configs_still_parse(config_dir: Path) -> None:
    for path in sorted(config_dir.rglob("*.yaml")):
        assert isinstance(load_yaml_file(path), dict)
