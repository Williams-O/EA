"""Research-only strategy interfaces and indicators."""

from .signals import Signal, SignalDirection, StrategyConfig, evaluate_signal

__all__ = ["Signal", "SignalDirection", "StrategyConfig", "evaluate_signal"]
