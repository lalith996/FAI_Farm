"""Experta rules for farm reasoning engine."""

from experta import *
from typing import Dict, Any, List
import logging


class CellNeedsWater(Fact):
    """Fact: A cell needs water."""
    pass


class CellDiseased(Fact):
    """Fact: A cell is diseased."""
    pass


class CellReadyHarvest(Fact):
    """Fact: A cell is ready for harvest."""
    pass


class CellUnprepared(Fact):
    """Fact: A cell is unprepared."""
    pass


class CellPloughed(Fact):
    """Fact: A cell is ploughed."""
    pass


class AgentAvailable(Fact):
    """Fact: An agent is available."""
    pass


class ResourceAvailable(Fact):
    """Fact: A resource is available."""
    pass


class TaskPriority(Fact):
    """Fact: Task priority level."""
    pass


class WeatherCondition(Fact):
    """Fact: Current weather condition."""
    pass


class Action(Fact):
    """Fact: An action to be performed."""
    pass


class FarmRules(KnowledgeEngine):
    """Rule-based reasoning engine for farm management."""

    def __init__(self):
        """Initialize the farm rules engine."""
        super().__init__()
        self.recommended_actions = []
        self.reasoning_trace = []
        self.logger = logging.getLogger("FarmRules")

    def _log_reasoning(self, rule_name: str, message: str, facts: Dict[str, Any]):
        """
        Log reasoning step.

        Args:
            rule_name: Name of the fired rule
            message: Reasoning message
            facts: Facts involved in the decision
        """
        entry = {
            "rule": rule_name,
            "message": message,
            "facts": facts
        }
        self.reasoning_trace.append(entry)
        self.logger.info(f"[{rule_name}] {message}")

    @Rule(
        CellDiseased(position=MATCH.pos),
        AgentAvailable(agent_type="obstacle", agent_id=MATCH.agent_id)
    )
    def handle_disease_urgent(self, pos, agent_id):
        """RULE: Diseased cells require urgent treatment."""
        self._log_reasoning(
            "handle_disease_urgent",
            f"Disease detected at {pos}, assigning treatment to {agent_id}",
            {"position": pos, "agent": agent_id, "priority": "URGENT"}
        )
        self.declare(Action(
            action_type="treat_disease",
            target=pos,
            agent=agent_id,
            priority=10
        ))
        self.recommended_actions.append({
            "action": "treat_disease",
            "target": pos,
            "agent": agent_id,
            "priority": 10
        })

    @Rule(
        CellNeedsWater(position=MATCH.pos, water_level=MATCH.water),
        TEST(lambda water: water < 0.2),
        AgentAvailable(agent_type="watering", agent_id=MATCH.agent_id)
    )
    def handle_critical_water(self, pos, water, agent_id):
        """RULE: Critically low water requires immediate attention."""
        self._log_reasoning(
            "handle_critical_water",
            f"Critical water level ({water}) at {pos}, assigning watering to {agent_id}",
            {"position": pos, "water_level": water, "agent": agent_id, "priority": "HIGH"}
        )
        self.declare(Action(
            action_type="water",
            target=pos,
            agent=agent_id,
            priority=8
        ))
        self.recommended_actions.append({
            "action": "water",
            "target": pos,
            "agent": agent_id,
            "priority": 8
        })

    @Rule(
        CellReadyHarvest(position=MATCH.pos),
        AgentAvailable(agent_type="harvesting", agent_id=MATCH.agent_id),
        ResourceAvailable(resource_type="tractor")
    )
    def handle_ready_harvest(self, pos, agent_id):
        """RULE: Ready crops should be harvested to avoid spoilage."""
        self._log_reasoning(
            "handle_ready_harvest",
            f"Crop ready at {pos}, assigning harvest to {agent_id}",
            {"position": pos, "agent": agent_id, "priority": "MEDIUM"}
        )
        self.declare(Action(
            action_type="harvest",
            target=pos,
            agent=agent_id,
            priority=7
        ))
        self.recommended_actions.append({
            "action": "harvest",
            "target": pos,
            "agent": agent_id,
            "priority": 7
        })

    @Rule(
        CellPloughed(position=MATCH.pos),
        AgentAvailable(agent_type="sowing", agent_id=MATCH.agent_id),
        NOT(WeatherCondition(condition="rain"))
    )
    def handle_sowing_opportunity(self, pos, agent_id):
        """RULE: Ploughed cells should be sown when weather permits."""
        self._log_reasoning(
            "handle_sowing_opportunity",
            f"Ploughed cell at {pos} ready for sowing, assigning to {agent_id}",
            {"position": pos, "agent": agent_id, "priority": "MEDIUM"}
        )
        self.declare(Action(
            action_type="sow",
            target=pos,
            agent=agent_id,
            priority=5
        ))
        self.recommended_actions.append({
            "action": "sow",
            "target": pos,
            "agent": agent_id,
            "priority": 5,
            "parameters": {"crop_type": "wheat"}
        })

    @Rule(
        CellUnprepared(position=MATCH.pos),
        AgentAvailable(agent_type="plough", agent_id=MATCH.agent_id),
        ResourceAvailable(resource_type="tractor")
    )
    def handle_ploughing_needed(self, pos, agent_id):
        """RULE: Unprepared cells should be ploughed when resources available."""
        self._log_reasoning(
            "handle_ploughing_needed",
            f"Unprepared cell at {pos}, assigning ploughing to {agent_id}",
            {"position": pos, "agent": agent_id, "priority": "NORMAL"}
        )
        self.declare(Action(
            action_type="plough",
            target=pos,
            agent=agent_id,
            priority=3
        ))
        self.recommended_actions.append({
            "action": "plough",
            "target": pos,
            "agent": agent_id,
            "priority": 3
        })

    @Rule(
        CellNeedsWater(position=MATCH.pos, water_level=MATCH.water),
        TEST(lambda water: 0.2 <= water < 0.5),
        AgentAvailable(agent_type="watering", agent_id=MATCH.agent_id)
    )
    def handle_moderate_water(self, pos, water, agent_id):
        """RULE: Moderate water needs should be addressed proactively."""
        self._log_reasoning(
            "handle_moderate_water",
            f"Moderate water level ({water}) at {pos}, scheduling watering",
            {"position": pos, "water_level": water, "agent": agent_id, "priority": "NORMAL"}
        )
        self.declare(Action(
            action_type="water",
            target=pos,
            agent=agent_id,
            priority=5
        ))
        self.recommended_actions.append({
            "action": "water",
            "target": pos,
            "agent": agent_id,
            "priority": 5
        })

    @Rule(
        AgentAvailable(agent_type="drone", agent_id=MATCH.agent_id),
        TaskPriority(task="scout", frequency=MATCH.freq),
        TEST(lambda freq: freq >= 10)
    )
    def handle_scouting_schedule(self, agent_id, freq):
        """RULE: Drone should scout regularly for disease detection."""
        self._log_reasoning(
            "handle_scouting_schedule",
            f"Scheduling drone {agent_id} for regular scouting (every {freq} steps)",
            {"agent": agent_id, "frequency": freq, "priority": "LOW"}
        )
        self.declare(Action(
            action_type="scout",
            target=None,  # Will scout multiple areas
            agent=agent_id,
            priority=2
        ))
        self.recommended_actions.append({
            "action": "scout",
            "agent": agent_id,
            "priority": 2
        })

    @Rule(
        WeatherCondition(condition="rain"),
        AS.action << Action(action_type="water")
    )
    def cancel_watering_in_rain(self, action):
        """RULE: Cancel watering tasks during rain."""
        self._log_reasoning(
            "cancel_watering_in_rain",
            "Rain detected, canceling watering tasks to save resources",
            {"weather": "rain", "action": "water", "decision": "CANCEL"}
        )
        self.retract(action)
        # Remove from recommended actions
        self.recommended_actions = [
            a for a in self.recommended_actions if a.get("action") != "water"
        ]

    @Rule(
        AS.act1 << Action(action_type=MATCH.type1, target=MATCH.pos, priority=MATCH.p1),
        AS.act2 << Action(action_type=MATCH.type2, target=MATCH.pos, priority=MATCH.p2),
        TEST(lambda type1, type2: type1 != type2),
        TEST(lambda p1, p2: p1 < p2)
    )
    def resolve_conflict_by_priority(self, act1, act2, type1, type2, p1, p2, pos):
        """RULE: Resolve conflicts by priority when multiple actions target same cell."""
        self._log_reasoning(
            "resolve_conflict_by_priority",
            f"Conflict at {pos}: {type1}(priority={p1}) vs {type2}(priority={p2}), choosing {type2}",
            {"position": pos, "actions": [type1, type2], "decision": type2}
        )
        self.retract(act1)

    def get_recommended_actions(self) -> List[Dict[str, Any]]:
        """
        Get list of recommended actions sorted by priority.

        Returns:
            List of action dictionaries
        """
        # Sort by priority (higher first)
        sorted_actions = sorted(
            self.recommended_actions,
            key=lambda x: x.get("priority", 0),
            reverse=True
        )
        return sorted_actions

    def get_reasoning_trace(self) -> List[Dict[str, Any]]:
        """
        Get the reasoning trace.

        Returns:
            List of reasoning steps
        """
        return self.reasoning_trace

    def clear_actions(self) -> None:
        """Clear recommended actions and reasoning trace."""
        self.recommended_actions = []
        self.reasoning_trace = []
