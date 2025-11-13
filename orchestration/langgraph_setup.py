"""Orchestration graph for master-worker agent coordination."""

from typing import Dict, Any, List, Optional, Callable
from enum import Enum
import logging

from .messages import MessageBus, MessageType, MessageContract
from .blackboard import Blackboard


class NodeType(Enum):
    """Types of nodes in the orchestration graph."""
    MASTER = "master"
    WORKER = "worker"
    DECISION = "decision"
    AGGREGATOR = "aggregator"


class OrchestrationGraph:
    """
    Orchestration graph for multi-agent coordination.

    Implements a directed graph where nodes represent agent actions
    and edges represent message flows and dependencies.
    """

    def __init__(
        self,
        message_bus: MessageBus,
        blackboard: Blackboard
    ):
        """
        Initialize orchestration graph.

        Args:
            message_bus: Message bus for communication
            blackboard: Shared blackboard
        """
        self.message_bus = message_bus
        self.blackboard = blackboard
        self.logger = logging.getLogger("OrchestrationGraph")

        # Graph structure
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.edges: List[Dict[str, Any]] = []

        # Execution state
        self.current_state = "idle"
        self.execution_history: List[Dict[str, Any]] = []

        # Error handling
        self.error_handlers: Dict[str, Callable] = {}
        self.retry_policies: Dict[str, Dict[str, Any]] = {}

        # Initialize default graph
        self._setup_default_graph()

    def _setup_default_graph(self) -> None:
        """Setup default orchestration graph."""
        # Master node
        self.add_node(
            "master_reasoning",
            NodeType.MASTER,
            description="Master agent reasoning and planning"
        )

        # Decision node
        self.add_node(
            "task_dispatch",
            NodeType.DECISION,
            description="Dispatch tasks to workers"
        )

        # Worker nodes
        self.add_node(
            "worker_execution",
            NodeType.WORKER,
            description="Workers execute tasks"
        )

        # Aggregator node
        self.add_node(
            "result_aggregation",
            NodeType.AGGREGATOR,
            description="Aggregate worker results"
        )

        # Define edges (message flows)
        self.add_edge(
            "master_reasoning",
            "task_dispatch",
            condition=lambda state: len(state.get("tasks", [])) > 0
        )

        self.add_edge(
            "task_dispatch",
            "worker_execution",
            condition=lambda state: len(state.get("dispatched_tasks", [])) > 0
        )

        self.add_edge(
            "worker_execution",
            "result_aggregation",
            condition=lambda state: state.get("workers_done", 0) >= state.get("workers_active", 1)
        )

        self.add_edge(
            "result_aggregation",
            "master_reasoning",
            condition=lambda state: not state.get("simulation_complete", False)
        )

    def add_node(
        self,
        node_id: str,
        node_type: NodeType,
        description: str = "",
        handler: Optional[Callable] = None
    ) -> None:
        """
        Add a node to the graph.

        Args:
            node_id: Node identifier
            node_type: Type of node
            description: Node description
            handler: Handler function for the node
        """
        self.nodes[node_id] = {
            "id": node_id,
            "type": node_type,
            "description": description,
            "handler": handler,
            "executions": 0
        }
        self.logger.debug(f"Added node: {node_id} ({node_type.value})")

    def add_edge(
        self,
        from_node: str,
        to_node: str,
        condition: Optional[Callable[[Dict[str, Any]], bool]] = None
    ) -> None:
        """
        Add an edge between nodes.

        Args:
            from_node: Source node ID
            to_node: Target node ID
            condition: Optional condition function
        """
        edge = {
            "from": from_node,
            "to": to_node,
            "condition": condition
        }
        self.edges.append(edge)
        self.logger.debug(f"Added edge: {from_node} -> {to_node}")

    def set_error_handler(
        self,
        node_id: str,
        handler: Callable[[Exception, Dict[str, Any]], Dict[str, Any]]
    ) -> None:
        """
        Set error handler for a node.

        Args:
            node_id: Node identifier
            handler: Error handler function
        """
        self.error_handlers[node_id] = handler

    def set_retry_policy(
        self,
        node_id: str,
        max_retries: int = 3,
        backoff: float = 1.0
    ) -> None:
        """
        Set retry policy for a node.

        Args:
            node_id: Node identifier
            max_retries: Maximum number of retries
            backoff: Backoff multiplier
        """
        self.retry_policies[node_id] = {
            "max_retries": max_retries,
            "backoff": backoff,
            "attempts": 0
        }

    def execute_node(
        self,
        node_id: str,
        state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute a node.

        Args:
            node_id: Node identifier
            state: Current state

        Returns:
            Updated state
        """
        if node_id not in self.nodes:
            self.logger.error(f"Node not found: {node_id}")
            return state

        node = self.nodes[node_id]
        node["executions"] += 1

        self.logger.info(f"Executing node: {node_id}")

        try:
            # Execute node handler if present
            if node["handler"]:
                state = node["handler"](state)

            # Record execution
            self.execution_history.append({
                "node_id": node_id,
                "state_snapshot": state.copy(),
                "success": True
            })

        except Exception as e:
            self.logger.error(f"Error executing node {node_id}: {e}")

            # Handle error
            if node_id in self.error_handlers:
                state = self.error_handlers[node_id](e, state)
            else:
                state["error"] = str(e)
                state["failed_node"] = node_id

            # Record failure
            self.execution_history.append({
                "node_id": node_id,
                "state_snapshot": state.copy(),
                "success": False,
                "error": str(e)
            })

        return state

    def get_next_nodes(
        self,
        current_node: str,
        state: Dict[str, Any]
    ) -> List[str]:
        """
        Get next nodes based on current node and state.

        Args:
            current_node: Current node ID
            state: Current state

        Returns:
            List of next node IDs
        """
        next_nodes = []

        for edge in self.edges:
            if edge["from"] == current_node:
                # Check condition if present
                if edge["condition"] is None or edge["condition"](state):
                    next_nodes.append(edge["to"])

        return next_nodes

    def run_cycle(self, initial_state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run one cycle of the orchestration graph.

        Args:
            initial_state: Initial state

        Returns:
            Final state after cycle
        """
        state = initial_state.copy()
        current_nodes = ["master_reasoning"]  # Start with master

        visited = set()
        max_iterations = 100
        iteration = 0

        while current_nodes and iteration < max_iterations:
            iteration += 1
            next_nodes = []

            for node_id in current_nodes:
                if node_id in visited:
                    continue

                # Execute node
                state = self.execute_node(node_id, state)
                visited.add(node_id)

                # Get next nodes
                next_nodes.extend(self.get_next_nodes(node_id, state))

            current_nodes = next_nodes

        if iteration >= max_iterations:
            self.logger.warning("Max iterations reached in orchestration cycle")

        return state

    def coordinate_master_worker(
        self,
        master_agent: Any,
        worker_agents: List[Any],
        environment: Any
    ) -> Dict[str, Any]:
        """
        Coordinate master-worker interaction.

        Args:
            master_agent: Master agent instance
            worker_agents: List of worker agents
            environment: Environment instance

        Returns:
            Coordination result
        """
        # Update blackboard with current state
        self.blackboard.update_world_state(
            environment.get_statistics() if hasattr(environment, 'get_statistics') else {}
        )

        for agent in worker_agents:
            if hasattr(agent, 'get_status_report'):
                self.blackboard.update_agent_state(
                    agent.agent_id,
                    agent.get_status_report()
                )

        # Master reasoning phase
        if hasattr(master_agent, 'reason_and_plan'):
            tasks = master_agent.reason_and_plan(environment)
            self.logger.info(f"Master generated {len(tasks)} tasks")

            # Dispatch tasks to workers
            for task in tasks:
                # Find appropriate worker
                worker = self._find_worker_for_task(task, worker_agents)
                if worker:
                    # Send task request
                    self.message_bus.send_task_request(
                        sender="master",
                        recipient=worker.agent_id,
                        task_id=task.get("task_id", "unknown"),
                        task_type=task.get("action", "unknown"),
                        target_location=task.get("target", (0, 0)),
                        priority=task.get("priority", 0)
                    )

        # Process worker messages
        for agent in worker_agents:
            message = self.message_bus.receive_message(agent.agent_id)
            if message:
                agent.receive_message(message)

        # Collect results
        results = []
        for agent in worker_agents:
            if hasattr(agent, 'outbox') and agent.outbox:
                for msg in agent.outbox:
                    if msg.message_type == "Result":
                        results.append(msg.content)
                        self.message_bus.send_message(msg)
                agent.outbox.clear()

        return {
            "tasks_generated": len(tasks) if 'tasks' in locals() else 0,
            "results_collected": len(results)
        }

    def _find_worker_for_task(
        self,
        task: Dict[str, Any],
        workers: List[Any]
    ) -> Optional[Any]:
        """
        Find appropriate worker for a task.

        Args:
            task: Task dictionary
            workers: List of worker agents

        Returns:
            Worker agent or None
        """
        task_type = task.get("action", "").lower()

        type_map = {
            "plough": "plough",
            "sow": "sowing",
            "water": "watering",
            "harvest": "harvesting",
            "treat": "obstacle",
            "treat_disease": "obstacle",
            "scout": "drone"
        }

        required_type = type_map.get(task_type, "")

        # Find idle worker of required type
        for worker in workers:
            if hasattr(worker, 'agent_type') and hasattr(worker, 'status'):
                if required_type in worker.agent_type.value.lower():
                    if worker.status.value == "idle":
                        return worker

        # If no idle worker, return first matching type
        for worker in workers:
            if hasattr(worker, 'agent_type'):
                if required_type in worker.agent_type.value.lower():
                    return worker

        return None

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get orchestration statistics.

        Returns:
            Statistics dictionary
        """
        return {
            "nodes": len(self.nodes),
            "edges": len(self.edges),
            "executions": len(self.execution_history),
            "node_execution_counts": {
                node_id: node["executions"]
                for node_id, node in self.nodes.items()
            },
            "message_bus_stats": self.message_bus.get_statistics(),
            "blackboard_summary": self.blackboard.get_summary()
        }

    def visualize_graph(self) -> str:
        """
        Get text visualization of the graph.

        Returns:
            Graph visualization
        """
        lines = ["=== ORCHESTRATION GRAPH ===", ""]
        lines.append("Nodes:")
        for node_id, node in self.nodes.items():
            lines.append(f"  - {node_id} ({node['type'].value}): {node['description']}")
        lines.append("")
        lines.append("Edges:")
        for edge in self.edges:
            cond = " [conditional]" if edge["condition"] else ""
            lines.append(f"  {edge['from']} -> {edge['to']}{cond}")

        return "\n".join(lines)
