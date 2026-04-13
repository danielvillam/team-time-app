from __future__ import annotations


__all__ = ("AppError", "InputValidationError", "BusinessRuleError")


class AppError(Exception):
    """Base error for business and UI friendly messages."""


class InputValidationError(AppError):
    """Raised when input file or configuration has invalid structure."""


class BusinessRuleError(AppError):
    """Raised when business rules cannot be satisfied."""
