"""ST00-011: no secrets in the repository.

A lightweight pattern scan over every text file under version control scope
(everything except VCS internals, virtualenvs and caches). This complements,
but does not replace, a dedicated secret scanner in CI (see OPEN_ISSUES.md).
"""

import re
from pathlib import Path

import pytest

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "__pycache__",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
    ".hypothesis",
    "htmlcov",
    "node_modules",
    "data",
}
TEXT_SUFFIXES = {
    ".py",
    ".md",
    ".toml",
    ".yaml",
    ".yml",
    ".json",
    ".txt",
    ".cfg",
    ".ini",
    ".example",
    ".lock",
    "",
}

SECRET_PATTERNS: dict[str, re.Pattern[str]] = {
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "aws_access_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "github_token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "slack_token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
    "telegram_bot_token": re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b"),
    "openai_style_key": re.compile(r"\bsk-[A-Za-z0-9]{32,}\b"),
    "generic_assignment": re.compile(
        r"(?i)\b(api[_-]?key|secret|password|passwd|token|access[_-]?key)\b\s*[:=]\s*"
        r"['\"]?(?!\s*$)(?!<)(?!\$\{)(?!changeme)[A-Za-z0-9/+_\-]{16,}"
    ),
}


def _candidate_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        if any(part in EXCLUDED_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_file() and (path.suffix in TEXT_SUFFIXES or path.name.startswith(".")):
            files.append(path)
    return files


@pytest.mark.acceptance("ST00-011")
def test_no_secret_patterns(repo_root: Path) -> None:
    findings: list[str] = []
    this_file = Path(__file__).resolve()
    for path in _candidate_files(repo_root):
        if path.resolve() == this_file:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for name, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                findings.append(f"{path.relative_to(repo_root)}: {name}")
    assert findings == []


@pytest.mark.acceptance("ST00-011")
def test_no_env_files_committed(repo_root: Path) -> None:
    env_files = [
        p.relative_to(repo_root).as_posix()
        for p in repo_root.glob("**/.env*")
        if not any(part in EXCLUDED_DIRS for part in p.relative_to(repo_root).parts)
    ]
    assert env_files == [".env.example"]


@pytest.mark.acceptance("ST00-011")
def test_env_example_contains_no_values(repo_root: Path) -> None:
    for line in (repo_root / ".env.example").read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        name, _, value = stripped.partition("=")
        assert name.startswith("QH_"), f"unexpected variable {name}"
        assert value in {"", "config", "development", "INFO"}, f"{name} carries a value"


@pytest.mark.acceptance("ST00-011")
def test_gitignore_blocks_secrets(repo_root: Path) -> None:
    ignored = (repo_root / ".gitignore").read_text(encoding="utf-8").splitlines()
    for entry in (".env", "*.pem", "*.key", "secrets/"):
        assert entry in ignored


@pytest.mark.parametrize(
    ("sample", "name"),
    [
        ("token = " + "ghp_" + "a" * 36, "github_token"),
        ("-----BEGIN " + "PRIVATE KEY-----", "private_key"),
        ("api_key: " + "Zx9" * 8, "generic_assignment"),
    ],
)
def test_patterns_detect_known_bad_samples(sample: str, name: str) -> None:
    assert SECRET_PATTERNS[name].search(sample)


def test_patterns_ignore_placeholders() -> None:
    assert not SECRET_PATTERNS["generic_assignment"].search("API_KEY=")
    assert not SECRET_PATTERNS["generic_assignment"].search("api_key: <set-in-env>")
