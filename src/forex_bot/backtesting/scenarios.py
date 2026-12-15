"""Explicit, reproducible cost-sensitivity scenario execution."""

from dataclasses import dataclass
from datetime import datetime

from ..market_data.models import Candle, SymbolSpecifications
from ..strategy.signals import StrategyConfig
from .engine import BacktestCosts, BacktestResult, run_backtest


@dataclass(frozen=True, slots=True)
class BacktestScenario:
    """One named execution-cost assumption set; no defaults are inferred."""

    name: str
    costs: BacktestCosts


@dataclass(frozen=True, slots=True)
class BacktestScenarioResult:
    """Backtest output tied to the exact named cost assumptions used."""

    name: str
    costs: BacktestCosts
    result: BacktestResult


def run_cost_scenarios(
    candles: list[Candle],
    specs: SymbolSpecifications,
    scenarios: tuple[BacktestScenario, ...] | list[BacktestScenario],
    *,
    strategy: StrategyConfig | None = None,
    starting_balance: float = 10_000.0,
    evaluation_start_time: datetime | None = None,
) -> tuple[BacktestScenarioResult, ...]:
    """Run identical history/strategy windows under caller-supplied cost cases.

    The caller must explicitly provide every scenario, including any baseline.
    This function does not invent broker costs or label a scenario realistic.
    """
    if not scenarios:
        raise ValueError("At least one explicit cost scenario is required.")
    names = [scenario.name.strip() for scenario in scenarios]
    if any(not name for name in names):
        raise ValueError("Scenario names must be non-empty.")
    if len(set(names)) != len(names):
        raise ValueError("Scenario names must be unique.")

    results = []
    for scenario in scenarios:
        scenario.costs.validate()
        result = run_backtest(
            candles,
            specs,
            strategy=strategy,
            costs=scenario.costs,
            starting_balance=starting_balance,
            evaluation_start_time=evaluation_start_time,
        )
        results.append(BacktestScenarioResult(
            scenario.name, scenario.costs, result
        ))
    return tuple(results)
