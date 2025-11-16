"""Plot cell representation for the farming simulation grid."""

from enum import Enum
from dataclasses import dataclass
from typing import Optional
from datetime import datetime


class CellState(Enum):
    """Possible states for a farm plot cell."""
    UNPREPARED = "unprepared"
    PLOUGHED = "ploughed"
    SOWN = "sown"
    GROWING = "growing"
    NEED_WATER = "need_water"
    DISEASED = "diseased"
    READY_TO_HARVEST = "ready_to_harvest"
    HARVESTED = "harvested"
    OBSTACLE = "obstacle"


@dataclass
class PlotCell:
    """Represents a single cell in the farm grid."""

    x: int
    y: int
    state: CellState = CellState.UNPREPARED
    crop_type: Optional[str] = None
    water_level: float = 0.0  # 0.0 to 1.0
    growth_stage: int = 0  # 0 to 100
    disease_probability: float = 0.0  # 0.0 to 1.0
    last_watered: Optional[datetime] = None
    last_modified: Optional[datetime] = None
    yield_potential: float = 1.0  # Multiplier for harvest yield

    def __post_init__(self):
        """Initialize timestamps."""
        if self.last_modified is None:
            self.last_modified = datetime.now()

    def can_plough(self) -> bool:
        """Check if cell can be ploughed."""
        return self.state in [CellState.UNPREPARED, CellState.HARVESTED]

    def can_sow(self) -> bool:
        """Check if cell can be sown."""
        return self.state == CellState.PLOUGHED

    def can_water(self) -> bool:
        """Check if cell needs watering."""
        return self.state in [CellState.SOWN, CellState.GROWING, CellState.NEED_WATER]

    def can_harvest(self) -> bool:
        """Check if cell is ready for harvest."""
        return self.state == CellState.READY_TO_HARVEST

    def plough(self) -> bool:
        """
        Plough the cell.

        Returns:
            True if successful
        """
        if not self.can_plough():
            return False

        self.state = CellState.PLOUGHED
        self.growth_stage = 0
        self.crop_type = None
        self.water_level = 0.0
        self.last_modified = datetime.now()
        return True

    def sow(self, crop_type: str) -> bool:
        """
        Sow seeds in the cell.

        Args:
            crop_type: Type of crop to plant

        Returns:
            True if successful
        """
        if not self.can_sow():
            return False

        self.state = CellState.SOWN
        self.crop_type = crop_type
        self.growth_stage = 0
        self.last_modified = datetime.now()
        return True

    def water(self, amount: float = 0.3) -> bool:
        """
        Water the cell.

        Args:
            amount: Amount of water to add (0.0 to 1.0)

        Returns:
            True if successful
        """
        if not self.can_water():
            return False

        self.water_level = min(1.0, self.water_level + amount)
        self.last_watered = datetime.now()
        self.last_modified = datetime.now()

        # Update state based on water level
        if self.state == CellState.NEED_WATER and self.water_level > 0.5:
            self.state = CellState.GROWING

        return True

    def harvest(self) -> Optional[float]:
        """
        Harvest the cell.

        Returns:
            Yield amount if successful, None otherwise
        """
        if not self.can_harvest():
            return None

        # Calculate yield based on various factors
        base_yield = 1.0
        water_factor = min(1.0, self.water_level + 0.5)
        disease_factor = max(0.3, 1.0 - self.disease_probability)

        final_yield = base_yield * water_factor * disease_factor * self.yield_potential

        self.state = CellState.HARVESTED
        self.growth_stage = 0
        self.water_level = 0.0
        self.crop_type = None
        self.last_modified = datetime.now()

        return final_yield

    def grow(self, growth_rate: float = 1.0) -> None:
        """
        Advance growth stage.

        Args:
            growth_rate: Rate of growth per step
        """
        if self.state not in [CellState.SOWN, CellState.GROWING]:
            return

        # Water evaporation
        self.water_level = max(0.0, self.water_level - 0.02)

        # Check if needs water
        if self.water_level < 0.3:
            self.state = CellState.NEED_WATER
            growth_rate *= 0.5  # Slower growth when water is low

        # Advance growth
        if self.state != CellState.NEED_WATER:
            self.state = CellState.GROWING

        self.growth_stage = min(100, self.growth_stage + growth_rate)

        # Check for disease (probability increases with poor conditions)
        if self.water_level < 0.2:
            self.disease_probability += 0.01
        if self.disease_probability > 0.3:
            self.state = CellState.DISEASED

        # Ready for harvest
        if self.growth_stage >= 100 and self.state == CellState.GROWING:
            self.state = CellState.READY_TO_HARVEST

    def treat_disease(self) -> bool:
        """
        Treat disease in the cell.

        Returns:
            True if successful
        """
        if self.state != CellState.DISEASED:
            return False

        self.disease_probability = max(0.0, self.disease_probability - 0.5)

        if self.disease_probability < 0.3:
            # Recover to growing state
            if self.growth_stage > 0:
                self.state = CellState.GROWING if self.water_level > 0.3 else CellState.NEED_WATER
            else:
                self.state = CellState.SOWN

        self.last_modified = datetime.now()
        return True

    def get_color(self) -> str:
        """
        Get color representation for visualization.

        Returns:
            Color code for the cell state
        """
        color_map = {
            CellState.UNPREPARED: "#8B4513",  # Brown
            CellState.PLOUGHED: "#A0522D",    # Sienna
            CellState.SOWN: "#D2B48C",        # Tan
            CellState.GROWING: "#90EE90",     # Light green
            CellState.NEED_WATER: "#FFD700",  # Gold
            CellState.DISEASED: "#DC143C",    # Crimson
            CellState.READY_TO_HARVEST: "#228B22",  # Forest green
            CellState.HARVESTED: "#F5F5DC",   # Beige
            CellState.OBSTACLE: "#696969"     # Dim gray
        }
        return color_map.get(self.state, "#FFFFFF")

    def get_info(self) -> dict:
        """
        Get cell information for display.

        Returns:
            Dictionary with cell information
        """
        return {
            "position": (self.x, self.y),
            "state": self.state.value,
            "crop_type": self.crop_type,
            "water_level": round(self.water_level, 2),
            "growth_stage": self.growth_stage,
            "disease_probability": round(self.disease_probability, 2),
            "yield_potential": round(self.yield_potential, 2)
        }
