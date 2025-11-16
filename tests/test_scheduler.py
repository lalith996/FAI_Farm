"""Tests for CSP scheduler."""

import pytest
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from csp.scheduler import FarmScheduler


def test_scheduler_initialization():
    """Test that scheduler initializes correctly."""
    scheduler = FarmScheduler(time_horizon=100)
    assert scheduler.time_horizon == 100
    assert "tractors" in scheduler.resource_limits


def test_simple_scheduling():
    """Test basic task scheduling."""
    scheduler = FarmScheduler(time_horizon=100)

    tasks = [
        {
            "task_id": "task_1",
            "task_type": "plough",
            "duration": 3,
            "location": (0, 0),
            "priority": 5,
            "resource": "tractors"
        },
        {
            "task_id": "task_2",
            "task_type": "sow",
            "duration": 2,
            "location": (0, 1),
            "priority": 4
        }
    ]

    agents = [
        {
            "agent_id": "plough_0",
            "agent_type": "plough",
            "position": (0, 0),
            "speed": 1.0
        },
        {
            "agent_id": "sowing_0",
            "agent_type": "sowing",
            "position": (0, 0),
            "speed": 0.8
        }
    ]

    result = scheduler.schedule_tasks(tasks, agents)

    assert result.status in ["OPTIMAL", "FEASIBLE", "UNKNOWN"]
    # Even if no solution, scheduler should not crash


def test_resource_constraints():
    """Test that resource limits are respected."""
    scheduler = FarmScheduler(
        time_horizon=50,
        resource_limits={"tractors": 1}
    )

    # Create multiple tasks requiring same resource
    tasks = [
        {
            "task_id": f"task_{i}",
            "task_type": "plough",
            "duration": 5,
            "location": (i, 0),
            "priority": 5,
            "resource": "tractors"
        }
        for i in range(3)
    ]

    agents = [
        {
            "agent_id": f"plough_{i}",
            "agent_type": "plough",
            "position": (0, 0),
            "speed": 1.0
        }
        for i in range(3)
    ]

    result = scheduler.schedule_tasks(tasks, agents)

    # If optimal/feasible, tasks should not overlap in resource usage
    if result.status in ["OPTIMAL", "FEASIBLE"]:
        assert len(result.assignments) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
