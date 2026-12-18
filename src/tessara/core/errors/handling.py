"""Custom exceptions raised during parameter manipulation."""

from tessara.core.errors.validation import ValidationError

# --- ParameterSet Errors --------------------------------------------------------------------------


class MissingValueError(ValidationError):
    """
    Exception raised when a parameter is missing.
    """


class OverrideParameterError(Exception):
    """
    Exception raised when a parameter is overridden in a ParameterSet.
    """


class UnknownParameterError(KeyError):
    """
    Exception raised when a parameter name is not found in a ParameterSet.
    """
