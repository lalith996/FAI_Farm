"""Simulation bootstrap - initializes and runs the farm simulation."""

import sys
from pathlib import Path
import logging
from typing import Dict, Any, Optional

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from simulation.model import FarmModel
from agents.master_agent import MasterAgent
from agents.plough_agent import PloughAgent
from agents.sowing_agent import SowingAgent
from agents.water_agent import WateringAgent
from agents.harvest_agent import HarvestingAgent
from agents.obstacle_agent import ObstacleAgent
from agents.drone_agent import DroneAgent
from orchestration.messages import MessageBus
from orchestration.blackboard import Blackboard
from orchestration.langgraph_setup import OrchestrationGraph


def setup_logging(level: str = "INFO") -> None:
    """
    Setup logging configuration.

    Args:
        level: Logging level
    """
    logging.basicConfig(
        level=getattr(logging, level),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('data/simulation.log'),
            logging.StreamHandler()
        ]
    )


def create_scenario(scenario_name: str) -> Dict[str, Any]:
    """
    Create scenario configuration.

    Args:
        scenario_name: Name of scenario (small, medium, large)

    Returns:
        Scenario configuration dictionary
    """
    scenarios = {
        "small": {
            "grid_size": 10,
            "num_plough": 1,
            "num_sowing": 1,
            "num_watering": 1,
            "num_harvesting": 1,
            "num_drone": 1,
            "resources": {"tractors": 1, "water_pumps": 1},
            "steps": 50
        },
        "medium": {
            "grid_size": 25,
            "num_plough": 2,
            "num_sowing": 2,
            "num_watering": 2,
            "num_harvesting": 1,
            "num_drone": 1,
            "resources": {"tractors": 2, "water_pumps": 2},
            "steps": 100
        },
        "large": {
            "grid_size": 50,
            "num_plough": 3,
            "num_sowing": 3,
            "num_watering": 3,
            "num_harvesting": 2,
            "num_drone": 2,
            "resources": {"tractors": 3, "water_pumps": 3},
            "steps": 150
        }
    }

    return scenarios.get(scenario_name, scenarios["small"])


class SimulationBootstrap:
    """Bootstrap class for initializing and running simulation."""

    def __init__(
        self,
        scenario: str = "small",
        enable_csp: bool = True,
        enable_pddl: bool = True,
        random_seed: Optional[int] = None
    ):
        """
        Initialize simulation bootstrap.

        Args:
            scenario: Scenario name
            enable_csp: Enable CSP scheduling
            enable_pddl: Enable PDDL planning
            random_seed: Random seed
        """
        self.scenario_config = create_scenario(scenario)
        self.enable_csp = enable_csp
        self.enable_pddl = enable_pddl
        self.random_seed = random_seed

        # Core components
        self.message_bus = MessageBus()
        self.blackboard = Blackboard()
        self.orchestration = OrchestrationGraph(self.message_bus, self.blackboard)

        # Model and agents
        self.model: Optional[FarmModel] = None
        self.master_agent: Optional[MasterAgent] = None
        self.worker_agents = []

        self.logger = logging.getLogger("SimulationBootstrap")

    def initialize(self) -> None:
        """Initialize all components."""
        self.logger.info(f"Initializing simulation with scenario: {self.scenario_config}")

        # Create Mesa model
        self.model = FarmModel(
            grid_size=self.scenario_config["grid_size"],
            num_plough_agents=self.scenario_config["num_plough"],
            num_sowing_agents=self.scenario_config["num_sowing"],
            num_watering_agents=self.scenario_config["num_watering"],
            num_harvesting_agents=self.scenario_config["num_harvesting"],
            num_drone_agents=self.scenario_config["num_drone"],
            random_seed=self.random_seed
        )

        # Create master agent
        self.master_agent = MasterAgent(
            agent_id="master",
            message_bus=self.message_bus,
            blackboard=self.blackboard,
            kb_path="reasoning/kb_facts.json",
            enable_csp=self.enable_csp,
            enable_pddl=self.enable_pddl
        )

        # Set master agent in model
        self.model.set_master_agent(self.master_agent)

        # Create worker agents
        self._create_worker_agents()

        # Register all agents with message bus
        for agent in self.worker_agents:
            self.message_bus.register_agent(agent.agent_id)
            self.model.add_agent(agent)

            # Update blackboard with initial agent state
            self.blackboard.update_agent_state(
                agent.agent_id,
                agent.get_status_report()
            )

        self.logger.info(f"Initialized {len(self.worker_agents)} worker agents")

    def _create_worker_agents(self) -> None:
        """Create all worker agents."""
        grid_size = self.scenario_config["grid_size"]
        start_pos = (0, 0)

        # Create plough agents
        for i in range(self.scenario_config["num_plough"]):
            agent = PloughAgent(f"plough_{i}", start_pos)
            self.worker_agents.append(agent)

        # Create sowing agents
        for i in range(self.scenario_config["num_sowing"]):
            agent = SowingAgent(f"sowing_{i}", start_pos)
            self.worker_agents.append(agent)

        # Create watering agents
        for i in range(self.scenario_config["num_watering"]):
            agent = WateringAgent(f"watering_{i}", start_pos)
            self.worker_agents.append(agent)

        # Create harvesting agents
        for i in range(self.scenario_config["num_harvesting"]):
            agent = HarvestingAgent(f"harvesting_{i}", start_pos)
            self.worker_agents.append(agent)

        # Create obstacle agents
        agent = ObstacleAgent("obstacle_0", start_pos)
        self.worker_agents.append(agent)

        # Create drone agents
        for i in range(self.scenario_config["num_drone"]):
            agent = DroneAgent(f"drone_{i}", start_pos)
            self.worker_agents.append(agent)

    def run(self, num_steps: Optional[int] = None) -> Dict[str, Any]:
        """
        Run the simulation.

        Args:
            num_steps: Number of steps to run (or use scenario default)

        Returns:
            Simulation results
        """
        if not self.model or not self.master_agent:
            raise RuntimeError("Simulation not initialized. Call initialize() first.")

        steps = num_steps or self.scenario_config["steps"]

        self.logger.info(f"Running simulation for {steps} steps")

        # Run simulation
        for step in range(steps):
            # Orchestrate master-worker interaction
            self.orchestration.coordinate_master_worker(
                self.master_agent,
                self.worker_agents,
                self.model.environment
            )

            # Step the model
            self.model.step()

            if step % 10 == 0:
                self.logger.info(f"Step {step}/{steps} completed")

        # Collect final metrics
        metrics = self.model.get_metrics()

        self.logger.info("Simulation completed")
        self.logger.info(f"Final metrics: {metrics['summary']}")

        return metrics

    def save_results(self, filepath: str = "data/simulation_results.csv") -> None:
        """
        Save simulation results.

        Args:
            filepath: Output file path
        """
        if not self.model:
            return

        metrics = self.model.get_metrics()
        df = metrics["dataframe"]

        # Create data directory if it doesn't exist
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)

        df.to_csv(filepath, index=True)
        self.logger.info(f"Saved results to {filepath}")

        # Save reasoning trace
        if self.master_agent:
            self.master_agent.save_reasoning_trace("data/reasoning_trace.txt")

    def get_final_state(self) -> Dict[str, Any]:
        """
        Get final simulation state.

        Returns:
            State dictionary
        """
        if not self.model:
            return {}

        return self.model.get_state()
