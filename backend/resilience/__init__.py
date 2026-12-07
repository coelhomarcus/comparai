"""Mecanismos de tolerância a falhas: circuit breaker e retry."""

from .circuit_breaker import CircuitBreaker
from .retry import RetryPolicy

__all__ = ["CircuitBreaker", "RetryPolicy"]
