"""QUANTUM HEDGE AI - multi-asset quantitative research engine.

The system operates exclusively in ``RESEARCH_ONLY`` mode. It contains no
order-submission, broker-trading or real-money interfaces.
"""

from typing import Final

__version__: Final = "0.1.0"
OPERATING_MODE: Final = "RESEARCH_ONLY"

__all__ = ["OPERATING_MODE", "__version__"]
