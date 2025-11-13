"""Master agent for farm coordination and management."""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))

from typing import List, Dict, Any, Optional
import logging
from datetime import datetime

from reasoning.experta_engine import FarmKnowledgeEngine
from planning.planner import FarmPlanner, ActionPlan
from csp.scheduler import FarmScheduler, ScheduleResult
from orchestration.messages import MessageBus, MessageType
from orchestration.blackboard import Blackboard


class MasterAgent:
    """
    Master agent responsible for:
    - Knowledge base management
    - Reasoning and inference (Experta)
    - Task planning (PDDL)
    - Scheduling (CSP with OR-Tools)
    - Worker coordination
    """

    def __init__(
        self,
        agent_id: str = "master",
        message_bus: Optional[MessageBus] = None,
        blackboard: Optional[Blackboard] = None,
        kb_path: Optional[str] = None,
        enable_csp: bool = True,
        enable_pddl: bool = True
    ):
        """
        Initialize master agent.

        Args:
            agent_id: Agent identifier
            message_bus: Message bus for communication
            blackboard: Shared blackboard
            kb_path: Path to knowledge base
            enable_csp: Enable CSP scheduling
            enable_pddl: Enable PDDL planning
        """
        self.agent_id = agent_id
        self.message_bus = message_bus or MessageBus()
        self.blackboard = blackboard or Blackboard()

        # Register with message bus
        self.message_bus.register_agent(agent_id)

        # Initialize reasoning engine
        self.reasoning_engine = FarmKnowledgeEngine(kb_path)

        # Initialize planner (if enabled)
        self.enable_pddl = enable_pddl
        if enable_pddl:
            self.planner = FarmPlanner()
        else:
            self.planner = None

        # Initialize scheduler (if enabled)
        self.enable_csp = enable_csp
        if enable_csp:
            self.scheduler = FarmScheduler()
        else:
            self.scheduler = None

        # State tracking
        self.current_plan: List[ActionPlan] = []
        self.current_schedule: Optional[ScheduleResult] = None
        self.reasoning_traces: List[str] = []
        self.cycle_count = 0

        # Logger
        self.logger = logging.getLogger("MasterAgent")
        self.logger.info(f"Master agent initialized (CSP={'ON' if enable_csp else 'OFF'}, PDDL={'ON' if enable_pddl else 'OFF'})")

    def step(self, environment: Any) -> None:
        """
        Execute one step of master agent logic.

        Args:
            environment: Farm environment
        """
        self.cycle_count += 1

        # 1. Perceive environment
        env_state = self._perceive_environment(environment)

        # 2. Update knowledge base
        self._update_knowledge_base(env_state)

        # 3. Reason and generate actions
        recommended_actions = self._reason_and_infer(env_state)

        # 4. Plan actions (PDDL) if enabled
        if self.enable_pddl and recommended_actions:
            action_plans = self._plan_actions(recommended_actions, env_state)
        else:
            action_plans = self._convert_to_action_plans(recommended_actions)

        # 5. Schedule actions (CSP) if enabled
        if self.enable_csp and action_plans:
            schedule = self._schedule_actions(action_plans, env_state)
            self.current_schedule = schedule
        else:
            # Use simple first-come-first-served
            self._dispatch_actions_simple(action_plans)

        # 6. Dispatch tasks to workers
        if self.enable_csp and self.current_schedule:
            self._dispatch_scheduled_tasks(self.current_schedule)

        # 7. Process worker messages
        self._process_worker_messages()

        # 8. Log reasoning trace (every 10 cycles for visibility)
        if self.cycle_count % 10 == 0:
            self._log_reasoning_trace()

    def _perceive_environment(self, environment: Any) -> Dict[str, Any]:
        """
        Perceive current environment state.

        Args:
            environment: Farm environment

        Returns:
            Environment state dictionary
        """
        if hasattr(environment, 'get_statistics'):
            stats = environment.get_statistics()
        else:
            stats = {}

        if hasattr(environment, 'get_cells_needing_action'):
            cells_needing_action = environment.get_cells_needing_action()
        else:
            cells_needing_action = {}

        # Get cell info for water levels
        cell_info = {}
        if hasattr(environment, 'grid'):
            for row in environment.grid:
                for cell in row:
                    if hasattr(cell, 'water_level'):
                        cell_info[str((cell.x, cell.y))] = {
                            "water_level": cell.water_level,
                            "growth_stage": cell.growth_stage,
                            "state": cell.state.value
                        }

        return {
            "statistics": stats,
            "cells_needing_action": cells_needing_action,
            "cell_info": cell_info,
            "step": self.cycle_count
        }

    def _update_knowledge_base(self, env_state: Dict[str, Any]) -> None:
        """
        Update knowledge base with current state.

        Args:
            env_state: Environment state
        """
        # Update blackboard
        self.blackboard.update_world_state(env_state)

        # Update metrics
        if "statistics" in env_state:
            self.blackboard.update_metrics(env_state["statistics"])

    def _reason_and_infer(self, env_state: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Perform reasoning and inference to generate recommended actions.

        Args:
            env_state: Environment state

        Returns:
            List of recommended actions
        """
        # Get agent states from blackboard
        agent_states = list(self.blackboard.get_all_agent_states().values())

        # Get available resources
        resources = {
            "tractors": 2,  # From scenario config
            "water_pumps": 2
        }

        # Run inference
        actions, traces = self.reasoning_engine.reason_and_recommend(
            env_state,
            agent_states,
            resources
        )

        # Store traces
        self.reasoning_traces.extend([
            f"[{t.timestamp.strftime('%H:%M:%S')}] {t.rule_name}: {t.message}"
            for t in traces
        ])

        self.logger.info(f"Reasoning engine generated {len(actions)} actions")

        return actions

    def _plan_actions(
        self,
        actions: List[Dict[str, Any]],
        env_state: Dict[str, Any]
    ) -> List[ActionPlan]:
        """
        Generate action plans using PDDL planner.

        Args:
            actions: Recommended actions from reasoning
            env_state: Environment state

        Returns:
            List of action plans
        """
        if not self.planner:
            return []

        # Get cell states
        cell_states = {}
        if "cell_info" in env_state:
            for pos_str, info in env_state["cell_info"].items():
                try:
                    pos = eval(pos_str)  # Convert string to tuple
                    cell_states[pos] = info.get("state", "unprepared")
                except:
                    pass

        # Get agent states
        agent_states = list(self.blackboard.get_all_agent_states().values())

        # Extract priority cells from actions
        priorities = [
            action.get("target", (0, 0))
            for action in actions
            if "target" in action
        ]

        # Generate action sequence
        try:
            action_plans = self.planner.generate_action_sequence(
                cell_states,
                agent_states,
                priorities[:10]  # Top 10 priorities
            )

            self.current_plan = action_plans
            self.logger.info(f"PDDL planner generated {len(action_plans)} action plans")

            return action_plans

        except Exception as e:
            self.logger.error(f"PDDL planning failed: {e}")
            return self._convert_to_action_plans(actions)

    def _convert_to_action_plans(
        self,
        actions: List[Dict[str, Any]]
    ) -> List[ActionPlan]:
        """
        Convert recommended actions to action plans.

        Args:
            actions: List of action dictionaries

        Returns:
            List of ActionPlan objects
        """
        plans = []
        for i, action in enumerate(actions):
            plan = ActionPlan(
                action_name=action.get("action", "unknown"),
                agent=action.get("agent", "unknown"),
                target=action.get("target"),
                parameters=action.get("parameters", {}),
                estimated_duration=self._estimate_duration(action.get("action"))
            )
            plans.append(plan)

        return plans

    def _estimate_duration(self, action_name: str) -> int:
        """Estimate action duration."""
        durations = {
            "plough": 3,
            "sow": 2,
            "water": 1,
            "harvest": 4,
            "treat_disease": 2,
            "scout": 1
        }
        return durations.get(action_name, 2)

    def _schedule_actions(
        self,
        action_plans: List[ActionPlan],
        env_state: Dict[str, Any]
    ) -> Optional[ScheduleResult]:
        """
        Schedule actions using CSP scheduler.

        Args:
            action_plans: List of action plans
            env_state: Environment state

        Returns:
            Schedule result
        """
        if not self.scheduler:
            return None

        # Convert action plans to tasks
        tasks = []
        for i, plan in enumerate(action_plans):
            task = {
                "task_id": f"task_{self.cycle_count}_{i}",
                "task_type": plan.action_name,
                "duration": plan.estimated_duration,
                "location": plan.target or (0, 0),
                "priority": 5,  # Default priority
                "resource": self._get_required_resource(plan.action_name)
            }
            tasks.append(task)

        # Get agent states
        agents = list(self.blackboard.get_all_agent_states().values())

        if not agents:
            self.logger.warning("No agents available for scheduling")
            return None

        try:
            schedule = self.scheduler.schedule_tasks(tasks, agents)
            self.logger.info(f"CSP scheduler: {schedule.status}, makespan={schedule.makespan}")

            return schedule

        except Exception as e:
            self.logger.error(f"CSP scheduling failed: {e}")
            return None

    def _get_required_resource(self, action_name: str) -> Optional[str]:
        """Get required resource for action."""
        resource_map = {
            "plough": "tractors",
            "harvest": "tractors",
            "water": "water_pumps"
        }
        return resource_map.get(action_name)

    def _dispatch_scheduled_tasks(self, schedule: ScheduleResult) -> None:
        """
        Dispatch tasks according to schedule.

        Args:
            schedule: Schedule result
        """
        current_time = self.cycle_count

        # Dispatch tasks that should start now
        for assignment in schedule.assignments:
            if assignment.start_time == current_time:
                self.message_bus.send_task_request(
                    sender=self.agent_id,
                    recipient=assignment.agent_id,
                    task_id=assignment.task_id,
                    task_type=assignment.task_id.split("_")[0] if "_" in assignment.task_id else "unknown",
                    target_location=assignment.location,
                    priority=assignment.priority
                )

    def _dispatch_actions_simple(self, action_plans: List[ActionPlan]) -> None:
        """
        Simple dispatch without scheduling.

        Args:
            action_plans: List of action plans
        """
        for i, plan in enumerate(action_plans[:5]):  # Limit to 5 concurrent tasks
            self.message_bus.send_task_request(
                sender=self.agent_id,
                recipient=plan.agent,
                task_id=f"task_{self.cycle_count}_{i}",
                task_type=plan.action_name,
                target_location=plan.target or (0, 0),
                priority=5
            )

    def _process_worker_messages(self) -> None:
        """Process messages from workers."""
        # Check for messages
        while True:
            message = self.message_bus.receive_message(self.agent_id)
            if not message:
                break

            # Handle different message types
            if message.message_type == MessageType.RESULT:
                self._handle_result(message)
            elif message.message_type == MessageType.STATUS_UPDATE:
                self._handle_status_update(message)
            elif message.message_type == MessageType.ALERT:
                self._handle_alert(message)

    def _handle_result(self, message: Any) -> None:
        """Handle result message from worker."""
        content = message.content
        task_id = content.get("task_id")
        success = content.get("success", False)

        self.logger.debug(f"Task {task_id} completed: {success}")

        # Update blackboard
        if task_id:
            self.blackboard.update_task_status(task_id, "completed" if success else "failed", message.sender)

    def _handle_status_update(self, message: Any) -> None:
        """Handle status update from worker."""
        self.blackboard.update_agent_state(message.sender, message.content)

    def _handle_alert(self, message: Any) -> None:
        """Handle alert from worker."""
        content = message.content
        self.blackboard.add_alert(
            alert_type=content.get("alert_type", "unknown"),
            message=content.get("message", ""),
            severity=content.get("severity", "INFO")
        )

    def _log_reasoning_trace(self) -> None:
        """Log reasoning trace."""
        if self.reasoning_traces:
            trace_text = self.reasoning_engine.get_reasoning_trace_text(limit=5)
            self.logger.info(f"Recent reasoning:\n{trace_text}")

    def reason_and_plan(self, environment: Any) -> List[Dict[str, Any]]:
        """
        Public method for reasoning and planning.

        Args:
            environment: Farm environment

        Returns:
            List of tasks/actions
        """
        env_state = self._perceive_environment(environment)
        actions = self._reason_and_infer(env_state)
        return actions

    def get_status_report(self) -> Dict[str, Any]:
        """
        Get master agent status report.

        Returns:
            Status dictionary
        """
        return {
            "agent_id": self.agent_id,
            "cycle_count": self.cycle_count,
            "current_plan_size": len(self.current_plan),
            "reasoning_traces": len(self.reasoning_traces),
            "csp_enabled": self.enable_csp,
            "pddl_enabled": self.enable_pddl
        }

    def save_reasoning_trace(self, filepath: str) -> None:
        """
        Save reasoning trace to file.

        Args:
            filepath: Output file path
        """
        self.reasoning_engine.save_trace_to_file(filepath)
