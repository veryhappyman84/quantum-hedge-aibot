"""Command-line entry point: configuration validation and system info.

Exit codes: 0 success, 2 configuration or policy error.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from quantum_hedge import OPERATING_MODE, __version__
from quantum_hedge.configuration.loader import ConfigBundle, load_config_bundle
from quantum_hedge.configuration.settings import load_runtime_settings
from quantum_hedge.core.errors import QuantumHedgeError
from quantum_hedge.core.safety import execution_available
from quantum_hedge.strategies.registry import STRATEGY_REGISTRY

EXIT_OK = 0
EXIT_CONFIG_ERROR = 2


def _summary(bundle: ConfigBundle) -> dict[str, Any]:
    system = bundle.system
    return {
        "status": "OK",
        "project": system.project.name,
        "package_version": __version__,
        "config_version": bundle.version,
        "config_fingerprint": bundle.fingerprint,
        "mode": system.project.mode,
        "initial_virtual_nav": system.portfolio.initial_virtual_nav,
        "real_money_enabled": system.portfolio.real_money_enabled,
        "live_trading_enabled": system.execution.live_trading_enabled,
        "order_submission_enabled": system.execution.order_submission_enabled,
        "broker_trading_enabled": system.execution.broker_trading_enabled,
        "execution_available": execution_available(),
        "strategies": [
            {
                "strategy_id": d.strategy_id,
                "name": d.name,
                "variants": [v.variant_id for v in d.variants],
                "implementation_status": d.implementation_status,
            }
            for d in STRATEGY_REGISTRY.values()
        ],
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quantum-hedge",
        description=f"QUANTUM HEDGE AI research engine ({OPERATING_MODE}).",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    validate = sub.add_parser("validate-config", help="Validate every configuration file.")
    validate.add_argument(
        "--config-dir", type=Path, default=None, help="Defaults to QH_CONFIG_DIR or ./config."
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        settings = load_runtime_settings()
        config_dir: Path = args.config_dir or settings.config_dir
        bundle = load_config_bundle(config_dir)
    except QuantumHedgeError as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}, indent=2), file=sys.stderr)
        return EXIT_CONFIG_ERROR
    print(json.dumps(_summary(bundle), indent=2))
    return EXIT_OK
