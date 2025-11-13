"""Mesa model for the farming simulation."""

from mesa import Model
from mesa.time import RandomActivation
from mesa.datacollection import DataCollector
from typing import List, Tuple, Dict, Any, Optional
import logging
from .farm_env import FarmEnvironment
from .plot_cell import CellState


class FarmModel(Model):
    """Mesa model for multi-agent farm simulation."""

    def __init__(
        self,
        grid_size: int = 25,
        num_plough_agents: int = 1,
        num_sowing_agents: int = 1,
        num_watering_agents: int = 1,
        num_harvesting_agents: int = 1,
        num_drone_agents: int = 1,
        obstacles: Optional[List[Tuple[int, int]]] = None,
        random_seed: Optional[int] = None
    ):
        """
        Initialize the farm model.

        Args:
            grid_size: Size of the farm grid
            num_plough_agents: Number of ploughing agents
            num_sowing_agents: Number of sowing agents
            num_watering_agents: Number of watering agents
            num_harvesting_agents: Number of harvesting agents
            num_drone_agents: Number of drone agents
            obstacles: List of obstacle positions
            random_seed: Random seed for reproducibility
        """
        super().__init__()

        self.grid_size = grid_size
        self.random_seed = random_seed

        # Initialize environment
        if obstacles is None:
            # Generate some random obstacles
            obstacles = self._generate_obstacles(grid_size)

        self.environment = FarmEnvironment(
            grid_size=grid_size,
            obstacle_positions=obstacles,
            random_seed=random_seed
        )

        # Agent counts
        self.num_plough = num_plough_agents
        self.num_sowing = num_sowing_agents
        self.num_watering = num_watering_agents
        self.num_harvesting = num_harvesting_agents
        self.num_drone = num_drone_agents

        # Scheduler for agent activation
        self.schedule = RandomActivation(self)

        # Agents will be added by the orchestration layer
        self.agents_list = []

        # Master agent reference (to be set externally)
        self.master_agent = None

        # Metrics tracking
        self.datacollector = DataCollector(
            model_reporters={
                "Total_Harvested": lambda m: m.environment.total_harvested,
                "Total_Water_Used": lambda m: m.environment.total_water_used,
                "Disease_Incidents": lambda m: m.environment.disease_incidents,
                "Unprepared_Cells": lambda m: len(m.environment.get_cells_by_state(CellState.UNPREPARED)),
                "Ploughed_Cells": lambda m: len(m.environment.get_cells_by_state(CellState.PLOUGHED)),
                "Growing_Cells": lambda m: len(m.environment.get_cells_by_state(CellState.GROWING)),
                "Ready_Harvest_Cells": lambda m: len(m.environment.get_cells_by_state(CellState.READY_TO_HARVEST)),
                "Harvested_Cells": lambda m: len(m.environment.get_cells_by_state(CellState.HARVESTED)),
                "Diseased_Cells": lambda m: len(m.environment.get_cells_by_state(CellState.DISEASED)),
                "Active_Agents": lambda m: len([a for a in m.agents_list if hasattr(a, 'status') and a.status.value != 'idle']),
                "Completed_Tasks": lambda m: sum([getattr(a, 'tasks_completed_count', 0) for a in m.agents_list]),
                "Total_Distance": lambda m: sum([getattr(a, 'total_distance_traveled', 0) for a in m.agents_list])
            }
        )

        self.running = True
        self.current_step = 0

        self.logger = logging.getLogger("FarmModel")
        self.logger.info(f"Initialized model with {grid_size}x{grid_size} grid")

    def _generate_obstacles(self, grid_size: int) -> List[Tuple[int, int]]:
        """
        Generate random obstacle positions.

        Args:
            grid_size: Size of the grid

        Returns:
            List of obstacle positions
        """
        import random
        num_obstacles = max(1, grid_size // 10)  # ~10% obstacles
        obstacles = []

        for _ in range(num_obstacles):
            x = random.randint(0, grid_size - 1)
            y = random.randint(0, grid_size - 1)
            obstacles.append((x, y))

        return obstacles

    def add_agent(self, agent: Any) -> None:
        """
        Add an agent to the model.

        Args:
            agent: The agent to add
        """
        self.agents_list.append(agent)
        self.schedule.add(agent)
        self.logger.debug(f"Added agent: {agent.agent_id}")

    def set_master_agent(self, master_agent: Any) -> None:
        """
        Set the master agent.

        Args:
            master_agent: The master agent instance
        """
        self.master_agent = master_agent
        self.logger.info("Master agent set")

    def step(self) -> None:
        """Advance the model by one step."""
        self.current_step += 1

        # Step 1: Environment growth
        self.environment.step_growth()

        # Step 2: Master agent reasoning and planning (if present)
        if self.master_agent:
            self.master_agent.step(self.environment)

        # Step 3: Worker agents execute tasks
        self.schedule.step()

        # Step 4: Collect data
        self.datacollector.collect(self)

        if self.current_step % 10 == 0:
            self.logger.info(f"Step {self.current_step} completed")

    def get_state(self) -> Dict[str, Any]:
        """
        Get current model state.

        Returns:
            Dictionary with model state
        """
        return {
            "step": self.current_step,
            "environment": self.environment.get_statistics(),
            "agents": [
                agent.get_status_report()
                for agent in self.agents_list
                if hasattr(agent, 'get_status_report')
            ],
            "grid_state": self.environment.get_grid_state().tolist()
        }

    def get_metrics(self) -> Dict[str, Any]:
        """
        Get collected metrics.

        Returns:
            Dictionary with metrics data
        """
        df = self.datacollector.get_model_vars_dataframe()
        return {
            "dataframe": df,
            "summary": {
                "total_steps": self.current_step,
                "final_harvest": self.environment.total_harvested,
                "total_water": self.environment.total_water_used,
                "disease_count": self.environment.disease_incidents,
                "completion_rate": len(self.environment.get_cells_by_state(CellState.HARVESTED)) / (self.grid_size ** 2)
            }
        }

    def reset(self) -> None:
        """Reset the model."""
        self.environment.reset()
        self.current_step = 0

        # Reset agents
        for agent in self.agents_list:
            if hasattr(agent, 'completed_tasks'):
                agent.completed_tasks = []
            if hasattr(agent, 'task_queue'):
                agent.task_queue = []
            if hasattr(agent, 'tasks_completed_count'):
                agent.tasks_completed_count = 0
            if hasattr(agent, 'total_distance_traveled'):
                agent.total_distance_traveled = 0.0

        self.logger.info("Model reset")

    def run_simulation(self, num_steps: int) -> Dict[str, Any]:
        """
        Run simulation for a number of steps.

        Args:
            num_steps: Number of steps to run

        Returns:
            Final metrics
        """
        self.logger.info(f"Starting simulation for {num_steps} steps")

        for _ in range(num_steps):
            self.step()
            if not self.running:
                break

        self.logger.info("Simulation completed")
        return self.get_metrics()
