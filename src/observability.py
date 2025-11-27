"""
Observability infrastructure: structured logging, metrics, and request tracing
"""
import logging
import time
import uuid
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field, asdict
from datetime import datetime
import json
from pathlib import Path
from config import Config

# Configure structured logging
class StructuredFormatter(logging.Formatter):
    """JSON-formatted log output for better observability"""
    
    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        
        # Add request_id if present
        if hasattr(record, "request_id"):
            log_data["request_id"] = record.request_id
        
        # Add agent info if present
        if hasattr(record, "agent"):
            log_data["agent"] = record.agent
        
        # Add action info if present
        if hasattr(record, "action"):
            log_data["action"] = record.action
        
        # Add extra fields
        if hasattr(record, "extra_data"):
            log_data["data"] = record.extra_data
        
        return json.dumps(log_data)


def setup_logging(level: str = None):
    """Setup structured logging for the application"""
    if level is None:
        level = Config.LOG_LEVEL
    
    # Create logs directory
    logs_dir = Config.BASE_DIR / "logs"
    logs_dir.mkdir(exist_ok=True)
    
    # Root logger
    logger = logging.getLogger("pf_agent")
    logger.setLevel(getattr(logging, level.upper()))
    
    # Console handler (human readable)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_format = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    console_handler.setFormatter(console_format)
    
    # File handler (structured JSON)
    file_handler = logging.FileHandler(logs_dir / "pf_agent.log")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(StructuredFormatter())
    
    # Clear existing handlers and add new ones
    logger.handlers.clear()
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    
    return logger


@dataclass
class RequestContext:
    """Context object that tracks a request through the system"""
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    start_time: float = field(default_factory=time.time)
    agent_trail: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def elapsed(self) -> float:
        """Get elapsed time in seconds"""
        return time.time() - self.start_time
    
    def add_agent(self, agent_name: str):
        """Track agent in the execution trail"""
        self.agent_trail.append(agent_name)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "request_id": self.request_id,
            "elapsed_seconds": self.elapsed(),
            "agent_trail": self.agent_trail,
            "metadata": self.metadata
        }


class MetricsCollector:
    """Collect and track metrics for agents and operations"""
    
    def __init__(self):
        self.metrics: Dict[str, List[float]] = {}
        self.counters: Dict[str, int] = {}
        self.timings: Dict[str, List[float]] = {}
        
    def increment(self, metric_name: str, value: int = 1):
        """Increment a counter metric"""
        self.counters[metric_name] = self.counters.get(metric_name, 0) + value
    
    def record_value(self, metric_name: str, value: float):
        """Record a metric value"""
        if metric_name not in self.metrics:
            self.metrics[metric_name] = []
        self.metrics[metric_name].append(value)
    
    def record_timing(self, operation_name: str, duration: float):
        """Record operation timing"""
        if operation_name not in self.timings:
            self.timings[operation_name] = []
        self.timings[operation_name].append(duration)
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary of all metrics"""
        import statistics
        
        summary = {
            "counters": self.counters.copy(),
            "metrics": {},
            "timings": {}
        }
        
        for name, values in self.metrics.items():
            if values:
                summary["metrics"][name] = {
                    "count": len(values),
                    "mean": statistics.mean(values),
                    "min": min(values),
                    "max": max(values),
                    "sum": sum(values)
                }
        
        for name, values in self.timings.items():
            if values:
                summary["timings"][name] = {
                    "count": len(values),
                    "mean_ms": statistics.mean(values) * 1000,
                    "min_ms": min(values) * 1000,
                    "max_ms": max(values) * 1000,
                    "p95_ms": statistics.quantiles(values, n=20)[18] * 1000 if len(values) > 1 else values[0] * 1000
                }
        
        return summary
    
    def save_to_file(self, filepath: Path):
        """Save metrics to JSON file"""
        with open(filepath, "w") as f:
            json.dump(self.get_summary(), f, indent=2)


class ObservableAgent:
    """Base class for agents with observability built-in"""
    
    def __init__(self, name: str, session_service=None, memory_bank=None):
        self.name = name
        self.session_service = session_service
        self.memory_bank = memory_bank
        self.logger = logging.getLogger(f"pf_agent.{name}")
        self.metrics = MetricsCollector() if Config.ENABLE_METRICS else None
    
    def log(self, level: str, message: str, request_ctx: Optional[RequestContext] = None, **kwargs):
        """Log with request context"""
        extra = {}
        if request_ctx:
            extra["request_id"] = request_ctx.request_id
        extra["agent"] = self.name
        if kwargs:
            extra["extra_data"] = kwargs
        
        log_method = getattr(self.logger, level.lower())
        log_method(message, extra=extra)
    
    def track_operation(self, operation_name: str, request_ctx: Optional[RequestContext] = None):
        """Context manager to track operation timing"""
        return OperationTracker(self, operation_name, request_ctx)


class OperationTracker:
    """Context manager for tracking operation duration"""
    
    def __init__(self, agent: ObservableAgent, operation_name: str, request_ctx: Optional[RequestContext] = None):
        self.agent = agent
        self.operation_name = operation_name
        self.request_ctx = request_ctx
        self.start_time = None
    
    def __enter__(self):
        self.start_time = time.time()
        self.agent.log("debug", f"Starting {self.operation_name}", self.request_ctx)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        duration = time.time() - self.start_time
        
        if exc_type is None:
            self.agent.log("debug", f"Completed {self.operation_name}", self.request_ctx, duration=duration)
            if self.agent.metrics:
                self.agent.metrics.record_timing(self.operation_name, duration)
        else:
            self.agent.log("error", f"Failed {self.operation_name}: {exc_val}", self.request_ctx, duration=duration)


# Global metrics collector
_global_metrics = MetricsCollector() if Config.ENABLE_METRICS else None

def get_global_metrics() -> Optional[MetricsCollector]:
    """Get the global metrics collector"""
    return _global_metrics

