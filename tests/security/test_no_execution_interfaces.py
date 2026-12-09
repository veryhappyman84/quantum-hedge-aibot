"""ST00-015: no order-execution or broker-trading interfaces exist in the codebase.

The scan inspects identifiers (function, class, attribute, argument and import
names) in the Python AST of ``src/`` rather than raw text, so documentation can
still state what is prohibited.
"""

import ast
import tomllib
from collections.abc import Iterator
from pathlib import Path

import pytest

FORBIDDEN_IDENTIFIER_FRAGMENTS = (
    "submit_order",
    "place_order",
    "send_order",
    "cancel_order",
    "modify_order",
    "create_order",
    "execute_order",
    "execute_trade",
    "order_router",
    "route_order",
    "broker_client",
    "trading_client",
    "live_trade",
    "market_order",
    "limit_order",
)

FORBIDDEN_IMPORT_ROOTS = {
    "ib_insync",
    "ib_async",
    "ibapi",
    "alpaca",
    "alpaca_trade_api",
    "ccxt",
    "binance",
    "tda",
    "schwab",
    "robin_stocks",
    "oandapyV20",
    "tradier",
    "requests",
    "httpx",
    "aiohttp",
    "urllib3",
    "websocket",
    "websockets",
    "socket",
}

FORBIDDEN_DISTRIBUTIONS = {
    "ib-insync",
    "ib-async",
    "ibapi",
    "alpaca-py",
    "alpaca-trade-api",
    "ccxt",
    "python-binance",
    "schwab-py",
    "robin-stocks",
    "oandapyv20",
}


def _python_files(root: Path) -> list[Path]:
    return sorted(root.rglob("*.py"))


def _identifiers(tree: ast.AST) -> Iterator[str]:
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            yield node.name
        elif isinstance(node, ast.Name):
            yield node.id
        elif isinstance(node, ast.Attribute):
            yield node.attr
        elif isinstance(node, ast.arg):
            yield node.arg
        elif isinstance(node, ast.alias):
            yield node.asname or node.name


def _imports(tree: ast.AST) -> Iterator[str]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.module.split(".")[0]


@pytest.fixture(scope="module")
def source_trees(repo_root: Path) -> dict[Path, ast.AST]:
    files = _python_files(repo_root / "src")
    assert files, "no source files found"
    return {f: ast.parse(f.read_text(encoding="utf-8"), filename=str(f)) for f in files}


@pytest.mark.acceptance("ST00-015")
def test_no_order_identifiers(source_trees: dict[Path, ast.AST]) -> None:
    offenders = sorted(
        f"{path.name}:{identifier}"
        for path, tree in source_trees.items()
        for identifier in _identifiers(tree)
        if any(fragment in identifier.lower() for fragment in FORBIDDEN_IDENTIFIER_FRAGMENTS)
    )
    assert offenders == []


@pytest.mark.acceptance("ST00-015")
def test_no_broker_or_network_imports(source_trees: dict[Path, ast.AST]) -> None:
    offenders = sorted(
        f"{path.name}:{module}"
        for path, tree in source_trees.items()
        for module in _imports(tree)
        if module in FORBIDDEN_IMPORT_ROOTS
    )
    assert offenders == []


@pytest.mark.acceptance("ST00-015")
def test_no_broker_sdk_in_lockfile(repo_root: Path) -> None:
    lock = tomllib.loads((repo_root / "uv.lock").read_text(encoding="utf-8"))
    locked = {p["name"].lower() for p in lock["package"]}
    assert not (locked & FORBIDDEN_DISTRIBUTIONS)


@pytest.mark.acceptance("ST00-015")
def test_no_http_server_or_order_endpoint(repo_root: Path) -> None:
    """Stage 00 exposes no network surface at all; the API package is a boundary only."""
    api_files = _python_files(repo_root / "src" / "quantum_hedge" / "api")
    assert [f.name for f in api_files] == ["__init__.py"]
    for path in _python_files(repo_root / "src"):
        text = path.read_text(encoding="utf-8").lower()
        assert "/order" not in text, f"{path} mentions an order route"


def test_scanner_detects_violations() -> None:
    """Guard against a vacuous scan: the detector must flag a known-bad snippet."""
    bad = ast.parse("import ccxt\nclass BrokerClient:\n    def submit_order(self, qty): ...\n")
    assert any("submit_order" in i for i in _identifiers(bad))
    assert "ccxt" in set(_imports(bad))
