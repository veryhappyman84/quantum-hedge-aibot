"""AUD-002: fingerprint integrity, single read, path policy."""

import hashlib
import os
from pathlib import Path
from typing import Any

import pytest

from quantum_hedge.configuration import loader as loader_module
from quantum_hedge.configuration.loader import (
    _safe_path,
    expected_files,
    fingerprint_snapshot,
    load_config_bundle,
    read_snapshot,
)
from quantum_hedge.configuration.yaml_loader import MAX_CONFIG_BYTES, parse_yaml_bytes, read_bounded
from quantum_hedge.core.errors import ConfigurationError


def _independent_fingerprint(config_dir: Path) -> str:
    digest = hashlib.sha256()
    for rel in sorted(expected_files()):
        digest.update(rel.encode() + b"\0" + (config_dir / rel).read_bytes() + b"\0")
    return digest.hexdigest()


@pytest.mark.acceptance("ST00-012")
def test_fingerprint_matches_independent_computation(config_copy: Path) -> None:
    bundle = load_config_bundle(config_copy)
    assert bundle.fingerprint == _independent_fingerprint(config_copy)
    snapshot = read_snapshot(config_copy.resolve(), expected_files())
    assert fingerprint_snapshot(snapshot) == bundle.fingerprint


def test_fingerprint_is_deterministic(config_copy: Path) -> None:
    assert {load_config_bundle(config_copy).fingerprint for _ in range(3)} == {
        _independent_fingerprint(config_copy)
    }


def test_each_file_read_exactly_once(config_copy: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Path] = []
    original = read_bounded

    def counting(path: Path) -> bytes:
        calls.append(path)
        return original(path)

    monkeypatch.setattr(loader_module, "read_bounded", counting)
    load_config_bundle(config_copy)
    assert len(calls) == len(expected_files())
    assert len(set(calls)) == len(calls)


def test_concurrent_modification_cannot_desynchronise_fingerprint(
    config_copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Rewrite risk.yaml on disk after the snapshot is taken but before validation."""
    original_fingerprint = _independent_fingerprint(config_copy)
    original_parse = parse_yaml_bytes
    risk_path = config_copy / "risk.yaml"

    def tampering_parse(raw: bytes, *, source: str) -> dict[str, Any]:
        if source == "system.yaml":
            risk_path.write_text(
                risk_path.read_text(encoding="utf-8").replace(
                    "standard_trade_risk_pct: 0.25", "standard_trade_risk_pct: 0.40"
                ),
                encoding="utf-8",
            )
        return original_parse(raw, source=source)

    monkeypatch.setattr(loader_module, "parse_yaml_bytes", tampering_parse)
    bundle = load_config_bundle(config_copy)
    assert bundle.risk.standard_trade_risk_pct == 0.25  # validated bytes = snapshot bytes
    assert bundle.fingerprint == original_fingerprint  # hash of the same snapshot
    assert _independent_fingerprint(config_copy) != original_fingerprint  # disk did change


def test_symlinked_config_file_rejected(config_copy: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside_risk.yaml"
    (config_copy / "risk.yaml").rename(outside)
    (config_copy / "risk.yaml").symlink_to(outside)
    with pytest.raises(ConfigurationError, match="symbolic links"):
        load_config_bundle(config_copy)


def test_symlinked_strategy_directory_rejected(config_copy: Path, tmp_path: Path) -> None:
    moved = tmp_path / "strategies_elsewhere"
    (config_copy / "strategies").rename(moved)
    (config_copy / "strategies").symlink_to(moved, target_is_directory=True)
    with pytest.raises(ConfigurationError, match="symbolic links"):
        load_config_bundle(config_copy)


def test_symlinked_config_directory_rejected(config_copy: Path, tmp_path: Path) -> None:
    link = tmp_path / "config_link"
    link.symlink_to(config_copy, target_is_directory=True)
    with pytest.raises(ConfigurationError, match="must not be a symbolic link"):
        load_config_bundle(link)


@pytest.mark.parametrize("relative", ["../system.yaml", "strategies/../../x.yaml", "/etc/passwd"])
def test_path_traversal_rejected(config_copy: Path, relative: str) -> None:
    with pytest.raises(ConfigurationError, match="escapes the config directory"):
        _safe_path(config_copy.resolve(), relative)


def test_oversized_config_file_rejected(config_copy: Path) -> None:
    path = config_copy / "risk.yaml"
    with path.open("ab") as handle:
        handle.write(b"#" + b"x" * MAX_CONFIG_BYTES + b"\n")
    with pytest.raises(ConfigurationError, match="exceeds"):
        load_config_bundle(config_copy)


def test_unreadable_file_fails_closed(config_copy: Path) -> None:
    if os.geteuid() == 0:
        pytest.skip("root ignores file permissions")
    path = config_copy / "risk.yaml"
    path.chmod(0)
    with pytest.raises(ConfigurationError, match="cannot be read"):
        load_config_bundle(config_copy)


def test_read_errors_are_wrapped(config_copy: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def failing_open(self: Path, *args: object, **kwargs: object) -> object:
        raise OSError("simulated I/O failure")

    monkeypatch.setattr(Path, "open", failing_open)
    with pytest.raises(ConfigurationError, match="cannot be read"):
        load_config_bundle(config_copy)
