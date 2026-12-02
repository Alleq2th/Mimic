"""
Exceptions for external AI creative and review providers.
"""
from typing import Any, Dict, Optional
from ..core.errors import MimicError


class CreativeAIError(MimicError):
    """Base exception for external creative AI provider failures."""

    def __init__(
        self,
        message: str,
        provider: str = "ai_provider",
        status_code: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        code = status_code if (status_code and 400 <= status_code < 600) else 502
        super().__init__(
            message=message,
            error_code=f"{provider.upper()}_ERROR",
            status_code=code,
            details=details or {},
        )
        self.provider = provider

    def __str__(self) -> str:
        code_str = f" [HTTP {self.status_code}]" if self.status_code else ""
        return f"{self.provider.upper()} Error{code_str}: {self.message}"


# --- Gemini Exceptions ---

class GeminiAPIError(CreativeAIError):
    """Raised when Google Gemini API encounters an error."""

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message=message, provider="gemini", status_code=status_code, details=details)


class GeminiAuthenticationError(GeminiAPIError):
    """Raised when GEMINI_API_KEY is invalid, unauthorized, or missing."""


class GeminiRateLimitError(GeminiAPIError):
    """Raised when Google Gemini rate limits (429 / RESOURCE_EXHAUSTED) are exceeded."""


class GeminiModelNotFoundError(GeminiAPIError):
    """Raised when the specified Gemini model is unavailable or discontinued."""


class GeminiResponseValidationError(GeminiAPIError):
    """Raised when Gemini returns malformed JSON or a response violating Mimic schemas."""


# --- Grok Exceptions ---

class GrokAPIError(CreativeAIError):
    """Raised when xAI Grok API encounters an error."""

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message=message, provider="xai", status_code=status_code, details=details)


class GrokAuthenticationError(GrokAPIError):
    """Raised when XAI_API_KEY is invalid, unauthorized, or missing."""


class GrokRateLimitError(GrokAPIError):
    """Raised when xAI rate limits (429) are exceeded."""


class GrokModelNotFoundError(GrokAPIError):
    """Raised when the specified Grok model is unavailable or discontinued."""


class GrokResponseValidationError(GrokAPIError):
    """Raised when Grok returns malformed JSON or invalid review structure."""


class GeminiTimeoutError(GeminiAPIError):
    """Raised when a request to Gemini API times out."""
    def __init__(self, message: str = "Gemini API request timed out"):
        super().__init__(message=message, status_code=504)


class GrokTimeoutError(GrokAPIError):
    """Raised when a request to xAI Grok API times out."""
    def __init__(self, message: str = "xAI Grok request timed out"):
        super().__init__(message=message, status_code=504)
