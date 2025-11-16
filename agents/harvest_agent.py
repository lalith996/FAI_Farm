"""Harvesting agent for crop collection."""

from .agent_base import AgentBase, AgentType, AgentStatus
from typing import Any
import logging


class HarvestingAgent(AgentBase):
    """Agent responsible for harvesting ready crops."""

    def __init__(self, agent_id: str, initial_position: tuple):
        """
        Initialize harvesting agent.

        Args:
            agent_id: Unique identifier
            initial_position: Starting position
        """
        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.HARVESTING,
            initial_position=initial_position,
            speed=0.9
        )
        self.total_harvested = 0.0
        self.logger = logging.getLogger(f"HarvestingAgent.{agent_id}")

    def perform_action(self, grid_state: Any) -> bool:
        """
        Perform harvesting action.

        Args:
            grid_state: Farm environment

        Returns:
            True if successful
        """
        if not hasattr(grid_state, 'harvest_cell'):
            self.logger.error("Invalid grid_state for harvesting")
            return False

        x, y = self.position

        # Perform harvesting
        yield_amount = grid_state.harvest_cell(x, y)

        if yield_amount is not None and yield_amount > 0:
            self.total_harvested += yield_amount
            self.logger.info(f"Successfully harvested {yield_amount:.2f} units at {self.position}")
            self.energy_consumed += 0.25
            return True
        else:
            self.logger.warning(f"Failed to harvest at {self.position}")
            return False
