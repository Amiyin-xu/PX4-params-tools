"""Exceptions exposed by the public PX4 parameter API."""


class PX4ApiError(RuntimeError):
    """Base class for public API errors."""


class PX4ConnectionError(PX4ApiError):
    """Raised when a MAVLink read or write operation cannot complete."""


class PX4ParameterError(PX4ApiError, ValueError):
    """Raised when a requested parameter or value is invalid."""
