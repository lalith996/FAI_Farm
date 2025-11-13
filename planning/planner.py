"""PDDL planner for farm task planning."""

from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from pathlib import Path
import logging

try:
    from unified_planning.shortcuts import *
    from unified_planning.io import PDDLReader
    UNIFIED_PLANNING_AVAILABLE = True
except ImportError:
    UNIFIED_PLANNING_AVAILABLE = False
    logging.warning("unified-planning not available, using fallback planner")


@dataclass
class ActionPlan:
    """Represents a planned action."""
    action_name: str
    agent: str
    target: Optional[Tuple[int, int]] = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    estimated_duration: int = 1


class FarmPlanner:
    """PDDL-based planner for farm operations."""

    def __init__(
        self,
        domain_file: str = "planning/domain.pddl",
        problem_file: Optional[str] = None
    ):
        """
        Initialize the planner.

        Args:
            domain_file: Path to PDDL domain file
            problem_file: Path to PDDL problem file (optional)
        """
        self.domain_file = Path(domain_file)
        self.problem_file = Path(problem_file) if problem_file else None
        self.logger = logging.getLogger("FarmPlanner")

        self.use_unified_planning = UNIFIED_PLANNING_AVAILABLE

        if not self.use_unified_planning:
            self.logger.warning("Using fallback heuristic planner")

    def create_problem_from_state(
        self,
        grid_size: int,
        cell_states: Dict[Tuple[int, int], str],
        agent_positions: Dict[str, Tuple[int, int]],
        goal_states: Dict[Tuple[int, int], str]
    ) -> Any:
        """
        Create a PDDL problem from current state.

        Args:
            grid_size: Size of the grid
            cell_states: Current cell states
            agent_positions: Current agent positions
            goal_states: Desired goal states

        Returns:
            Problem object
        """
        if self.use_unified_planning:
            return self._create_up_problem(
                grid_size, cell_states, agent_positions, goal_states
            )
        else:
            return {
                "grid_size": grid_size,
                "cell_states": cell_states,
                "agent_positions": agent_positions,
                "goal_states": goal_states
            }

    def _create_up_problem(
        self,
        grid_size: int,
        cell_states: Dict[Tuple[int, int], str],
        agent_positions: Dict[str, Tuple[int, int]],
        goal_states: Dict[Tuple[int, int], str]
    ) -> Any:
        """Create problem using unified-planning."""
        # This would use unified-planning API
        # For now, return a simplified representation
        return {
            "grid_size": grid_size,
            "cell_states": cell_states,
            "agent_positions": agent_positions,
            "goal_states": goal_states
        }

    def plan(
        self,
        problem: Optional[Any] = None,
        timeout: float = 10.0
    ) -> List[ActionPlan]:
        """
        Generate a plan to achieve goals.

        Args:
            problem: Problem specification (or use loaded problem file)
            timeout: Planning timeout in seconds

        Returns:
            List of action plans
        """
        if self.use_unified_planning and self.domain_file.exists():
            try:
                return self._plan_with_unified_planning(problem, timeout)
            except Exception as e:
                self.logger.error(f"Unified planning failed: {e}, using fallback")
                return self._fallback_plan(problem)
        else:
            return self._fallback_plan(problem)

    def _plan_with_unified_planning(
        self,
        problem: Any,
        timeout: float
    ) -> List[ActionPlan]:
        """
        Plan using unified-planning library.

        Args:
            problem: Problem specification
            timeout: Planning timeout

        Returns:
            List of action plans
        """
        # Simplified implementation - in practice would use full UP API
        self.logger.info("Planning with unified-planning...")

        # For now, return a simple fallback plan
        return self._fallback_plan(problem)

    def _fallback_plan(self, problem: Any) -> List[ActionPlan]:
        """
        Fallback heuristic planner.

        Args:
            problem: Problem specification

        Returns:
            List of action plans
        """
        self.logger.info("Using fallback heuristic planner")

        if not problem or not isinstance(problem, dict):
            return []

        plans = []
        cell_states = problem.get("cell_states", {})
        agent_positions = problem.get("agent_positions", {})
        goal_states = problem.get("goal_states", {})

        # Simple heuristic: sequence actions based on cell states
        action_sequence = {
            "unprepared": ("plough", "plough"),
            "ploughed": ("sow", "sowing"),
            "sown": ("water", "watering"),
            "growing": ("water", "watering"),
            "need_water": ("water", "watering"),
            "diseased": ("treat_disease", "obstacle"),
            "ready_to_harvest": ("harvest", "harvesting")
        }

        # Generate plans for each goal cell
        for position, desired_state in goal_states.items():
            current_state = cell_states.get(position, "unprepared")

            # Determine sequence of actions needed
            action_chain = self._get_action_chain(current_state, desired_state)

            for action_type, agent_type in action_chain:
                # Find available agent of this type
                agent_id = self._find_agent_by_type(agent_positions, agent_type)

                if agent_id:
                    plan = ActionPlan(
                        action_name=action_type,
                        agent=agent_id,
                        target=position,
                        parameters={"crop_type": "wheat"} if action_type == "sow" else {}
                    )
                    plans.append(plan)

        self.logger.info(f"Generated {len(plans)} action plans")
        return plans

    def _get_action_chain(
        self,
        current_state: str,
        desired_state: str
    ) -> List[Tuple[str, str]]:
        """
        Get chain of actions needed to reach desired state.

        Args:
            current_state: Current cell state
            desired_state: Desired cell state

        Returns:
            List of (action, agent_type) tuples
        """
        # Define state progression
        state_chain = [
            "unprepared", "ploughed", "sown", "growing",
            "ready_to_harvest", "harvested"
        ]

        action_map = {
            ("unprepared", "ploughed"): ("plough", "plough"),
            ("ploughed", "sown"): ("sow", "sowing"),
            ("sown", "growing"): ("water", "watering"),
            ("growing", "ready_to_harvest"): ("wait", "none"),  # Natural growth
            ("ready_to_harvest", "harvested"): ("harvest", "harvesting")
        }

        try:
            current_idx = state_chain.index(current_state)
            desired_idx = state_chain.index(desired_state)

            actions = []
            for i in range(current_idx, desired_idx):
                transition = (state_chain[i], state_chain[i + 1])
                if transition in action_map:
                    action = action_map[transition]
                    if action[1] != "none":  # Skip wait actions
                        actions.append(action)

            return actions

        except (ValueError, IndexError):
            return []

    def _find_agent_by_type(
        self,
        agent_positions: Dict[str, Tuple[int, int]],
        agent_type: str
    ) -> Optional[str]:
        """
        Find an agent of the specified type.

        Args:
            agent_positions: Dict of agent_id -> position
            agent_type: Type of agent needed

        Returns:
            Agent ID or None
        """
        for agent_id in agent_positions.keys():
            if agent_type in agent_id.lower():
                return agent_id
        return None

    def generate_action_sequence(
        self,
        cell_states: Dict[Tuple[int, int], str],
        agent_states: List[Dict[str, Any]],
        priorities: List[Tuple[int, int]]
    ) -> List[ActionPlan]:
        """
        Generate action sequence based on current state and priorities.

        Args:
            cell_states: Current cell states
            agent_states: Agent status information
            priorities: List of priority cell positions

        Returns:
            List of action plans
        """
        # Build problem
        agent_positions = {
            agent["agent_id"]: agent["position"]
            for agent in agent_states
        }

        # Define goals based on priorities
        goal_states = {}
        for pos in priorities[:10]:  # Top 10 priorities
            current_state = cell_states.get(pos, "unprepared")
            # Determine next desired state
            if current_state == "unprepared":
                goal_states[pos] = "ploughed"
            elif current_state == "ploughed":
                goal_states[pos] = "sown"
            elif current_state in ["sown", "growing", "need_water"]:
                goal_states[pos] = "growing"
            elif current_state == "ready_to_harvest":
                goal_states[pos] = "harvested"

        problem = {
            "grid_size": 25,  # Default
            "cell_states": cell_states,
            "agent_positions": agent_positions,
            "goal_states": goal_states
        }

        return self.plan(problem)

    def validate_plan(
        self,
        plan: List[ActionPlan],
        initial_state: Dict[str, Any]
    ) -> bool:
        """
        Validate that a plan is feasible.

        Args:
            plan: Action plan to validate
            initial_state: Initial state

        Returns:
            True if valid
        """
        # Simple validation: check that action sequence makes sense
        for i, action in enumerate(plan):
            # Check that agent exists
            if not action.agent:
                self.logger.warning(f"Action {i} has no agent assigned")
                return False

            # Check that action name is valid
            valid_actions = ["plough", "sow", "water", "harvest", "treat_disease", "scout"]
            if action.action_name not in valid_actions:
                self.logger.warning(f"Invalid action: {action.action_name}")
                return False

        return True

    def estimate_makespan(self, plan: List[ActionPlan]) -> int:
        """
        Estimate total time to execute plan.

        Args:
            plan: Action plan

        Returns:
            Estimated makespan in time steps
        """
        # Simple estimation: sum of durations plus travel time
        total_duration = sum(action.estimated_duration for action in plan)

        # Add travel time estimate (simplified)
        travel_time = len(plan) * 2  # Assume 2 steps travel per action

        return total_duration + travel_time

    def get_plan_summary(self, plan: List[ActionPlan]) -> str:
        """
        Get human-readable plan summary.

        Args:
            plan: Action plan

        Returns:
            Formatted summary string
        """
        lines = ["=== ACTION PLAN ==="]
        lines.append(f"Total actions: {len(plan)}")
        lines.append(f"Estimated makespan: {self.estimate_makespan(plan)} steps")
        lines.append("")

        for i, action in enumerate(plan, 1):
            lines.append(
                f"{i}. {action.action_name} at {action.target} by {action.agent}"
            )

        return "\n".join(lines)
