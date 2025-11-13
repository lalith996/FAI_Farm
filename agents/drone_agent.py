"""Drone agent for scouting and surveillance."""

from .agent_base import AgentBase, AgentType, AgentStatus
from typing import Any, List, Tuple
import logging


class DroneAgent(AgentBase):
    """Agent responsible for scouting and disease detection."""

    def __init__(self, agent_id: str, initial_position: tuple):
        """
        Initialize drone agent.

        Args:
            agent_id: Unique identifier
            initial_position: Starting position
        """
        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.DRONE,
            initial_position=initial_position,
            speed=2.0  # Drones are faster
        )
        self.scouting_radius = 5
        self.detected_issues: List[Tuple[int, int, str]] = []
        self.logger = logging.getLogger(f"DroneAgent.{agent_id}")

    def perform_action(self, grid_state: Any) -> bool:
        """
        Perform scouting action.

        Args:
            grid_state: Farm environment

        Returns:
            True if successful
        """
        if not hasattr(grid_state, 'get_neighbors'):
            self.logger.error("Invalid grid_state for scouting")
            return False

        x, y = self.position

        # Scout nearby area
        neighbors = grid_state.get_neighbors(x, y, distance=self.scouting_radius)

        issues_found = 0
        diseased_cells = []
        water_needed = []

        for nx, ny in neighbors:
            cell = grid_state.get_cell(nx, ny)
            if cell:
                # Check for diseases
                if hasattr(cell, 'state'):
                    from simulation.plot_cell import CellState
                    if cell.state == CellState.DISEASED:
                        diseased_cells.append((nx, ny))
                        issues_found += 1

                    # Check for water needs
                    if cell.state == CellState.NEED_WATER:
                        water_needed.append((nx, ny))
                        issues_found += 1

        # Report findings
        if diseased_cells:
            self.logger.warning(f"Detected {len(diseased_cells)} diseased cells near {self.position}")
            # Send alert
            self.send_message(
                recipient="master",
                message_type="Alert",
                content={
                    "alert_type": "disease_detected",
                    "locations": diseased_cells,
                    "severity": "WARNING"
                }
            )

        if water_needed:
            self.logger.info(f"Detected {len(water_needed)} cells needing water near {self.position}")

        self.detected_issues.extend([(x, y, "disease") for x, y in diseased_cells])
        self.detected_issues.extend([(x, y, "water") for x, y in water_needed])

        # Keep only recent detections
        if len(self.detected_issues) > 50:
            self.detected_issues = self.detected_issues[-50:]

        self.energy_consumed += 0.05

        self.logger.info(f"Scouting completed at {self.position}: {issues_found} issues found")

        return True
