"""
Agent-to-Agent (A2A) Protocol - Structured message passing between agents
Implements a lightweight JSON-based protocol for inter-agent communication
"""
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, asdict, field
from datetime import datetime
from enum import Enum
import json


class MessageType(Enum):
    """Types of messages in the A2A protocol"""
    REQUEST = "request"
    RESPONSE = "response"
    ERROR = "error"
    STATUS = "status"
    NOTIFICATION = "notification"


class MessageStatus(Enum):
    """Status codes for A2A messages"""
    SUCCESS = "success"
    PENDING = "pending"
    FAILED = "failed"
    IN_PROGRESS = "in_progress"


@dataclass
class A2AMessage:
    """Base message structure for agent-to-agent communication"""
    message_id: str
    message_type: MessageType
    sender: str
    recipient: str
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    request_id: Optional[str] = None
    correlation_id: Optional[str] = None  # Links related messages
    payload: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary"""
        data = asdict(self)
        data["message_type"] = self.message_type.value
        return data
    
    def to_json(self) -> str:
        """Convert message to JSON string"""
        return json.dumps(self.to_dict(), default=str)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'A2AMessage':
        """Create message from dictionary"""
        data = data.copy()
        if isinstance(data.get("message_type"), str):
            data["message_type"] = MessageType(data["message_type"])
        return cls(**data)
    
    @classmethod
    def from_json(cls, json_str: str) -> 'A2AMessage':
        """Create message from JSON string"""
        return cls.from_dict(json.loads(json_str))


@dataclass
class A2ARequest(A2AMessage):
    """Request message from one agent to another"""
    action: str = ""
    parameters: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        self.message_type = MessageType.REQUEST
        self.payload = {
            "action": self.action,
            "parameters": self.parameters
        }


@dataclass
class A2AResponse(A2AMessage):
    """Response message from an agent"""
    status: MessageStatus = MessageStatus.SUCCESS
    result: Any = None
    error_message: Optional[str] = None
    
    def __post_init__(self):
        self.message_type = MessageType.RESPONSE
        self.payload = {
            "status": self.status.value if isinstance(self.status, MessageStatus) else self.status,
            "result": self.result,
            "error_message": self.error_message
        }


@dataclass
class A2AError(A2AMessage):
    """Error message"""
    error_code: str = ""
    error_message: str = ""
    error_details: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        self.message_type = MessageType.ERROR
        self.payload = {
            "error_code": self.error_code,
            "error_message": self.error_message,
            "error_details": self.error_details
        }


class A2AProtocolHandler:
    """Handles A2A protocol message routing and validation"""
    
    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self.message_handlers: Dict[str, callable] = {}
    
    def register_handler(self, action: str, handler: callable):
        """Register a handler for a specific action"""
        self.message_handlers[action] = handler
    
    def create_request(self, recipient: str, action: str, parameters: Dict[str, Any],
                      request_id: Optional[str] = None, correlation_id: Optional[str] = None) -> A2ARequest:
        """Create a request message"""
        import uuid
        return A2ARequest(
            message_id=str(uuid.uuid4()),
            message_type=MessageType.REQUEST,
            sender=self.agent_name,
            recipient=recipient,
            request_id=request_id,
            correlation_id=correlation_id,
            action=action,
            parameters=parameters
        )
    
    def create_response(self, request_msg: A2AMessage, result: Any,
                       status: MessageStatus = MessageStatus.SUCCESS) -> A2AResponse:
        """Create a response message for a request"""
        import uuid
        return A2AResponse(
            message_id=str(uuid.uuid4()),
            message_type=MessageType.RESPONSE,
            sender=self.agent_name,
            recipient=request_msg.sender,
            request_id=request_msg.request_id,
            correlation_id=request_msg.correlation_id or request_msg.message_id,
            status=status,
            result=result
        )
    
    def create_error(self, request_msg: A2AMessage, error_code: str,
                    error_message: str, error_details: Optional[Dict] = None) -> A2AError:
        """Create an error message"""
        import uuid
        return A2AError(
            message_id=str(uuid.uuid4()),
            message_type=MessageType.ERROR,
            sender=self.agent_name,
            recipient=request_msg.sender,
            request_id=request_msg.request_id,
            correlation_id=request_msg.correlation_id or request_msg.message_id,
            error_code=error_code,
            error_message=error_message,
            error_details=error_details
        )
    
    def handle_message(self, message: A2AMessage) -> A2AMessage:
        """Handle an incoming message and return response"""
        if message.message_type != MessageType.REQUEST:
            return self.create_error(
                message,
                "INVALID_MESSAGE_TYPE",
                f"Expected REQUEST, got {message.message_type.value}"
            )
        
        # Extract action from payload
        action = message.payload.get("action")
        if not action:
            return self.create_error(message, "NO_ACTION", "Request missing action field")
        
        # Find handler
        handler = self.message_handlers.get(action)
        if not handler:
            return self.create_error(
                message,
                "UNKNOWN_ACTION",
                f"No handler registered for action: {action}"
            )
        
        # Execute handler
        try:
            parameters = message.payload.get("parameters", {})
            result = handler(parameters, message)
            return self.create_response(message, result)
        except Exception as e:
            return self.create_error(
                message,
                "HANDLER_ERROR",
                str(e),
                {"exception_type": type(e).__name__}
            )


# Convenience functions for common A2A patterns

def create_ingest_request(sender: str, source_type: str, source_path: str, **kwargs) -> Dict[str, Any]:
    """Create a standardized ingest request"""
    handler = A2AProtocolHandler(sender)
    msg = handler.create_request(
        recipient="IngestAgent",
        action="ingest",
        parameters={
            "source_type": source_type,
            "source_path": source_path,
            **kwargs
        }
    )
    return msg.to_dict()


def create_categorize_request(sender: str, transactions: List[Dict], **kwargs) -> Dict[str, Any]:
    """Create a standardized categorization request"""
    handler = A2AProtocolHandler(sender)
    msg = handler.create_request(
        recipient="CategorizationAgent",
        action="categorize",
        parameters={
            "transactions": transactions,
            **kwargs
        }
    )
    return msg.to_dict()


def create_forecast_request(sender: str, transactions: List[Dict], horizon: int = 3, **kwargs) -> Dict[str, Any]:
    """Create a standardized forecast request"""
    handler = A2AProtocolHandler(sender)
    msg = handler.create_request(
        recipient="ForecastAgent",
        action="forecast",
        parameters={
            "transactions": transactions,
            "horizon_months": horizon,
            **kwargs
        }
    )
    return msg.to_dict()

