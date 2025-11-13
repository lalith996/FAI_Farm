"""Base agent class for all agents in the farming simulation."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime
import logging
import networkx as nx


class AgentStatus(Enum):
    """Possible states for an agent."""
    IDLE = "idle"
    MOVING = "moving"
    WORKING = "working"
    WAITING = "waiting"
    ERROR = "error"


class AgentType(Enum):
    """Types of agents in the system."""
    MASTER = "master"
    PLOUGH = "plough"
    SOWING = "sowing"
    WATERING = "watering"
    OBSTACLE = "obstacle"
    HARVESTING = "harvesting"
    DRONE = "drone"


@dataclass
class Task:
    """Represents a task assigned to an agent."""
    task_id: str
    task_type: str
    target_location: Tuple[int, int]
    priority: int = 0
    parameters: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    deadline: Optional[datetime] = None
    dependencies: List[str] = field(default_factory=list)


@dataclass
class Message:
    """Message contract for agent communication."""
    message_id: str
    message_type: str  # TaskRequest, TaskAck, StatusUpdate, Alert, Result
    sender: str
    recipient: str
    content: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)


class AgentBase(ABC):
    """Base class for all agents in the farming simulation."""

    def __init__(
        self,
        agent_id: str,
        agent_type: AgentType,
        initial_position: Tuple[int, int],
        speed: float = 1.0
    ):
        """
        Initialize base agent.

        Args:
            agent_id: Unique identifier for the agent
            agent_type: Type of the agent
            initial_position: Starting (x, y) position on the grid
            speed: Movement speed (cells per step)
        """
        self.agent_id = agent_id
        self.agent_type = agent_type
        self.position = initial_position
        self.speed = speed
        self.status = AgentStatus.IDLE

        # Task management
        self.current_task: Optional[Task] = None
        self.task_queue: List[Task] = []
        self.completed_tasks: List[str] = []

        # Message handling
        self.inbox: List[Message] = []
        self.outbox: List[Message] = []

        # Path planning
        self.current_path: List[Tuple[int, int]] = []
        self.path_index: int = 0

        # Metrics
        self.total_distance_traveled: float = 0.0
        self.tasks_completed_count: int = 0
        self.energy_consumed: float = 0.0

        # Logger
        self.logger = logging.getLogger(f"Agent.{agent_id}")

    def receive_message(self, message: Message) -> None:
        """
        Receive a message from another agent or master.

        Args:
            message: The message to receive
        """
        self.inbox.append(message)
        self.logger.info(f"Received {message.message_type} from {message.sender}")

    def send_message(
        self,
        recipient: str,
        message_type: str,
        content: Dict[str, Any]
    ) -> Message:
        """
        Send a message to another agent or master.

        Args:
            recipient: ID of the receiving agent
            message_type: Type of message
            content: Message content

        Returns:
            The sent message
        """
        message = Message(
            message_id=f"{self.agent_id}_{len(self.outbox)}",
            message_type=message_type,
            sender=self.agent_id,
            recipient=recipient,
            content=content
        )
        self.outbox.append(message)
        self.logger.info(f"Sent {message_type} to {recipient}")
        return message

    def assign_task(self, task: Task) -> None:
        """
        Assign a new task to this agent.

        Args:
            task: The task to assign
        """
        self.task_queue.append(task)
        self.logger.info(f"Assigned task {task.task_id}: {task.task_type}")

        # Send acknowledgment
        self.send_message(
            recipient="master",
            message_type="TaskAck",
            content={"task_id": task.task_id, "status": "accepted"}
        )

    def get_next_task(self) -> Optional[Task]:
        """
        Get the next task from the queue.

        Returns:
            The next task or None if queue is empty
        """
        if self.task_queue:
            # Sort by priority (higher first) and deadline
            self.task_queue.sort(key=lambda t: (-t.priority, t.deadline or datetime.max))
            return self.task_queue.pop(0)
        return None

    def complete_task(self, task: Task, success: bool = True) -> None:
        """
        Mark a task as completed.

        Args:
            task: The completed task
            success: Whether the task succeeded
        """
        self.completed_tasks.append(task.task_id)
        self.tasks_completed_count += 1
        self.current_task = None
        self.status = AgentStatus.IDLE

        self.logger.info(f"Completed task {task.task_id}: {success}")

        # Send result message
        self.send_message(
            recipient="master",
            message_type="Result",
            content={
                "task_id": task.task_id,
                "success": success,
                "position": self.position
            }
        )

    def plan_path(
        self,
        start: Tuple[int, int],
        goal: Tuple[int, int],
        grid_size: int,
        obstacles: List[Tuple[int, int]]
    ) -> List[Tuple[int, int]]:
        """
        Plan a path from start to goal using A* algorithm.

        Args:
            start: Starting position
            goal: Goal position
            grid_size: Size of the grid
            obstacles: List of obstacle positions

        Returns:
            List of positions representing the path
        """
        # Create a graph for pathfinding
        G = nx.grid_2d_graph(grid_size, grid_size)

        # Remove obstacle nodes
        for obs in obstacles:
            if obs in G:
                G.remove_node(obs)

        try:
            # Use A* pathfinding
            path = nx.astar_path(G, start, goal)
            self.logger.info(f"Planned path from {start} to {goal}: {len(path)} steps")
            return path
        except nx.NetworkXNoPath:
            self.logger.warning(f"No path found from {start} to {goal}")
            return [start]

    def move_along_path(self) -> bool:
        """
        Move one step along the current path.

        Returns:
            True if destination reached, False otherwise
        """
        if not self.current_path or self.path_index >= len(self.current_path):
            return True

        next_pos = self.current_path[self.path_index]

        # Calculate distance
        distance = ((next_pos[0] - self.position[0])**2 +
                   (next_pos[1] - self.position[1])**2)**0.5

        self.total_distance_traveled += distance
        self.energy_consumed += distance * 0.1  # Simple energy model

        # Move to next position
        self.position = next_pos
        self.path_index += 1

        # Check if reached destination
        if self.path_index >= len(self.current_path):
            self.logger.info(f"Reached destination: {self.position}")
            return True

        return False

    def get_status_report(self) -> Dict[str, Any]:
        """
        Get current status report.

        Returns:
            Dictionary with agent status information
        """
        return {
            "agent_id": self.agent_id,
            "agent_type": self.agent_type.value,
            "status": self.status.value,
            "position": self.position,
            "current_task": self.current_task.task_id if self.current_task else None,
            "queue_length": len(self.task_queue),
            "tasks_completed": self.tasks_completed_count,
            "distance_traveled": self.total_distance_traveled,
            "energy_consumed": self.energy_consumed
        }

    @abstractmethod
    def perform_action(self, grid_state: Any) -> bool:
        """
        Perform the agent's specific action.

        Args:
            grid_state: Current state of the simulation grid

        Returns:
            True if action completed successfully
        """
        pass

    def step(self, grid_state: Any) -> None:
        """
        Execute one simulation step.

        Args:
            grid_state: Current state of the simulation grid
        """
        # Process inbox messages
        self._process_messages()

        # If no current task, get next one
        if not self.current_task and self.task_queue:
            self.current_task = self.get_next_task()
            if self.current_task:
                self.logger.info(f"Starting task {self.current_task.task_id}")

        # Execute current task
        if self.current_task:
            self._execute_task(grid_state)

        # Send status update periodically
        if hasattr(self, 'step_count'):
            self.step_count += 1
            if self.step_count % 10 == 0:  # Every 10 steps
                self._send_status_update()
        else:
            self.step_count = 0

    def _process_messages(self) -> None:
        """Process messages in inbox."""
        while self.inbox:
            message = self.inbox.pop(0)
            self._handle_message(message)

    def _handle_message(self, message: Message) -> None:
        """
        Handle a received message.

        Args:
            message: The message to handle
        """
        if message.message_type == "TaskRequest":
            task_data = message.content
            task = Task(
                task_id=task_data["task_id"],
                task_type=task_data["task_type"],
                target_location=tuple(task_data["target_location"]),
                priority=task_data.get("priority", 0),
                parameters=task_data.get("parameters", {})
            )
            self.assign_task(task)
        elif message.message_type == "Alert":
            self.logger.warning(f"Alert: {message.content}")

    def _execute_task(self, grid_state: Any) -> None:
        """
        Execute the current task.

        Args:
            grid_state: Current state of the simulation grid
        """
        if not self.current_task:
            return

        # If not at target location, move towards it
        if self.position != self.current_task.target_location:
            if not self.current_path or self.path_index >= len(self.current_path):
                # Plan new path
                obstacles = getattr(grid_state, 'obstacles', [])
                grid_size = getattr(grid_state, 'size', 50)
                self.current_path = self.plan_path(
                    self.position,
                    self.current_task.target_location,
                    grid_size,
                    obstacles
                )
                self.path_index = 0

            self.status = AgentStatus.MOVING
            reached = self.move_along_path()

            if not reached:
                return

        # At target location, perform action
        self.status = AgentStatus.WORKING
        success = self.perform_action(grid_state)

        if success:
            self.complete_task(self.current_task, success=True)
        else:
            self.logger.error(f"Failed to complete task {self.current_task.task_id}")
            self.complete_task(self.current_task, success=False)

    def _send_status_update(self) -> None:
        """Send periodic status update to master."""
        self.send_message(
            recipient="master",
            message_type="StatusUpdate",
            content=self.get_status_report()
        )
