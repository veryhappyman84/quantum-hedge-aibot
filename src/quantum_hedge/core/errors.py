"""Exception hierarchy. All failures are explicit and fail closed."""


class QuantumHedgeError(Exception):
    """Base class for all project errors."""


class ConfigurationError(QuantumHedgeError):
    """Configuration is missing, malformed, inconsistent or violates policy."""


class ExecutionProhibitedError(QuantumHedgeError):
    """Raised when anything attempts to enable trading, orders or real money."""


class SyntheticDataViolationError(QuantumHedgeError):
    """Raised when synthetic data is used outside an explicit test context."""


class RegistryError(QuantumHedgeError):
    """Strategy registry is inconsistent (duplicate or unknown identifiers)."""


class DatasetIntegrityError(QuantumHedgeError):
    """Dataset bytes do not match their provenance record, or provenance is invalid."""
