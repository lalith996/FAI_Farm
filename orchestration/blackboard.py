"""Blackboard pattern for shared state in multi-agent system."""

from typing import Any, Dict, Optional, List, Set
from datetime import datetime
import threading
import logging


class Blackboard:
    """
    Blackboard for shared knowledge and state.

    Implements the blackboard architectural pattern where multiple
    agents can read and write shared information.
    """

    def __init__(self):
        """Initialize blackboard."""
        self.data: Dict[str, Any] = {}
        self.metadata: Dict[str, Dict[str, Any]] = {}
        self.subscribers: Dict[str, List[callable]] = {}
        self.lock = threading.RLock()
        self.logger = logging.getLogger("Blackboard")

        # Initialize sections
        self._initialize_sections()

    def _initialize_sections(self) -> None:
        """Initialize blackboard sections."""
        self.data = {
            "world_state": {},
            "agent_states": {},
            "tasks": {},
            "goals": {},
            "plans": {},
            "knowledge": {},
            "alerts": [],
            "metrics": {}
        }

    def write(
        self,
        key: str,
        value: Any,
        author: str,
        section: str = "knowledge"
    ) -> None:
        """
        Write data to blackboard.

        Args:
            key: Data key
            value: Data value
            author: Agent writing the data
            section: Blackboard section
        """
        with self.lock:
            if section not in self.data:
                self.data[section] = {}

            self.data[section][key] = value

            # Update metadata
            self.metadata[f"{section}.{key}"] = {
                "author": author,
                "timestamp": datetime.now(),
                "version": self.metadata.get(f"{section}.{key}", {}).get("version", 0) + 1
            }

            self.logger.debug(f"Write: {section}.{key} by {author}")

            # Notify subscribers
            self._notify_subscribers(section, key, value)

    def read(
        self,
        key: str,
        section: str = "knowledge",
        default: Any = None
    ) -> Any:
        """
        Read data from blackboard.

        Args:
            key: Data key
            section: Blackboard section
            default: Default value if key not found

        Returns:
            Data value or default
        """
        with self.lock:
            if section in self.data:
                return self.data[section].get(key, default)
            return default

    def read_section(self, section: str) -> Dict[str, Any]:
        """
        Read entire section.

        Args:
            section: Section name

        Returns:
            Section data
        """
        with self.lock:
            return self.data.get(section, {}).copy()

    def update_world_state(self, state: Dict[str, Any]) -> None:
        """
        Update world state.

        Args:
            state: World state dictionary
        """
        self.write("current", state, "system", "world_state")

    def get_world_state(self) -> Dict[str, Any]:
        """
        Get current world state.

        Returns:
            World state dictionary
        """
        return self.read("current", "world_state", {})

    def update_agent_state(
        self,
        agent_id: str,
        state: Dict[str, Any]
    ) -> None:
        """
        Update agent state.

        Args:
            agent_id: Agent identifier
            state: Agent state dictionary
        """
        with self.lock:
            if "agent_states" not in self.data:
                self.data["agent_states"] = {}
            self.data["agent_states"][agent_id] = state

    def get_agent_state(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """
        Get agent state.

        Args:
            agent_id: Agent identifier

        Returns:
            Agent state or None
        """
        return self.read(agent_id, "agent_states")

    def get_all_agent_states(self) -> Dict[str, Dict[str, Any]]:
        """
        Get all agent states.

        Returns:
            Dictionary of agent states
        """
        return self.read_section("agent_states")

    def add_task(
        self,
        task_id: str,
        task_data: Dict[str, Any]
    ) -> None:
        """
        Add a task to the blackboard.

        Args:
            task_id: Task identifier
            task_data: Task data
        """
        self.write(task_id, task_data, "master", "tasks")

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        Get task by ID.

        Args:
            task_id: Task identifier

        Returns:
            Task data or None
        """
        return self.read(task_id, "tasks")

    def get_all_tasks(self) -> Dict[str, Dict[str, Any]]:
        """
        Get all tasks.

        Returns:
            Dictionary of tasks
        """
        return self.read_section("tasks")

    def update_task_status(
        self,
        task_id: str,
        status: str,
        agent_id: str
    ) -> None:
        """
        Update task status.

        Args:
            task_id: Task identifier
            status: New status
            agent_id: Agent updating the status
        """
        task = self.get_task(task_id)
        if task:
            task["status"] = status
            task["last_updated"] = datetime.now()
            task["updated_by"] = agent_id
            self.write(task_id, task, agent_id, "tasks")

    def add_alert(
        self,
        alert_type: str,
        message: str,
        severity: str = "INFO"
    ) -> None:
        """
        Add an alert.

        Args:
            alert_type: Type of alert
            message: Alert message
            severity: Severity level
        """
        with self.lock:
            alert = {
                "type": alert_type,
                "message": message,
                "severity": severity,
                "timestamp": datetime.now()
            }
            if "alerts" not in self.data:
                self.data["alerts"] = []
            self.data["alerts"].append(alert)

            # Keep only recent alerts
            if len(self.data["alerts"]) > 100:
                self.data["alerts"] = self.data["alerts"][-100:]

    def get_alerts(
        self,
        severity: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get recent alerts.

        Args:
            severity: Filter by severity
            limit: Maximum number of alerts

        Returns:
            List of alerts
        """
        with self.lock:
            alerts = self.data.get("alerts", [])[-limit:]

            if severity:
                alerts = [a for a in alerts if a["severity"] == severity]

            return alerts

    def set_goal(
        self,
        goal_id: str,
        goal_data: Dict[str, Any]
    ) -> None:
        """
        Set a goal.

        Args:
            goal_id: Goal identifier
            goal_data: Goal data
        """
        self.write(goal_id, goal_data, "master", "goals")

    def get_goals(self) -> Dict[str, Dict[str, Any]]:
        """
        Get all goals.

        Returns:
            Dictionary of goals
        """
        return self.read_section("goals")

    def set_plan(
        self,
        plan_id: str,
        plan_data: Dict[str, Any]
    ) -> None:
        """
        Set a plan.

        Args:
            plan_id: Plan identifier
            plan_data: Plan data
        """
        self.write(plan_id, plan_data, "master", "plans")

    def get_plan(self, plan_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a plan.

        Args:
            plan_id: Plan identifier

        Returns:
            Plan data or None
        """
        return self.read(plan_id, "plans")

    def update_metrics(self, metrics: Dict[str, Any]) -> None:
        """
        Update metrics.

        Args:
            metrics: Metrics dictionary
        """
        with self.lock:
            if "metrics" not in self.data:
                self.data["metrics"] = {}
            self.data["metrics"].update(metrics)
            self.data["metrics"]["last_updated"] = datetime.now()

    def get_metrics(self) -> Dict[str, Any]:
        """
        Get current metrics.

        Returns:
            Metrics dictionary
        """
        return self.read_section("metrics")

    def subscribe(
        self,
        section: str,
        callback: callable
    ) -> None:
        """
        Subscribe to changes in a section.

        Args:
            section: Section to monitor
            callback: Callback function(key, value)
        """
        with self.lock:
            if section not in self.subscribers:
                self.subscribers[section] = []
            self.subscribers[section].append(callback)

    def _notify_subscribers(
        self,
        section: str,
        key: str,
        value: Any
    ) -> None:
        """
        Notify subscribers of changes.

        Args:
            section: Section that changed
            key: Key that changed
            value: New value
        """
        if section in self.subscribers:
            for callback in self.subscribers[section]:
                try:
                    callback(key, value)
                except Exception as e:
                    self.logger.error(f"Subscriber callback error: {e}")

    def get_metadata(self, key: str, section: str) -> Optional[Dict[str, Any]]:
        """
        Get metadata for a key.

        Args:
            key: Data key
            section: Section name

        Returns:
            Metadata or None
        """
        return self.metadata.get(f"{section}.{key}")

    def clear_section(self, section: str) -> None:
        """
        Clear a section.

        Args:
            section: Section to clear
        """
        with self.lock:
            if section in self.data:
                self.data[section] = {} if section != "alerts" else []
                self.logger.info(f"Cleared section: {section}")

    def get_summary(self) -> Dict[str, Any]:
        """
        Get blackboard summary.

        Returns:
            Summary dictionary
        """
        with self.lock:
            return {
                "sections": list(self.data.keys()),
                "total_entries": sum(
                    len(v) if isinstance(v, (dict, list)) else 1
                    for v in self.data.values()
                ),
                "agent_count": len(self.data.get("agent_states", {})),
                "task_count": len(self.data.get("tasks", {})),
                "goal_count": len(self.data.get("goals", {})),
                "alert_count": len(self.data.get("alerts", [])),
                "subscribers": {
                    section: len(callbacks)
                    for section, callbacks in self.subscribers.items()
                }
            }
