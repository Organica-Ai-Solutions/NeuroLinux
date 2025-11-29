"""
NeuroHub - Messaging Service
Handles real-time messaging and notifications
"""

import asyncio
from typing import Dict, Set, Optional, Any
import logging
import json
from datetime import datetime

logger = logging.getLogger(__name__)


class ConnectionManager:
    """WebSocket connection manager"""
    
    def __init__(self):
        self.active_connections: Dict[str, Set[Any]] = {}
        self.user_connections: Dict[str, str] = {}
    
    async def connect(self, websocket: Any, client_id: str, user_id: Optional[str] = None):
        """Connect a new WebSocket client"""
        await websocket.accept()
        
        if client_id not in self.active_connections:
            self.active_connections[client_id] = set()
        
        self.active_connections[client_id].add(websocket)
        
        if user_id:
            self.user_connections[client_id] = user_id
        
        logger.info(f"Client {client_id} connected")
    
    def disconnect(self, websocket: Any, client_id: str):
        """Disconnect a WebSocket client"""
        if client_id in self.active_connections:
            self.active_connections[client_id].discard(websocket)
            if not self.active_connections[client_id]:
                del self.active_connections[client_id]
        
        if client_id in self.user_connections:
            del self.user_connections[client_id]
        
        logger.info(f"Client {client_id} disconnected")
    
    async def send_personal_message(self, message: str, websocket: Any):
        """Send a message to a specific WebSocket"""
        await websocket.send_text(message)
    
    async def broadcast(self, message: dict, exclude: Optional[Set[Any]] = None):
        """Broadcast a message to all connected clients"""
        message_str = json.dumps(message)
        
        for connections in self.active_connections.values():
            for connection in connections:
                if exclude and connection in exclude:
                    continue
                try:
                    await connection.send_text(message_str)
                except Exception as e:
                    logger.error(f"Error broadcasting message: {e}")
    
    async def send_to_client(self, client_id: str, message: dict):
        """Send a message to a specific client"""
        if client_id in self.active_connections:
            message_str = json.dumps(message)
            for connection in self.active_connections[client_id]:
                try:
                    await connection.send_text(message_str)
                except Exception as e:
                    logger.error(f"Error sending message to client: {e}")


class NotificationService:
    """Notification service"""
    
    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager
    
    async def send_notification(
        self,
        title: str,
        message: str,
        severity: str = "info",
        target_client: Optional[str] = None
    ):
        """Send a notification"""
        notification = {
            "type": "notification",
            "timestamp": datetime.utcnow().isoformat(),
            "title": title,
            "message": message,
            "severity": severity
        }
        
        if target_client:
            await self.connection_manager.send_to_client(target_client, notification)
        else:
            await self.connection_manager.broadcast(notification)
        
        logger.info(f"Sent notification: {title}")
    
    async def send_device_update(self, device_id: str, status: dict):
        """Send device status update"""
        update = {
            "type": "device_update",
            "timestamp": datetime.utcnow().isoformat(),
            "device_id": device_id,
            "status": status
        }
        
        await self.connection_manager.broadcast(update)
        logger.info(f"Sent device update for: {device_id}")
    
    async def send_alert(self, alert: dict):
        """Send system alert"""
        alert_message = {
            "type": "alert",
            "timestamp": datetime.utcnow().isoformat(),
            **alert
        }
        
        await self.connection_manager.broadcast(alert_message)
        logger.info(f"Sent alert: {alert.get('title', 'Unknown')}")
