"""Farm environment for the multi-agent simulation."""

from typing import List, Tuple, Dict, Optional, Any
import numpy as np
import logging
from .plot_cell import PlotCell, CellState


class FarmEnvironment:
    """Represents the farm grid environment."""

    def __init__(
        self,
        grid_size: int,
        obstacle_positions: Optional[List[Tuple[int, int]]] = None,
        random_seed: Optional[int] = None
    ):
        """
        Initialize farm environment.

        Args:
            grid_size: Size of the square grid
            obstacle_positions: List of (x, y) positions with obstacles
            random_seed: Seed for random number generation
        """
        self.size = grid_size
        self.grid: List[List[PlotCell]] = []
        self.obstacles: List[Tuple[int, int]] = obstacle_positions or []

        if random_seed is not None:
            np.random.seed(random_seed)

        self.logger = logging.getLogger("FarmEnvironment")

        # Initialize grid
        self._initialize_grid()

        # Metrics
        self.total_water_used = 0.0
        self.total_harvested = 0.0
        self.disease_incidents = 0

    def _initialize_grid(self) -> None:
        """Initialize the grid with plot cells."""
        self.grid = []
        for x in range(self.size):
            row = []
            for y in range(self.size):
                cell = PlotCell(x=x, y=y)

                # Set obstacles
                if (x, y) in self.obstacles:
                    cell.state = CellState.OBSTACLE

                row.append(cell)
            self.grid.append(row)

        self.logger.info(f"Initialized {self.size}x{self.size} grid with {len(self.obstacles)} obstacles")

    def get_cell(self, x: int, y: int) -> Optional[PlotCell]:
        """
        Get cell at position.

        Args:
            x: X coordinate
            y: Y coordinate

        Returns:
            PlotCell or None if out of bounds
        """
        if 0 <= x < self.size and 0 <= y < self.size:
            return self.grid[x][y]
        return None

    def is_valid_position(self, x: int, y: int) -> bool:
        """
        Check if position is valid and not an obstacle.

        Args:
            x: X coordinate
            y: Y coordinate

        Returns:
            True if position is valid
        """
        if not (0 <= x < self.size and 0 <= y < self.size):
            return False

        cell = self.get_cell(x, y)
        return cell is not None and cell.state != CellState.OBSTACLE

    def get_neighbors(self, x: int, y: int, distance: int = 1) -> List[Tuple[int, int]]:
        """
        Get neighboring positions.

        Args:
            x: X coordinate
            y: Y coordinate
            distance: Distance radius

        Returns:
            List of valid neighbor positions
        """
        neighbors = []
        for dx in range(-distance, distance + 1):
            for dy in range(-distance, distance + 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if self.is_valid_position(nx, ny):
                    neighbors.append((nx, ny))
        return neighbors

    def plough_cell(self, x: int, y: int) -> bool:
        """
        Plough a cell.

        Args:
            x: X coordinate
            y: Y coordinate

        Returns:
            True if successful
        """
        cell = self.get_cell(x, y)
        if cell and cell.plough():
            self.logger.debug(f"Ploughed cell ({x}, {y})")
            return True
        return False

    def sow_cell(self, x: int, y: int, crop_type: str) -> bool:
        """
        Sow seeds in a cell.

        Args:
            x: X coordinate
            y: Y coordinate
            crop_type: Type of crop

        Returns:
            True if successful
        """
        cell = self.get_cell(x, y)
        if cell and cell.sow(crop_type):
            self.logger.debug(f"Sowed {crop_type} at ({x}, {y})")
            return True
        return False

    def water_cell(self, x: int, y: int, amount: float = 0.3) -> bool:
        """
        Water a cell.

        Args:
            x: X coordinate
            y: Y coordinate
            amount: Amount of water

        Returns:
            True if successful
        """
        cell = self.get_cell(x, y)
        if cell and cell.water(amount):
            self.total_water_used += amount
            self.logger.debug(f"Watered cell ({x}, {y})")
            return True
        return False

    def harvest_cell(self, x: int, y: int) -> Optional[float]:
        """
        Harvest a cell.

        Args:
            x: X coordinate
            y: Y coordinate

        Returns:
            Yield amount or None
        """
        cell = self.get_cell(x, y)
        if cell:
            yield_amount = cell.harvest()
            if yield_amount is not None:
                self.total_harvested += yield_amount
                self.logger.debug(f"Harvested {yield_amount:.2f} from ({x}, {y})")
                return yield_amount
        return None

    def treat_disease_cell(self, x: int, y: int) -> bool:
        """
        Treat disease in a cell.

        Args:
            x: X coordinate
            y: Y coordinate

        Returns:
            True if successful
        """
        cell = self.get_cell(x, y)
        if cell and cell.treat_disease():
            self.logger.debug(f"Treated disease at ({x}, {y})")
            return True
        return False

    def step_growth(self) -> None:
        """Advance growth for all cells."""
        for row in self.grid:
            for cell in row:
                if cell.state != CellState.OBSTACLE:
                    old_state = cell.state
                    cell.grow()

                    # Track disease incidents
                    if old_state != CellState.DISEASED and cell.state == CellState.DISEASED:
                        self.disease_incidents += 1

    def get_cells_by_state(self, state: CellState) -> List[Tuple[int, int]]:
        """
        Get all cells with a specific state.

        Args:
            state: The cell state to search for

        Returns:
            List of (x, y) positions
        """
        positions = []
        for row in self.grid:
            for cell in row:
                if cell.state == state:
                    positions.append((cell.x, cell.y))
        return positions

    def get_cells_needing_action(self) -> Dict[str, List[Tuple[int, int]]]:
        """
        Get cells needing specific actions.

        Returns:
            Dictionary mapping action types to positions
        """
        return {
            "plough": self.get_cells_by_state(CellState.UNPREPARED)[:10],  # Limit for efficiency
            "sow": self.get_cells_by_state(CellState.PLOUGHED)[:10],
            "water": (self.get_cells_by_state(CellState.NEED_WATER) +
                     [pos for pos in self.get_cells_by_state(CellState.GROWING)
                      if self.get_cell(*pos).water_level < 0.5])[:10],
            "harvest": self.get_cells_by_state(CellState.READY_TO_HARVEST)[:10],
            "treat": self.get_cells_by_state(CellState.DISEASED)[:5]
        }

    def get_grid_state(self) -> np.ndarray:
        """
        Get numerical representation of grid state.

        Returns:
            Numpy array with state codes
        """
        state_map = {
            CellState.OBSTACLE: -1,
            CellState.UNPREPARED: 0,
            CellState.PLOUGHED: 1,
            CellState.SOWN: 2,
            CellState.GROWING: 3,
            CellState.NEED_WATER: 4,
            CellState.DISEASED: 5,
            CellState.READY_TO_HARVEST: 6,
            CellState.HARVESTED: 7
        }

        grid_array = np.zeros((self.size, self.size), dtype=int)
        for x in range(self.size):
            for y in range(self.size):
                cell = self.grid[x][y]
                grid_array[x, y] = state_map.get(cell.state, 0)

        return grid_array

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get environment statistics.

        Returns:
            Dictionary with statistics
        """
        state_counts = {}
        total_water_level = 0.0
        total_growth = 0
        growing_cells = 0

        for row in self.grid:
            for cell in row:
                # Count states
                state_name = cell.state.value
                state_counts[state_name] = state_counts.get(state_name, 0) + 1

                # Aggregate metrics
                if cell.state in [CellState.GROWING, CellState.SOWN, CellState.NEED_WATER]:
                    total_water_level += cell.water_level
                    total_growth += cell.growth_stage
                    growing_cells += 1

        avg_water = total_water_level / growing_cells if growing_cells > 0 else 0
        avg_growth = total_growth / growing_cells if growing_cells > 0 else 0

        return {
            "state_counts": state_counts,
            "total_water_used": round(self.total_water_used, 2),
            "total_harvested": round(self.total_harvested, 2),
            "disease_incidents": self.disease_incidents,
            "avg_water_level": round(avg_water, 2),
            "avg_growth_stage": round(avg_growth, 2),
            "growing_cells": growing_cells
        }

    def reset(self) -> None:
        """Reset the environment."""
        self._initialize_grid()
        self.total_water_used = 0.0
        self.total_harvested = 0.0
        self.disease_incidents = 0
        self.logger.info("Environment reset")
