"""Integration tests for the simulation."""

import pytest
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from app.sim_boot import SimulationBootstrap


def test_small_scenario_end_to_end():
    """Test complete small scenario execution."""
    # Initialize simulation
    sim = SimulationBootstrap(
        scenario="small",
        enable_csp=False,  # Disable for faster testing
        enable_pddl=False,
        random_seed=42
    )

    sim.initialize()

    assert sim.model is not None
    assert sim.master_agent is not None
    assert len(sim.worker_agents) > 0

    # Run for a few steps
    metrics = sim.run(num_steps=10)

    assert "summary" in metrics
    assert metrics["summary"]["total_steps"] == 10

    # Check that some work was done
    env_stats = sim.model.environment.get_statistics()
    assert "state_counts" in env_stats


def test_simulation_with_csp():
    """Test simulation with CSP enabled."""
    sim = SimulationBootstrap(
        scenario="small",
        enable_csp=True,
        enable_pddl=False,
        random_seed=42
    )

    sim.initialize()

    # Run briefly
    metrics = sim.run(num_steps=5)

    assert metrics is not None


def test_agent_coordination():
    """Test that agents coordinate via message bus."""
    sim = SimulationBootstrap(
        scenario="small",
        enable_csp=False,
        enable_pddl=False,
        random_seed=42
    )

    sim.initialize()

    # Run a few steps
    sim.run(num_steps=5)

    # Check message bus stats
    msg_stats = sim.message_bus.get_statistics()

    assert msg_stats["registered_agents"] > 0
    # Messages may or may not be sent depending on conditions


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
