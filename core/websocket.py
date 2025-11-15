"""WebSocket manager for real-time updates.

Features:
- Real-time simulation progress updates
- Live metrics streaming
- Agent status updates
- Broadcast messages
- Connection management
- Room-based subscriptions
"""

from typing import Dict, Set, Optional, Any, List
from datetime import datetime
import asyncio
import json
import logging
from collections import defaultdict

from fastapi import WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

from core.logging_config import get_logger

logger = get_logger(__name__)


class ConnectionManager:
    """Manage WebSocket connections with room-based subscriptions."""

    def __init__(self):
        # Active connections by client_id
        self.active_connections: Dict[str, WebSocket] = {}

        # Room subscriptions: room_id -> set of client_ids
        self.rooms: Dict[str, Set[str]] = defaultdict(set)

        # Client subscriptions: client_id -> set of room_ids
        self.client_rooms: Dict[str, Set[str]] = defaultdict(set)

        # Message queue for offline clients
        self.message_queue: Dict[str, List[dict]] = defaultdict(list)
        self.max_queue_size = 100

    async def connect(self, websocket: WebSocket, client_id: str):
        """Accept and register a new WebSocket connection.

        Args:
            websocket: WebSocket connection
            client_id: Unique client identifier
        """
        await websocket.accept()
        self.active_connections[client_id] = websocket

        logger.info(f"WebSocket connected: client_id={client_id}")

        # Send queued messages
        if client_id in self.message_queue:
            for message in self.message_queue[client_id]:
                await self.send_personal_message(message, client_id)
            self.message_queue[client_id].clear()

        # Send connection confirmation
        await self.send_personal_message({
            "type": "connection",
            "status": "connected",
            "client_id": client_id,
            "timestamp": datetime.utcnow().isoformat()
        }, client_id)

    def disconnect(self, client_id: str):
        """Disconnect and cleanup a client.

        Args:
            client_id: Client to disconnect
        """
        # Remove from all rooms
        if client_id in self.client_rooms:
            for room_id in self.client_rooms[client_id]:
                self.rooms[room_id].discard(client_id)
            del self.client_rooms[client_id]

        # Remove connection
        if client_id in self.active_connections:
            del self.active_connections[client_id]

        logger.info(f"WebSocket disconnected: client_id={client_id}")

    async def join_room(self, client_id: str, room_id: str):
        """Subscribe a client to a room.

        Args:
            client_id: Client identifier
            room_id: Room to join (e.g., "simulation:123")
        """
        self.rooms[room_id].add(client_id)
        self.client_rooms[client_id].add(room_id)

        logger.info(f"Client {client_id} joined room {room_id}")

        await self.send_personal_message({
            "type": "room_joined",
            "room_id": room_id,
            "timestamp": datetime.utcnow().isoformat()
        }, client_id)

    async def leave_room(self, client_id: str, room_id: str):
        """Unsubscribe a client from a room.

        Args:
            client_id: Client identifier
            room_id: Room to leave
        """
        self.rooms[room_id].discard(client_id)
        self.client_rooms[client_id].discard(room_id)

        logger.info(f"Client {client_id} left room {room_id}")

        await self.send_personal_message({
            "type": "room_left",
            "room_id": room_id,
            "timestamp": datetime.utcnow().isoformat()
        }, client_id)

    async def send_personal_message(self, message: dict, client_id: str):
        """Send message to a specific client.

        Args:
            message: Message data
            client_id: Target client
        """
        if client_id in self.active_connections:
            websocket = self.active_connections[client_id]
            try:
                if websocket.application_state == WebSocketState.CONNECTED:
                    await websocket.send_json(message)
                else:
                    logger.warning(f"WebSocket not connected for client {client_id}")
                    self._queue_message(client_id, message)
            except Exception as e:
                logger.error(f"Error sending to {client_id}: {e}")
                self._queue_message(client_id, message)
        else:
            # Queue for offline client
            self._queue_message(client_id, message)

    async def broadcast_to_room(self, message: dict, room_id: str):
        """Broadcast message to all clients in a room.

        Args:
            message: Message data
            room_id: Target room
        """
        if room_id not in self.rooms:
            return

        message["room_id"] = room_id
        message["timestamp"] = datetime.utcnow().isoformat()

        disconnected = []
        for client_id in self.rooms[room_id]:
            if client_id in self.active_connections:
                websocket = self.active_connections[client_id]
                try:
                    if websocket.application_state == WebSocketState.CONNECTED:
                        await websocket.send_json(message)
                    else:
                        disconnected.append(client_id)
                except Exception as e:
                    logger.error(f"Error broadcasting to {client_id}: {e}")
                    disconnected.append(client_id)
            else:
                disconnected.append(client_id)

        # Cleanup disconnected clients
        for client_id in disconnected:
            self.disconnect(client_id)

    async def broadcast_all(self, message: dict):
        """Broadcast message to all connected clients.

        Args:
            message: Message data
        """
        message["timestamp"] = datetime.utcnow().isoformat()

        disconnected = []
        for client_id, websocket in self.active_connections.items():
            try:
                if websocket.application_state == WebSocketState.CONNECTED:
                    await websocket.send_json(message)
                else:
                    disconnected.append(client_id)
            except Exception as e:
                logger.error(f"Error broadcasting to {client_id}: {e}")
                disconnected.append(client_id)

        # Cleanup disconnected clients
        for client_id in disconnected:
            self.disconnect(client_id)

    def _queue_message(self, client_id: str, message: dict):
        """Queue message for offline client.

        Args:
            client_id: Client identifier
            message: Message to queue
        """
        queue = self.message_queue[client_id]
        queue.append(message)

        # Limit queue size
        if len(queue) > self.max_queue_size:
            queue.pop(0)  # Remove oldest message

    def get_stats(self) -> dict:
        """Get connection statistics.

        Returns:
            dict: Connection stats
        """
        return {
            "active_connections": len(self.active_connections),
            "total_rooms": len(self.rooms),
            "rooms": {
                room_id: len(clients)
                for room_id, clients in self.rooms.items()
            },
            "queued_messages": sum(len(q) for q in self.message_queue.values())
        }


# Global connection manager
manager = ConnectionManager()


def get_connection_manager() -> ConnectionManager:
    """Get global connection manager instance.

    Returns:
        ConnectionManager: Global manager
    """
    return manager


class SimulationBroadcaster:
    """Helper class for broadcasting simulation updates."""

    def __init__(self, manager: ConnectionManager):
        self.manager = manager

    async def broadcast_simulation_progress(
        self,
        simulation_id: int,
        current_step: int,
        total_steps: int,
        metrics: dict
    ):
        """Broadcast simulation progress update.

        Args:
            simulation_id: Simulation ID
            current_step: Current step number
            total_steps: Total steps
            metrics: Current metrics
        """
        room_id = f"simulation:{simulation_id}"
        message = {
            "type": "simulation_progress",
            "simulation_id": simulation_id,
            "current_step": current_step,
            "total_steps": total_steps,
            "progress": int((current_step / total_steps) * 100),
            "metrics": metrics
        }
        await self.manager.broadcast_to_room(message, room_id)

    async def broadcast_simulation_complete(
        self,
        simulation_id: int,
        results: dict
    ):
        """Broadcast simulation completion.

        Args:
            simulation_id: Simulation ID
            results: Final results
        """
        room_id = f"simulation:{simulation_id}"
        message = {
            "type": "simulation_complete",
            "simulation_id": simulation_id,
            "results": results
        }
        await self.manager.broadcast_to_room(message, room_id)

    async def broadcast_simulation_error(
        self,
        simulation_id: int,
        error: str
    ):
        """Broadcast simulation error.

        Args:
            simulation_id: Simulation ID
            error: Error message
        """
        room_id = f"simulation:{simulation_id}"
        message = {
            "type": "simulation_error",
            "simulation_id": simulation_id,
            "error": error
        }
        await self.manager.broadcast_to_room(message, room_id)

    async def broadcast_agent_update(
        self,
        simulation_id: int,
        agent_id: str,
        status: dict
    ):
        """Broadcast agent status update.

        Args:
            simulation_id: Simulation ID
            agent_id: Agent identifier
            status: Agent status data
        """
        room_id = f"simulation:{simulation_id}"
        message = {
            "type": "agent_update",
            "simulation_id": simulation_id,
            "agent_id": agent_id,
            "status": status
        }
        await self.manager.broadcast_to_room(message, room_id)

    async def broadcast_metrics_update(
        self,
        simulation_id: int,
        metrics: dict
    ):
        """Broadcast live metrics update.

        Args:
            simulation_id: Simulation ID
            metrics: Metrics data
        """
        room_id = f"simulation:{simulation_id}"
        message = {
            "type": "metrics_update",
            "simulation_id": simulation_id,
            "metrics": metrics
        }
        await self.manager.broadcast_to_room(message, room_id)


def get_broadcaster() -> SimulationBroadcaster:
    """Get simulation broadcaster instance.

    Returns:
        SimulationBroadcaster: Broadcaster instance
    """
    return SimulationBroadcaster(get_connection_manager())


async def handle_websocket_message(data: dict, client_id: str):
    """Handle incoming WebSocket message from client.

    Args:
        data: Message data
        client_id: Client identifier
    """
    message_type = data.get("type")
    manager = get_connection_manager()

    if message_type == "join_room":
        room_id = data.get("room_id")
        if room_id:
            await manager.join_room(client_id, room_id)

    elif message_type == "leave_room":
        room_id = data.get("room_id")
        if room_id:
            await manager.leave_room(client_id, room_id)

    elif message_type == "subscribe_simulation":
        simulation_id = data.get("simulation_id")
        if simulation_id:
            await manager.join_room(client_id, f"simulation:{simulation_id}")

    elif message_type == "ping":
        await manager.send_personal_message({
            "type": "pong",
            "timestamp": datetime.utcnow().isoformat()
        }, client_id)

    else:
        logger.warning(f"Unknown message type: {message_type}")
        await manager.send_personal_message({
            "type": "error",
            "error": f"Unknown message type: {message_type}"
        }, client_id)
