import random

from src.decision.strategy import StrategyManager


def test_strategy_selection_deterministic():
    strategies = {
        "aggressive": {
            "priority": 10,
            "conditions": {"hp": {"min": 70}},
            "skill_rotation": [1, 2, 3],
            "target_priority": ["monster"],
        },
        "defensive": {
            "priority": 5,
            "conditions": {"hp": {"max": 40}},
            "skill_rotation": [8, 9],
            "target_priority": [],
        },
    }

    manager = StrategyManager({"strategies": strategies})
    s1 = manager.select_strategy({"hp": 80})
    assert s1.name == "aggressive"
    assert manager.get_skill_rotation() == [1, 2, 3]

    s2 = manager.select_strategy({"hp": 30})
    assert s2.name == "defensive"


def test_strategy_tie_breaker():
    random.seed(1)
    strategies = {
        "s1": {"priority": 10, "conditions": {"hp": {"min": 10}}},
        "s2": {"priority": 10, "conditions": {"hp": {"min": 10}}},
    }
    manager = StrategyManager({"strategies": strategies})
    s = manager.select_strategy({"hp": 50})
    assert s.name in ("s1", "s2")
