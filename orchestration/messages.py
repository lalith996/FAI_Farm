"""Message passing system for agent orchestration."""

from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
from queue import Queue, Empty
import logging
import threading


class MessageType(Enum):
    """Types of messages in the system."""
    TASK_REQUEST = "TaskRequest"
    TASK_ACK = "TaskAck"
    STATUS_UPDATE = "StatusUpdate"
    ALERT = "Alert"
    RESULT = "Result"
    QUERY = "Query"
    RESPONSE = "Response"


@dataclass
class MessageContract:
    """
    Standard message contract for agent communication.

    Follows the specification: TaskRequest, TaskAck, StatusUpdate, Alert, Result
    """
    message_id: str
    message_type: MessageType
    sender: str
    recipient: str
    content: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)
    correlation_id: Optional[str] = None  # For request-response correlation
    priority: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary."""
        return {
            "message_id": self.message_id,
            "message_type": self.message_type.value,
            "sender": self.sender,
            "recipient": self.recipient,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "correlation_id": self.correlation_id,
            "priority": self.priority
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MessageContract":
        """Create message from dictionary."""
        return cls(
            message_id=data["message_id"],
            message_type=MessageType(data["message_type"]),
            sender=data["sender"],
            recipient=data["recipient"],
            content=data["content"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            correlation_id=data.get("correlation_id"),
            priority=data.get("priority", 0)
        )


class MessageBus:
    """
    Central message bus for agent communication.

    Implements a publish-subscribe pattern with routing.
    """

    def __init__(self):
        """Initialize message bus."""
        self.queues: Dict[str, Queue] = {}
        self.subscribers: Dict[str, List[Callable]] = {}
        self.message_history: List[MessageContract] = []
        self.logger = logging.getLogger("MessageBus")
        self.lock = threading.Lock()

        # Statistics
        self.messages_sent = 0
        self.messages_delivered = 0

    def register_agent(self, agent_id: str) -> None:
        """
        Register an agent with the message bus.

        Args:
            agent_id: Agent identifier
        """
        with self.lock:
            if agent_id not in self.queues:
                self.queues[agent_id] = Queue()
                self.subscribers[agent_id] = []
                self.logger.info(f"Registered agent: {agent_id}")

    def subscribe(
        self,
        agent_id: str,
        callback: Callable[[MessageContract], None]
    ) -> None:
        """
        Subscribe to messages with a callback.

        Args:
            agent_id: Agent identifier
            callback: Callback function to handle messages
        """
        with self.lock:
            if agent_id not in self.subscribers:
                self.subscribers[agent_id] = []
            self.subscribers[agent_id].append(callback)
            self.logger.debug(f"Added subscriber callback for {agent_id}")

    def send_message(self, message: MessageContract) -> bool:
        """
        Send a message to a recipient.

        Args:
            message: Message to send

        Returns:
            True if message was queued successfully
        """
        with self.lock:
            recipient = message.recipient

            # Handle broadcast
            if recipient == "broadcast":
                for agent_id in self.queues.keys():
                    if agent_id != message.sender:
                        self.queues[agent_id].put(message)
                        self.messages_delivered += 1
            elif recipient in self.queues:
                self.queues[recipient].put(message)
                self.messages_delivered += 1
            else:
                self.logger.warning(f"Recipient not found: {recipient}")
                return False

            # Store in history
            self.message_history.append(message)
            self.messages_sent += 1

            self.logger.debug(
                f"Message {message.message_id}: {message.sender} -> {message.recipient} "
                f"({message.message_type.value})"
            )

            return True

    def receive_message(
        self,
        agent_id: str,
        timeout: Optional[float] = None
    ) -> Optional[MessageContract]:
        """
        Receive a message from queue.

        Args:
            agent_id: Agent identifier
            timeout: Timeout in seconds (None = non-blocking)

        Returns:
            Message or None if no message available
        """
        if agent_id not in self.queues:
            self.logger.warning(f"Agent not registered: {agent_id}")
            return None

        try:
            if timeout is None:
                message = self.queues[agent_id].get_nowait()
            else:
                message = self.queues[agent_id].get(timeout=timeout)

            # Notify subscribers
            if agent_id in self.subscribers:
                for callback in self.subscribers[agent_id]:
                    try:
                        callback(message)
                    except Exception as e:
                        self.logger.error(f"Subscriber callback error: {e}")

            return message

        except Empty:
            return None

    def get_pending_count(self, agent_id: str) -> int:
        """
        Get number of pending messages for an agent.

        Args:
            agent_id: Agent identifier

        Returns:
            Number of pending messages
        """
        if agent_id in self.queues:
            return self.queues[agent_id].qsize()
        return 0

    def broadcast_message(
        self,
        sender: str,
        message_type: MessageType,
        content: Dict[str, Any]
    ) -> None:
        """
        Broadcast a message to all agents.

        Args:
            sender: Sender identifier
            message_type: Type of message
            content: Message content
        """
        message = MessageContract(
            message_id=f"{sender}_{self.messages_sent}",
            message_type=message_type,
            sender=sender,
            recipient="broadcast",
            content=content
        )
        self.send_message(message)

    def send_task_request(
        self,
        sender: str,
        recipient: str,
        task_id: str,
        task_type: str,
        target_location: tuple,
        priority: int = 0,
        parameters: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Send a task request message.

        Args:
            sender: Sender identifier
            recipient: Recipient identifier
            task_id: Task identifier
            task_type: Type of task
            target_location: Target location tuple
            priority: Task priority
            parameters: Additional parameters

        Returns:
            Message ID
        """
        message = MessageContract(
            message_id=f"{sender}_req_{task_id}",
            message_type=MessageType.TASK_REQUEST,
            sender=sender,
            recipient=recipient,
            content={
                "task_id": task_id,
                "task_type": task_type,
                "target_location": target_location,
                "priority": priority,
                "parameters": parameters or {}
            },
            priority=priority
        )
        self.send_message(message)
        return message.message_id

    def send_status_update(
        self,
        sender: str,
        recipient: str,
        status: Dict[str, Any]
    ) -> None:
        """
        Send a status update message.

        Args:
            sender: Sender identifier
            recipient: Recipient identifier (typically "master")
            status: Status information
        """
        message = MessageContract(
            message_id=f"{sender}_status_{self.messages_sent}",
            message_type=MessageType.STATUS_UPDATE,
            sender=sender,
            recipient=recipient,
            content=status
        )
        self.send_message(message)

    def send_alert(
        self,
        sender: str,
        recipient: str,
        alert_type: str,
        alert_message: str,
        severity: str = "INFO"
    ) -> None:
        """
        Send an alert message.

        Args:
            sender: Sender identifier
            recipient: Recipient identifier
            alert_type: Type of alert
            alert_message: Alert message
            severity: Severity level (INFO, WARNING, ERROR)
        """
        message = MessageContract(
            message_id=f"{sender}_alert_{self.messages_sent}",
            message_type=MessageType.ALERT,
            sender=sender,
            recipient=recipient,
            content={
                "alert_type": alert_type,
                "message": alert_message,
                "severity": severity
            },
            priority=5 if severity == "ERROR" else 3 if severity == "WARNING" else 1
        )
        self.send_message(message)

    def get_message_history(
        self,
        agent_id: Optional[str] = None,
        message_type: Optional[MessageType] = None,
        limit: int = 100
    ) -> List[MessageContract]:
        """
        Get message history.

        Args:
            agent_id: Filter by agent (sender or recipient)
            message_type: Filter by message type
            limit: Maximum number of messages

        Returns:
            List of messages
        """
        messages = self.message_history[-limit:]

        if agent_id:
            messages = [
                m for m in messages
                if m.sender == agent_id or m.recipient == agent_id
            ]

        if message_type:
            messages = [m for m in messages if m.message_type == message_type]

        return messages

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get message bus statistics.

        Returns:
            Statistics dictionary
        """
        return {
            "total_sent": self.messages_sent,
            "total_delivered": self.messages_delivered,
            "registered_agents": len(self.queues),
            "history_size": len(self.message_history),
            "pending_by_agent": {
                agent_id: self.get_pending_count(agent_id)
                for agent_id in self.queues.keys()
            }
        }

    def clear_history(self) -> None:
        """Clear message history."""
        with self.lock:
            self.message_history.clear()
            self.logger.info("Cleared message history")
