"""Tests for agents."""

import pytest
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from agents.agent_base import AgentBase, AgentType, Task
from agents.plough_agent import PloughAgent
from agents.sowing_agent import SowingAgent
from simulation.farm_env import FarmEnvironment


def test_agent_initialization():
    """Test agent initialization."""
    agent = PloughAgent("test_plough", (0, 0))

    assert agent.agent_id == "test_plough"
    assert agent.agent_type == AgentType.PLOUGH
    assert agent.position == (0, 0)
    assert agent.status.value == "idle"


def test_task_assignment():
    """Test task assignment to agent."""
    agent = PloughAgent("test_plough", (0, 0))

    task = Task(
        task_id="task_1",
        task_type="plough",
        target_location=(5, 5),
        priority=5
    )

    agent.assign_task(task)

    assert len(agent.task_queue) == 1
    assert agent.task_queue[0].task_id == "task_1"


def test_path_planning():
    """Test A* path planning."""
    agent = PloughAgent("test_plough", (0, 0))

    path = agent.plan_path(
        start=(0, 0),
        goal=(3, 3),
        grid_size=10,
        obstacles=[]
    )

    assert len(path) > 0
    assert path[0] == (0, 0)
    assert path[-1] == (3, 3)


def test_plough_action():
    """Test ploughing action."""
    agent = PloughAgent("test_plough", (0, 0))
    env = FarmEnvironment(grid_size=10)

    success = agent.perform_action(env)

    assert success == True
    cell = env.get_cell(0, 0)
    assert cell.state.value == "ploughed"


def test_sowing_action():
    """Test sowing action."""
    agent = SowingAgent("test_sowing", (0, 0))
    env = FarmEnvironment(grid_size=10)

    # First plough the cell
    env.plough_cell(0, 0)

    # Then sow
    success = agent.perform_action(env)

    assert success == True
    cell = env.get_cell(0, 0)
    assert cell.state.value == "sown"
    assert cell.crop_type == "wheat"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
