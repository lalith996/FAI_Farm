"""OR-Tools CSP scheduler for farm task scheduling."""

from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from ortools.sat.python import cp_model
import logging

from .constraints import ConstraintBuilder


@dataclass
class TaskAssignment:
    """Represents a task assignment."""
    task_id: str
    agent_id: str
    start_time: int
    end_time: int
    location: Tuple[int, int]
    priority: int = 0


@dataclass
class ScheduleResult:
    """Result of scheduling."""
    assignments: List[TaskAssignment] = field(default_factory=list)
    makespan: int = 0
    status: str = "UNKNOWN"
    solve_time: float = 0.0
    objective_value: Optional[float] = None


class FarmScheduler:
    """CSP-based scheduler for farm operations using OR-Tools."""

    def __init__(
        self,
        time_horizon: int = 100,
        resource_limits: Optional[Dict[str, int]] = None
    ):
        """
        Initialize the scheduler.

        Args:
            time_horizon: Maximum time horizon for scheduling
            resource_limits: Dict of resource_type -> max_count
        """
        self.time_horizon = time_horizon
        self.resource_limits = resource_limits or {
            "tractors": 2,
            "water_pumps": 2
        }

        self.logger = logging.getLogger("FarmScheduler")

    def schedule_tasks(
        self,
        tasks: List[Dict[str, Any]],
        agents: List[Dict[str, Any]],
        dependencies: Optional[List[Tuple[str, str]]] = None
    ) -> ScheduleResult:
        """
        Schedule tasks to agents with constraints.

        Args:
            tasks: List of task dictionaries with:
                - task_id: unique identifier
                - task_type: type of task
                - duration: estimated duration
                - location: (x, y) position
                - priority: priority level (higher = more urgent)
                - resource: resource type needed (optional)
            agents: List of agent dictionaries with:
                - agent_id: unique identifier
                - agent_type: type of agent
                - position: current (x, y) position
                - speed: movement speed
            dependencies: List of (predecessor_id, successor_id) tuples

        Returns:
            ScheduleResult with assignments
        """
        self.logger.info(f"Scheduling {len(tasks)} tasks with {len(agents)} agents")

        # Create CP-SAT model
        model = cp_model.CpModel()

        # Create variables for each task
        task_vars = {}
        task_intervals = {}
        agent_intervals: Dict[str, List[Any]] = {}

        for task in tasks:
            task_id = task["task_id"]
            duration = task.get("duration", 1)
            task_type = task.get("task_type", "unknown")

            # Find compatible agents
            compatible_agents = [
                a for a in agents
                if self._is_compatible(a, task_type)
            ]

            if not compatible_agents:
                self.logger.warning(f"No compatible agent for task {task_id}")
                continue

            # Create start and end variables
            start_var = model.NewIntVar(0, self.time_horizon, f"{task_id}_start")
            end_var = model.NewIntVar(0, self.time_horizon, f"{task_id}_end")

            # Duration constraint
            model.Add(end_var == start_var + duration)

            # Create interval variable
            interval_var = model.NewIntervalVar(
                start_var, duration, end_var, f"{task_id}_interval"
            )

            # Agent assignment (choose one compatible agent)
            agent_choice = model.NewIntVar(
                0, len(compatible_agents) - 1, f"{task_id}_agent_choice"
            )

            task_vars[task_id] = {
                "start": start_var,
                "end": end_var,
                "interval": interval_var,
                "agent_choice": agent_choice,
                "compatible_agents": compatible_agents,
                "duration": duration,
                "priority": task.get("priority", 0),
                "resource": task.get("resource")
            }

            task_intervals[task_id] = interval_var

        # Build constraints
        constraint_builder = ConstraintBuilder(model)

        # Add no-overlap constraints for each agent
        for agent in agents:
            agent_id = agent["agent_id"]
            agent_intervals[agent_id] = []

            # Collect intervals for this agent
            for task_id, var in task_vars.items():
                compatible = var["compatible_agents"]
                if any(a["agent_id"] == agent_id for a in compatible):
                    # Create interval for this agent-task combination
                    agent_task_interval = model.NewOptionalIntervalVar(
                        var["start"],
                        var["duration"],
                        var["end"],
                        model.NewBoolVar(f"{task_id}_{agent_id}_assigned"),
                        f"{task_id}_{agent_id}_interval"
                    )
                    agent_intervals[agent_id].append(agent_task_interval)

            # No overlap for this agent's tasks
            if agent_intervals[agent_id]:
                constraint_builder.add_no_overlap_constraint(
                    agent_intervals[agent_id],
                    agent_id
                )

        # Add resource constraints
        task_locations = {
            task["task_id"]: task["location"]
            for task in tasks if "location" in task
        }

        agent_speeds = {
            agent["agent_id"]: agent.get("speed", 1.0)
            for agent in agents
        }

        # constraint_builder.add_resource_constraints(
        #     task_vars, self.resource_limits, self.time_horizon
        # )

        # Add sequence constraints (dependencies)
        if dependencies:
            constraint_builder.add_sequence_constraints(task_vars, dependencies)

        # Add travel time constraints
        # constraint_builder.add_travel_time_constraints(
        #     task_vars, task_locations, agent_speeds
        # )

        # Add makespan variable
        makespan = model.NewIntVar(0, self.time_horizon, "makespan")
        constraint_builder.add_makespan_constraint(task_vars, makespan)

        # Set objective: minimize makespan with priority weighting
        constraint_builder.build_objective_weighted(
            task_vars,
            makespan,
            makespan_weight=1.0,
            priority_weight=5.0
        )

        # Solve
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 10.0

        self.logger.info("Solving CSP...")
        status = solver.Solve(model)

        # Extract results
        result = self._extract_results(
            status, solver, task_vars, tasks, agents
        )

        self.logger.info(
            f"Scheduling complete: {result.status}, "
            f"makespan={result.makespan}, "
            f"assignments={len(result.assignments)}"
        )

        return result

    def _is_compatible(self, agent: Dict[str, Any], task_type: str) -> bool:
        """
        Check if agent can perform task type.

        Args:
            agent: Agent dictionary
            task_type: Task type string

        Returns:
            True if compatible
        """
        agent_type = agent.get("agent_type", "").lower()
        task_type_lower = task_type.lower()

        compatibility_map = {
            "plough": ["plough"],
            "sow": ["sowing"],
            "water": ["watering"],
            "harvest": ["harvesting"],
            "treat": ["obstacle"],
            "treat_disease": ["obstacle"],
            "scout": ["drone"]
        }

        compatible_types = compatibility_map.get(task_type_lower, [])
        return any(ct in agent_type for ct in compatible_types)

    def _extract_results(
        self,
        status: int,
        solver: cp_model.CpSolver,
        task_vars: Dict[str, Any],
        tasks: List[Dict[str, Any]],
        agents: List[Dict[str, Any]]
    ) -> ScheduleResult:
        """
        Extract scheduling results from solved model.

        Args:
            status: Solver status
            solver: CP solver
            task_vars: Task variables
            tasks: Original task list
            agents: Agent list

        Returns:
            ScheduleResult
        """
        status_map = {
            cp_model.OPTIMAL: "OPTIMAL",
            cp_model.FEASIBLE: "FEASIBLE",
            cp_model.INFEASIBLE: "INFEASIBLE",
            cp_model.MODEL_INVALID: "MODEL_INVALID",
            cp_model.UNKNOWN: "UNKNOWN"
        }

        result = ScheduleResult(
            status=status_map.get(status, "UNKNOWN"),
            solve_time=solver.WallTime()
        )

        if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
            assignments = []

            for task in tasks:
                task_id = task["task_id"]
                if task_id not in task_vars:
                    continue

                var = task_vars[task_id]
                start_time = solver.Value(var["start"])
                end_time = solver.Value(var["end"])

                # Determine which agent was assigned
                compatible_agents = var["compatible_agents"]
                if compatible_agents:
                    agent_choice_idx = solver.Value(var["agent_choice"]) if "agent_choice" in var else 0
                    agent_choice_idx = min(agent_choice_idx, len(compatible_agents) - 1)
                    assigned_agent = compatible_agents[agent_choice_idx]

                    assignment = TaskAssignment(
                        task_id=task_id,
                        agent_id=assigned_agent["agent_id"],
                        start_time=start_time,
                        end_time=end_time,
                        location=task.get("location", (0, 0)),
                        priority=task.get("priority", 0)
                    )
                    assignments.append(assignment)

            result.assignments = sorted(assignments, key=lambda a: a.start_time)
            result.makespan = max((a.end_time for a in assignments), default=0)
            result.objective_value = solver.ObjectiveValue()

        return result

    def generate_schedule_from_actions(
        self,
        actions: List[Dict[str, Any]],
        agents: List[Dict[str, Any]]
    ) -> ScheduleResult:
        """
        Generate schedule from recommended actions.

        Args:
            actions: List of action dictionaries from reasoning engine
            agents: List of available agents

        Returns:
            ScheduleResult
        """
        # Convert actions to tasks
        tasks = []
        for i, action in enumerate(actions):
            task = {
                "task_id": f"task_{i}",
                "task_type": action.get("action", "unknown"),
                "duration": self._estimate_duration(action.get("action")),
                "location": action.get("target", (0, 0)),
                "priority": action.get("priority", 0),
                "resource": self._get_required_resource(action.get("action"))
            }
            tasks.append(task)

        # Schedule tasks
        return self.schedule_tasks(tasks, agents)

    def _estimate_duration(self, action_type: str) -> int:
        """
        Estimate task duration based on action type.

        Args:
            action_type: Type of action

        Returns:
            Estimated duration in time steps
        """
        duration_map = {
            "plough": 3,
            "sow": 2,
            "water": 1,
            "harvest": 4,
            "treat_disease": 2,
            "scout": 1
        }
        return duration_map.get(action_type, 2)

    def _get_required_resource(self, action_type: str) -> Optional[str]:
        """
        Get required resource for action type.

        Args:
            action_type: Type of action

        Returns:
            Resource type or None
        """
        resource_map = {
            "plough": "tractors",
            "harvest": "tractors",
            "water": "water_pumps"
        }
        return resource_map.get(action_type)

    def get_schedule_summary(self, result: ScheduleResult) -> str:
        """
        Get human-readable schedule summary.

        Args:
            result: Schedule result

        Returns:
            Formatted summary string
        """
        lines = ["=== SCHEDULE SUMMARY ==="]
        lines.append(f"Status: {result.status}")
        lines.append(f"Makespan: {result.makespan} time steps")
        lines.append(f"Solve time: {result.solve_time:.2f}s")
        lines.append(f"Total assignments: {len(result.assignments)}")
        lines.append("")

        # Group by agent
        agent_assignments: Dict[str, List[TaskAssignment]] = {}
        for assignment in result.assignments:
            agent_id = assignment.agent_id
            if agent_id not in agent_assignments:
                agent_assignments[agent_id] = []
            agent_assignments[agent_id].append(assignment)

        for agent_id, assignments in agent_assignments.items():
            lines.append(f"Agent: {agent_id}")
            for a in sorted(assignments, key=lambda x: x.start_time):
                lines.append(
                    f"  [{a.start_time:3d}-{a.end_time:3d}] {a.task_id} "
                    f"at {a.location} (priority={a.priority})"
                )
            lines.append("")

        return "\n".join(lines)
