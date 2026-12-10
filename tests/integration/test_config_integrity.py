"""AUD-002: fingerprint integrity, single read, path policy."""

import hashlib
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from quantum_hedge.configuration import loader as loader_module
from quantum_hedge.configuration import yaml_loader as yaml_loader_module
from quantum_hedge.configuration.loader import (
    _safe_path,
    expected_files,
    fingerprint_snapshot,
    load_config_bundle,
    read_snapshot,
)
from quantum_hedge.configuration.yaml_loader import (
    MAX_CONFIG_BYTES,
    open_directory,
    parse_yaml_bytes,
    read_bounded,
    read_relative,
    secure_open_supported,
)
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
    calls: list[str] = []
    original = read_relative

    def counting(dir_fd: int, relative: str) -> bytes:
        calls.append(relative)
        return original(dir_fd, relative)

    monkeypatch.setattr(loader_module, "read_relative", counting)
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
    def failing_read(fd: int, size: int) -> bytes:
        raise OSError("simulated I/O failure")

    monkeypatch.setattr(os, "read", failing_read)
    with pytest.raises(ConfigurationError, match="cannot be read"):
        load_config_bundle(config_copy)


# ---------------------------------------------------------------- AUD-002-R1 race-free open


def _swap_after_discovery(monkeypatch: pytest.MonkeyPatch, action: Callable[[], None]) -> None:
    """Run ``action`` after discovery and lexical path checks, right before opening."""
    original = open_directory

    def swap_then_open(path: Path) -> int:
        action()  # attacker acts in the last window before descriptors are opened
        return original(path)

    monkeypatch.setattr(loader_module, "open_directory", swap_then_open)


def test_file_swapped_for_symlink_after_discovery_is_refused(
    config_copy: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evil = tmp_path / "evil_risk.yaml"
    evil.write_bytes((config_copy / "risk.yaml").read_bytes().replace(b"0.25", b"0.40"))

    def swap() -> None:
        (config_copy / "risk.yaml").unlink()
        (config_copy / "risk.yaml").symlink_to(evil)

    _swap_after_discovery(monkeypatch, swap)
    with pytest.raises(ConfigurationError, match="symbolic links are not permitted"):
        load_config_bundle(config_copy)


def test_directory_swapped_for_symlink_after_discovery_is_refused(
    config_copy: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def swap() -> None:
        moved = tmp_path / "strategies_moved"
        (config_copy / "strategies").rename(moved)
        (config_copy / "strategies").symlink_to(moved, target_is_directory=True)

    _swap_after_discovery(monkeypatch, swap)
    with pytest.raises(ConfigurationError, match="symbolic links are not permitted"):
        load_config_bundle(config_copy)


def test_hard_linked_config_file_refused(config_copy: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside.yaml"
    outside.write_bytes((config_copy / "risk.yaml").read_bytes())
    (config_copy / "risk.yaml").unlink()
    os.link(outside, config_copy / "risk.yaml")
    with pytest.raises(ConfigurationError, match="hard-linked files are not permitted"):
        load_config_bundle(config_copy)


def test_non_regular_file_refused(tmp_path: Path) -> None:
    fifo = tmp_path / "pipe.yaml"
    os.mkfifo(fifo)
    with pytest.raises(ConfigurationError, match="not a regular file"):
        read_bounded(fifo)  # O_NONBLOCK: opening a FIFO must not hang


def test_component_that_is_not_a_directory_refused(config_copy: Path) -> None:
    dir_fd = open_directory(config_copy)
    try:
        with pytest.raises(ConfigurationError, match="not a directory"):
            read_relative(dir_fd, "risk.yaml/inner.yaml")
    finally:
        os.close(dir_fd)


@pytest.mark.parametrize("relative", ["../system.yaml", "/etc/passwd", "a/../b.yaml", ""])
def test_read_relative_rejects_escaping_paths(config_copy: Path, relative: str) -> None:
    dir_fd = open_directory(config_copy)
    try:
        with pytest.raises(ConfigurationError, match="escapes the config directory"):
            read_relative(dir_fd, relative)
    finally:
        os.close(dir_fd)


def test_missing_file_reported_by_secure_reader(config_copy: Path) -> None:
    dir_fd = open_directory(config_copy)
    try:
        with pytest.raises(ConfigurationError, match="missing configuration file"):
            read_relative(dir_fd, "absent.yaml")
    finally:
        os.close(dir_fd)


def test_unsupported_platform_fails_closed(
    config_copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(yaml_loader_module, "secure_open_supported", lambda: False)
    with pytest.raises(ConfigurationError, match="not supported on this platform"):
        load_config_bundle(config_copy)


def test_secure_open_supported_on_ci_platform() -> None:
    assert secure_open_supported()


def test_descriptors_are_closed(config_copy: Path) -> None:
    fd_dir = Path("/proc/self/fd")
    if not fd_dir.exists():
        pytest.skip("requires /proc")
    before = len(list(fd_dir.iterdir()))
    for _ in range(5):
        load_config_bundle(config_copy)
    assert len(list(fd_dir.iterdir())) <= before


def test_symlink_to_file_inside_config_dir_swapped_in_is_refused(
    config_copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Even a link pointing inside the directory is refused (no link-following at all)."""
    (config_copy / "risk.yaml").rename(config_copy / "risk.real")

    def swap() -> None:
        (config_copy / "risk.yaml").symlink_to(config_copy / "risk.real")

    monkeypatch.setattr(loader_module, "_discover", lambda _: set(loader_module.expected_files()))
    _swap_after_discovery(monkeypatch, swap)
    with pytest.raises(ConfigurationError, match="symbolic links are not permitted"):
        load_config_bundle(config_copy)


def test_file_growing_after_fstat_is_bounded(
    config_copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file that grows between fstat and read is still capped by the bounded read."""
    path = config_copy / "risk.yaml"
    path.write_bytes(b"#" * (MAX_CONFIG_BYTES + 10))
    real_fstat = os.fstat

    def understated_fstat(fd: int) -> os.stat_result:
        info = list(real_fstat(fd))
        info[6] = 10  # st_size as it was "before" the file grew
        return os.stat_result(info)

    monkeypatch.setattr(os, "fstat", understated_fstat)
    with pytest.raises(ConfigurationError, match="exceeds"):
        read_bounded(path)


def test_missing_parent_directory(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="missing configuration file"):
        read_bounded(tmp_path / "absent_dir" / "x.yaml")


def test_open_directory_refuses_symlink(config_copy: Path, tmp_path: Path) -> None:
    link = tmp_path / "dir_link"
    link.symlink_to(config_copy, target_is_directory=True)
    with pytest.raises(ConfigurationError, match="symbolic links are not permitted"):
        open_directory(link)


def test_os_error_mapping() -> None:
    import errno  # noqa: PLC0415

    mapping = yaml_loader_module._os_error
    assert "symbolic links" in str(mapping("f", OSError(errno.ELOOP, "loop")))
    assert "missing configuration file" in str(mapping("f", OSError(errno.ENOENT, "no")))
    assert "not a directory" in str(mapping("f", OSError(errno.ENOTDIR, "nd")))
    assert "cannot be read" in str(mapping("f", OSError(errno.EACCES, "denied")))
