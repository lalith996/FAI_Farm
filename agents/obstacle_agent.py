"""Obstacle/Treatment agent for disease management."""

from .agent_base import AgentBase, AgentType, AgentStatus
from typing import Any
import logging


class ObstacleAgent(AgentBase):
    """Agent responsible for treating diseased crops and handling obstacles."""

    def __init__(self, agent_id: str, initial_position: tuple):
        """
        Initialize obstacle/treatment agent.

        Args:
            agent_id: Unique identifier
            initial_position: Starting position
        """
        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.OBSTACLE,
            initial_position=initial_position,
            speed=1.0
        )
        self.treatments_performed = 0
        self.logger = logging.getLogger(f"ObstacleAgent.{agent_id}")

    def perform_action(self, grid_state: Any) -> bool:
        """
        Perform disease treatment action.

        Args:
            grid_state: Farm environment

        Returns:
            True if successful
        """
        if not hasattr(grid_state, 'treat_disease_cell'):
            self.logger.error("Invalid grid_state for treatment")
            return False

        x, y = self.position

        # Perform treatment
        success = grid_state.treat_disease_cell(x, y)

        if success:
            self.treatments_performed += 1
            self.logger.info(f"Successfully treated disease at {self.position}")
            self.energy_consumed += 0.15
        else:
            self.logger.warning(f"No disease to treat at {self.position}")

        return success
