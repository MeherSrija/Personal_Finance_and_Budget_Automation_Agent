import json
import os
import uuid
import time
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum
from config import Config


class TaskStatus(Enum):
    """Status of long-running tasks"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class InMemorySessionService:
    """Enhanced session service with long-running operation support"""
    
    def __init__(self):
        self.sessions = {}  # session_id -> metadata
        self.tasks = {}  # task_id -> task info

    def create_session(self, metadata: Optional[Dict] = None) -> str:
        """Create a new session with optional metadata"""
        sid = str(uuid.uuid4())
        self.sessions[sid] = {
            "id": sid,
            "created": time.time(),
            "updated": time.time(),
            "actions": [],
            "metadata": metadata or {}
        }
        return sid

    def append_action(self, sid_or_tag: str, action: Dict[str, Any]):
        """Append action to session or global log"""
        if sid_or_tag in self.sessions:
            self.sessions[sid_or_tag]["actions"].append({
                **action,
                "timestamp": time.time()
            })
            self.sessions[sid_or_tag]["updated"] = time.time()
        else:
            # simple append to a global log under key 'global'
            self.sessions.setdefault("global", {"actions": []})
            self.sessions["global"]["actions"].append({
                "tag": sid_or_tag,
                "timestamp": time.time(),
                **action
            })
    
    def get_session(self, session_id: str) -> Optional[Dict]:
        """Get session data"""
        return self.sessions.get(session_id)
    
    def create_task(self, name: str, session_id: Optional[str] = None) -> str:
        """Create a long-running task"""
        task_id = str(uuid.uuid4())
        self.tasks[task_id] = {
            "id": task_id,
            "name": name,
            "session_id": session_id,
            "status": TaskStatus.PENDING,
            "created": time.time(),
            "updated": time.time(),
            "progress": 0.0,
            "result": None,
            "error": None
        }
        return task_id
    
    def update_task(self, task_id: str, status: TaskStatus = None, 
                   progress: float = None, result: Any = None, error: str = None):
        """Update task status"""
        if task_id not in self.tasks:
            return
        
        task = self.tasks[task_id]
        if status:
            task["status"] = status
        if progress is not None:
            task["progress"] = progress
        if result is not None:
            task["result"] = result
        if error is not None:
            task["error"] = error
        task["updated"] = time.time()
    
    def get_task(self, task_id: str) -> Optional[Dict]:
        """Get task info"""
        task = self.tasks.get(task_id)
        if task:
            # Convert enum to string for serialization
            task_copy = task.copy()
            if isinstance(task_copy.get("status"), TaskStatus):
                task_copy["status"] = task_copy["status"].value
            return task_copy
        return None


class MemoryBank:
    """Enhanced memory bank with categorization feedback and user preferences"""
    
    def __init__(self, path: str = None):
        if path is None:
            path = str(Config.MEMORY_STORE_PATH)
        self.path = path
        self._load()

    def _load(self):
        if os.path.exists(self.path):
            with open(self.path, "r", encoding="utf-8") as f:
                self.data = json.load(f)
        else:
            self.data = {
                "transactions": [],
                "categorization_feedback": [],
                "user_preferences": {},
                "category_rules": []
            }

    def add_transactions(self, txns: List[Dict]):
        """Add transactions to memory"""
        self.data["transactions"].extend(txns)
        self._save()
    
    def get_transactions(self, limit: Optional[int] = None) -> List[Dict]:
        """Get transactions, optionally limited"""
        txns = self.data.get("transactions", [])
        if limit:
            return txns[-limit:]
        return txns
    
    def add_categorization_feedback(self, transaction_id: str, 
                                    original_category: str, 
                                    corrected_category: str,
                                    description: str):
        """Store user feedback on categorization"""
        feedback = {
            "transaction_id": transaction_id,
            "original_category": original_category,
            "corrected_category": corrected_category,
            "description": description,
            "timestamp": datetime.now().isoformat()
        }
        self.data.setdefault("categorization_feedback", []).append(feedback)
        self._save()
    
    def get_categorization_feedback(self) -> List[Dict]:
        """Get all categorization feedback"""
        return self.data.get("categorization_feedback", [])
    
    def add_category_rule(self, pattern: str, category: str, rule_type: str = "keyword"):
        """Add a categorization rule"""
        rule = {
            "pattern": pattern,
            "category": category,
            "type": rule_type,
            "created": datetime.now().isoformat()
        }
        self.data.setdefault("category_rules", []).append(rule)
        self._save()
    
    def get_category_rules(self) -> List[Dict]:
        """Get all category rules"""
        return self.data.get("category_rules", [])
    
    def set_preference(self, key: str, value: Any):
        """Set a user preference"""
        self.data.setdefault("user_preferences", {})[key] = value
        self._save()
    
    def get_preference(self, key: str, default: Any = None) -> Any:
        """Get a user preference"""
        return self.data.get("user_preferences", {}).get(key, default)

    def _save(self):
        """Save memory to disk"""
        # Ensure directory exists
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, default=str, indent=2)
