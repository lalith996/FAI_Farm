"""Constraint definitions for farm scheduling."""

from typing import List, Dict, Any, Tuple
from ortools.sat.python import cp_model
import logging


class ConstraintBuilder:
    """Helper class to build CSP constraints."""

    def __init__(self, model: cp_model.CpModel):
        """
        Initialize constraint builder.

        Args:
            model: CP-SAT model
        """
        self.model = model
        self.logger = logging.getLogger("ConstraintBuilder")

    def add_agent_availability_constraints(
        self,
        task_vars: Dict[str, Any],
        agent_schedules: Dict[str, List[Tuple[int, int]]],
        time_horizon: int
    ) -> None:
        """
        Add constraints for agent availability.

        Args:
            task_vars: Dictionary of task variables
            agent_schedules: Dict of agent_id -> [(start, end), ...]
            time_horizon: Total time horizon
        """
        # Ensure each agent only works on one task at a time
        for agent_id, busy_periods in agent_schedules.items():
            agent_tasks = [
                (task_id, var)
                for task_id, var in task_vars.items()
                if var.get("agent") == agent_id
            ]

            # For each time slot, at most one task per agent
            for t in range(time_horizon):
                active_tasks = []
                for task_id, var in agent_tasks:
                    # Check if task is active at time t
                    if "start" in var and "end" in var:
                        is_active = self.model.NewBoolVar(
                            f"{task_id}_active_at_{t}"
                        )
                        self.model.Add(var["start"] <= t).OnlyEnforceIf(is_active)
                        self.model.Add(var["end"] > t).OnlyEnforceIf(is_active)
                        active_tasks.append(is_active)

                if active_tasks:
                    # At most one task active at time t
                    self.model.Add(sum(active_tasks) <= 1)

        self.logger.debug("Added agent availability constraints")

    def add_resource_constraints(
        self,
        task_vars: Dict[str, Any],
        resource_limits: Dict[str, int],
        time_horizon: int
    ) -> None:
        """
        Add resource limit constraints.

        Args:
            task_vars: Dictionary of task variables
            resource_limits: Dict of resource_type -> max_count
            time_horizon: Total time horizon
        """
        # Track resource usage per time slot
        for resource_type, max_count in resource_limits.items():
            for t in range(time_horizon):
                using_resource = []

                for task_id, var in task_vars.items():
                    if var.get("resource") == resource_type:
                        if "start" in var and "end" in var:
                            is_using = self.model.NewBoolVar(
                                f"{task_id}_using_{resource_type}_at_{t}"
                            )
                            self.model.Add(var["start"] <= t).OnlyEnforceIf(is_using)
                            self.model.Add(var["end"] > t).OnlyEnforceIf(is_using)
                            using_resource.append(is_using)

                if using_resource:
                    # Total usage <= limit
                    self.model.Add(sum(using_resource) <= max_count)

        self.logger.debug("Added resource constraints")

    def add_sequence_constraints(
        self,
        task_vars: Dict[str, Any],
        dependencies: List[Tuple[str, str]]
    ) -> None:
        """
        Add task sequence/precedence constraints.

        Args:
            task_vars: Dictionary of task variables
            dependencies: List of (predecessor, successor) task pairs
        """
        for pred_id, succ_id in dependencies:
            if pred_id in task_vars and succ_id in task_vars:
                pred_var = task_vars[pred_id]
                succ_var = task_vars[succ_id]

                if "end" in pred_var and "start" in succ_var:
                    # Successor must start after predecessor ends
                    self.model.Add(succ_var["start"] >= pred_var["end"])

        self.logger.debug(f"Added {len(dependencies)} sequence constraints")

    def add_travel_time_constraints(
        self,
        task_vars: Dict[str, Any],
        task_locations: Dict[str, Tuple[int, int]],
        agent_speeds: Dict[str, float]
    ) -> None:
        """
        Add travel time constraints between tasks.

        Args:
            task_vars: Dictionary of task variables
            task_locations: Dict of task_id -> (x, y)
            agent_speeds: Dict of agent_id -> speed
        """
        # Group tasks by agent
        agent_tasks: Dict[str, List[str]] = {}
        for task_id, var in task_vars.items():
            agent = var.get("agent")
            if agent:
                if agent not in agent_tasks:
                    agent_tasks[agent] = []
                agent_tasks[agent].append(task_id)

        # Add travel time between consecutive tasks
        for agent, tasks in agent_tasks.items():
            speed = agent_speeds.get(agent, 1.0)

            for i in range(len(tasks) - 1):
                task1 = tasks[i]
                task2 = tasks[i + 1]

                if task1 in task_locations and task2 in task_locations:
                    loc1 = task_locations[task1]
                    loc2 = task_locations[task2]

                    # Manhattan distance
                    distance = abs(loc1[0] - loc2[0]) + abs(loc1[1] - loc2[1])
                    travel_time = int(distance / speed) + 1

                    # Task2 must start at least travel_time after task1 ends
                    if task1 in task_vars and task2 in task_vars:
                        var1 = task_vars[task1]
                        var2 = task_vars[task2]

                        if "end" in var1 and "start" in var2:
                            self.model.Add(
                                var2["start"] >= var1["end"] + travel_time
                            )

        self.logger.debug("Added travel time constraints")

    def add_time_window_constraints(
        self,
        task_vars: Dict[str, Any],
        time_windows: Dict[str, Tuple[int, int]]
    ) -> None:
        """
        Add time window constraints for tasks.

        Args:
            task_vars: Dictionary of task variables
            time_windows: Dict of task_id -> (earliest_start, latest_end)
        """
        for task_id, (earliest, latest) in time_windows.items():
            if task_id in task_vars:
                var = task_vars[task_id]

                if "start" in var:
                    self.model.Add(var["start"] >= earliest)

                if "end" in var:
                    self.model.Add(var["end"] <= latest)

        self.logger.debug(f"Added time window constraints for {len(time_windows)} tasks")

    def add_priority_constraints(
        self,
        task_vars: Dict[str, Any],
        priorities: Dict[str, int]
    ) -> None:
        """
        Add soft constraints for task priorities (via objective function).

        Args:
            task_vars: Dictionary of task variables
            priorities: Dict of task_id -> priority (higher is more urgent)
        """
        # This is typically handled in the objective function
        # Store priorities for later use
        for task_id, var in task_vars.items():
            if task_id in priorities:
                var["priority"] = priorities[task_id]

        self.logger.debug("Added priority information")

    def add_makespan_constraint(
        self,
        task_vars: Dict[str, Any],
        makespan_var: Any
    ) -> None:
        """
        Add constraint that makespan covers all task end times.

        Args:
            task_vars: Dictionary of task variables
            makespan_var: Variable representing makespan
        """
        for task_id, var in task_vars.items():
            if "end" in var:
                # Makespan must be >= all task end times
                self.model.Add(makespan_var >= var["end"])

        self.logger.debug("Added makespan constraint")

    def add_no_overlap_constraint(
        self,
        intervals: List[Any],
        agent_id: str
    ) -> None:
        """
        Add no-overlap constraint for intervals of same agent.

        Args:
            intervals: List of interval variables
            agent_id: Agent identifier
        """
        if len(intervals) > 1:
            self.model.AddNoOverlap(intervals)
            self.logger.debug(f"Added no-overlap constraint for {agent_id}")

    def build_objective_minimize_makespan(
        self,
        makespan_var: Any
    ) -> None:
        """
        Build objective to minimize makespan.

        Args:
            makespan_var: Variable representing makespan
        """
        self.model.Minimize(makespan_var)
        self.logger.debug("Set objective: minimize makespan")

    def build_objective_weighted(
        self,
        task_vars: Dict[str, Any],
        makespan_var: Any,
        makespan_weight: float = 1.0,
        priority_weight: float = 10.0
    ) -> None:
        """
        Build weighted objective function.

        Args:
            task_vars: Dictionary of task variables
            makespan_var: Variable representing makespan
            makespan_weight: Weight for makespan minimization
            priority_weight: Weight for priority optimization
        """
        objective_terms = []

        # Minimize makespan
        objective_terms.append(makespan_var * int(makespan_weight))

        # Maximize priority (minimize negative priority-weighted start times)
        for task_id, var in task_vars.items():
            priority = var.get("priority", 0)
            if "start" in var and priority > 0:
                # Negative because we want high-priority tasks early
                objective_terms.append(-var["start"] * priority * int(priority_weight))

        self.model.Minimize(sum(objective_terms))
        self.logger.debug("Set objective: weighted (makespan + priorities)")
