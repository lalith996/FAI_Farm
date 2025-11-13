"""Watering agent for crop irrigation."""

from .agent_base import AgentBase, AgentType, AgentStatus
from typing import Any
import logging


class WateringAgent(AgentBase):
    """Agent responsible for watering crops."""

    def __init__(self, agent_id: str, initial_position: tuple):
        """
        Initialize watering agent.

        Args:
            agent_id: Unique identifier
            initial_position: Starting position
        """
        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.WATERING,
            initial_position=initial_position,
            speed=1.2
        )
        self.water_capacity = 10.0
        self.water_remaining = 10.0
        self.logger = logging.getLogger(f"WateringAgent.{agent_id}")

    def perform_action(self, grid_state: Any) -> bool:
        """
        Perform watering action.

        Args:
            grid_state: Farm environment

        Returns:
            True if successful
        """
        if not hasattr(grid_state, 'water_cell'):
            self.logger.error("Invalid grid_state for watering")
            return False

        # Check if we have water
        if self.water_remaining < 0.3:
            self.logger.warning(f"Low water remaining: {self.water_remaining}")
            self.water_remaining = self.water_capacity  # Refill
            self.logger.info("Refilled water tank")

        x, y = self.position

        # Perform watering
        success = grid_state.water_cell(x, y, amount=0.3)

        if success:
            self.water_remaining -= 0.3
            self.logger.info(f"Successfully watered cell at {self.position}")
            self.energy_consumed += 0.1
        else:
            self.logger.warning(f"Failed to water cell at {self.position}")

        return success
