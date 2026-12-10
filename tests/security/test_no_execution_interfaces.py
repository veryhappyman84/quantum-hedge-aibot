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
    "ssl",
    # AUD-012: process execution, native code, code loading and other network stacks
    "subprocess",
    "ctypes",
    "cffi",
    "multiprocessing",
    "pickle",
    "marshal",
    "shelve",
    "importlib",
    "runpy",
    "http",
    "urllib",
    "ftplib",
    "smtplib",
    "telnetlib",
    "xmlrpc",
    "socketserver",
    "grpc",
    "paramiko",
}

DANGEROUS_BUILTIN_CALLS = {"eval", "exec", "compile", "__import__", "breakpoint"}
DANGEROUS_MODULE_CALLS = {
    "os": {
        "system",
        "popen",
        "fork",
        "forkpty",
        "kill",
        "execv",
        "execve",
        "execl",
        "execle",
        "execlp",
        "execlpe",
        "execvp",
        "execvpe",
        "spawnl",
        "spawnle",
        "spawnv",
        "spawnve",
        "posix_spawn",
        "posix_spawnp",
        "startfile",
    },
    "importlib": {"import_module", "__import__", "reload"},
    "builtins": DANGEROUS_BUILTIN_CALLS,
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


def _dangerous_calls(tree: ast.AST) -> Iterator[str]:
    """Dynamic code loading / process execution, including ``from os import system`` aliases."""
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in DANGEROUS_MODULE_CALLS:
            for alias in node.names:
                if alias.name in DANGEROUS_MODULE_CALLS[node.module]:
                    yield f"from {node.module} import {alias.name}"
                    aliases[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and (
            func.id in DANGEROUS_BUILTIN_CALLS or func.id in aliases
        ):
            yield aliases.get(func.id, func.id)
        elif (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.attr in DANGEROUS_MODULE_CALLS.get(func.value.id, set())
        ):
            yield f"{func.value.id}.{func.attr}"
        elif isinstance(func, ast.Name) and func.id == "getattr" and len(node.args) >= 2:
            target, name = node.args[0], node.args[1]
            if isinstance(target, ast.Name) and target.id in DANGEROUS_MODULE_CALLS:
                # Constant lookups of non-dangerous attributes (e.g. os.O_NOFOLLOW flags)
                # are allowed; dangerous names and dynamic (non-constant) names are not.
                constant = name.value if isinstance(name, ast.Constant) else None
                if not isinstance(constant, str) or constant in DANGEROUS_MODULE_CALLS[target.id]:
                    yield f"getattr({target.id}, ...)"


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
def test_no_dynamic_code_loading_or_process_execution(source_trees: dict[Path, ast.AST]) -> None:
    offenders = sorted(
        f"{path.name}:{call}"
        for path, tree in source_trees.items()
        for call in _dangerous_calls(tree)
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


@pytest.mark.parametrize(
    ("snippet", "expected"),
    [
        ("__import__('ccxt')", "__import__"),
        ("eval('1')", "eval"),
        ("exec('x=1')", "exec"),
        ("import os\nos.system('ls')", "os.system"),
        ("import os\nos.posix_spawn('/bin/sh', [], {})", "os.posix_spawn"),
        ("import importlib\nimportlib.import_module('ccxt')", "importlib.import_module"),
        ("from os import system as s\ns('ls')", "os.system"),
        ("import os\ngetattr(os, 'system')('ls')", "getattr(os, ...)"),
    ],
)
def test_dynamic_call_detector(snippet: str, expected: str) -> None:
    assert expected in set(_dangerous_calls(ast.parse(snippet)))


@pytest.mark.parametrize(
    ("snippet", "flagged"),
    [
        ("import os\ngetattr(os, 'O_NOFOLLOW', 0)", False),
        ("import os\ngetattr(os, 'system')", True),
        ("import os\nname = 'sys' + 'tem'\ngetattr(os, name)", True),
        ("import importlib\ngetattr(importlib, 'import_module')", True),
    ],
)
def test_getattr_detection_is_precise(snippet: str, flagged: bool) -> None:
    found = any(c.startswith("getattr(") for c in _dangerous_calls(ast.parse(snippet)))
    assert found is flagged


def test_dynamic_call_detector_ignores_benign_attributes() -> None:
    benign = ast.parse("bundle.system.project\nconfig.compile_flags\nx.eval_mode()\n")
    assert list(_dangerous_calls(benign)) == []


@pytest.mark.parametrize("module", ["subprocess", "importlib", "urllib.request", "http.client"])
def test_import_detector_covers_dynamic_loading_modules(module: str) -> None:
    assert module.split(".", maxsplit=1)[0] in set(_imports(ast.parse(f"import {module}")))


RUNTIME_PROBE = """
import importlib, json, pkgutil, sys

BLOCKED = (
    "socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto",
    "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn",
    "os.fork", "os.forkpty", "ctypes.dlopen", "urllib.Request", "http.client.connect",
)

def hook(event, args):
    if event.startswith(BLOCKED):
        raise RuntimeError(f"forbidden runtime event: {event}")

sys.addaudithook(hook)

import quantum_hedge
names = [m.name for m in pkgutil.walk_packages(quantum_hedge.__path__, "quantum_hedge.")]
for name in names:
    if name != "quantum_hedge.__main__":
        importlib.import_module(name)

from quantum_hedge.cli import main
code = main(["validate-config", "--config-dir", sys.argv[1]])
print(json.dumps({"exit": code, "modules": len(names)}), file=sys.stderr)
sys.exit(code)
"""


@pytest.mark.acceptance("ST00-015")
def test_runtime_audit_hook_sees_no_network_or_process_activity(
    repo_root: Path, tmp_path: Path
) -> None:
    """AUD-012: complement static scanning with a runtime check (CPython audit hooks)."""
    import subprocess  # noqa: PLC0415 - test-only, not part of src
    import sys  # noqa: PLC0415

    probe = tmp_path / "probe.py"
    probe.write_text(RUNTIME_PROBE, encoding="utf-8")
    env = {"PATH": "/usr/bin:/bin", "QH_ENVIRONMENT": "test"}
    result = subprocess.run(  # noqa: S603 - fixed interpreter and script
        [sys.executable, "-I", str(probe), str(repo_root / "config")],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "forbidden runtime event" not in result.stderr
    assert '"status": "OK"' in result.stdout


@pytest.mark.parametrize(
    "violation",
    [
        "import socket\nsocket.getaddrinfo('localhost', 80)\n",
        "import subprocess\nsubprocess.Popen(['true'])\n",
        "import os\nos.system('true')\n",
    ],
)
def test_runtime_audit_hook_negative_control(tmp_path: Path, violation: str) -> None:
    """The probe must actually catch forbidden activity (guards against a vacuous check)."""
    import subprocess  # noqa: PLC0415
    import sys  # noqa: PLC0415

    script = RUNTIME_PROBE.replace(
        "from quantum_hedge.cli import main", violation + "from quantum_hedge.cli import main"
    )
    probe = tmp_path / "probe_negative.py"
    probe.write_text(script, encoding="utf-8")
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-I", str(probe), str(tmp_path)],
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin"},
        timeout=120,
        check=False,
    )
    assert result.returncode != 0
    assert "forbidden runtime event" in result.stderr
