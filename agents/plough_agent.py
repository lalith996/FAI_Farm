"""Plough agent for land preparation."""

from .agent_base import AgentBase, AgentType, AgentStatus
from typing import Any
import logging


class PloughAgent(AgentBase):
    """Agent responsible for ploughing unprepared land."""

    def __init__(self, agent_id: str, initial_position: tuple):
        """
        Initialize plough agent.

        Args:
            agent_id: Unique identifier
            initial_position: Starting position
        """
        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.PLOUGH,
            initial_position=initial_position,
            speed=1.0
        )
        self.logger = logging.getLogger(f"PloughAgent.{agent_id}")

    def perform_action(self, grid_state: Any) -> bool:
        """
        Perform ploughing action.

        Args:
            grid_state: Farm environment

        Returns:
            True if successful
        """
        if not hasattr(grid_state, 'plough_cell'):
            self.logger.error("Invalid grid_state for ploughing")
            return False

        x, y = self.position

        # Perform ploughing
        success = grid_state.plough_cell(x, y)

        if success:
            self.logger.info(f"Successfully ploughed cell at {self.position}")
            self.energy_consumed += 0.2
        else:
            self.logger.warning(f"Failed to plough cell at {self.position}")

        return success
