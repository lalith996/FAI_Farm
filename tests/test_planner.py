"""Tests for PDDL planner."""

import pytest
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from planning.planner import FarmPlanner, ActionPlan


def test_planner_initialization():
    """Test planner initialization."""
    planner = FarmPlanner()
    assert planner is not None


def test_action_chain():
    """Test action chain generation."""
    planner = FarmPlanner()

    chain = planner._get_action_chain("unprepared", "ploughed")
    assert len(chain) == 1
    assert chain[0][0] == "plough"

    chain = planner._get_action_chain("unprepared", "sown")
    assert len(chain) == 2


def test_fallback_planner():
    """Test fallback planner."""
    planner = FarmPlanner()

    problem = {
        "grid_size": 10,
        "cell_states": {
            (0, 0): "unprepared",
            (0, 1): "ploughed",
            (1, 0): "sown"
        },
        "agent_positions": {
            "plough_0": (0, 0),
            "sowing_0": (0, 0)
        },
        "goal_states": {
            (0, 0): "ploughed",
            (0, 1): "sown"
        }
    }

    plans = planner._fallback_plan(problem)

    assert isinstance(plans, list)
    assert all(isinstance(p, ActionPlan) for p in plans)


def test_plan_validation():
    """Test plan validation."""
    planner = FarmPlanner()

    valid_plan = [
        ActionPlan("plough", "plough_0", (0, 0)),
        ActionPlan("sow", "sowing_0", (0, 0))
    ]

    assert planner.validate_plan(valid_plan, {}) == True

    invalid_plan = [
        ActionPlan("invalid_action", "agent_0", (0, 0))
    ]

    assert planner.validate_plan(invalid_plan, {}) == False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
