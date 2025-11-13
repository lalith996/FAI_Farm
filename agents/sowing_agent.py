"""Sowing agent for planting seeds."""

from .agent_base import AgentBase, AgentType, AgentStatus
from typing import Any
import logging


class SowingAgent(AgentBase):
    """Agent responsible for sowing seeds."""

    def __init__(self, agent_id: str, initial_position: tuple, default_crop: str = "wheat"):
        """
        Initialize sowing agent.

        Args:
            agent_id: Unique identifier
            initial_position: Starting position
            default_crop: Default crop type to plant
        """
        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.SOWING,
            initial_position=initial_position,
            speed=0.8
        )
        self.default_crop = default_crop
        self.logger = logging.getLogger(f"SowingAgent.{agent_id}")

    def perform_action(self, grid_state: Any) -> bool:
        """
        Perform sowing action.

        Args:
            grid_state: Farm environment

        Returns:
            True if successful
        """
        if not hasattr(grid_state, 'sow_cell'):
            self.logger.error("Invalid grid_state for sowing")
            return False

        x, y = self.position

        # Get crop type from current task parameters or use default
        crop_type = self.default_crop
        if self.current_task and "parameters" in self.current_task.__dict__:
            crop_type = self.current_task.parameters.get("crop_type", self.default_crop)

        # Perform sowing
        success = grid_state.sow_cell(x, y, crop_type)

        if success:
            self.logger.info(f"Successfully sowed {crop_type} at {self.position}")
            self.energy_consumed += 0.15
        else:
            self.logger.warning(f"Failed to sow at {self.position}")

        return success
