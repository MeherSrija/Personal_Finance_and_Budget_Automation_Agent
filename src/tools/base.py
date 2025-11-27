"""
MCP-like Tool Base Classes and Registry
Provides a standardized interface for tools that agents can use
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum
import logging


class ToolCategory(Enum):
    """Categories of tools"""
    INGESTION = "ingestion"
    ANALYSIS = "analysis"
    TRANSFORMATION = "transformation"
    OUTPUT = "output"
    COMMUNICATION = "communication"


@dataclass
class ToolMetadata:
    """Metadata about a tool"""
    name: str
    description: str
    category: ToolCategory
    version: str = "1.0.0"
    parameters_schema: Optional[Dict[str, Any]] = None
    requires_credentials: bool = False


class Tool(ABC):
    """Base class for all tools"""
    
    def __init__(self):
        self.logger = logging.getLogger(f"pf_agent.tools.{self.get_metadata().name}")
    
    @abstractmethod
    def get_metadata(self) -> ToolMetadata:
        """Return tool metadata"""
        pass
    
    @abstractmethod
    def execute(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the tool with given parameters
        
        Args:
            parameters: Dictionary of parameters for the tool
            
        Returns:
            Dictionary with:
                - success: bool
                - result: Any (tool-specific result)
                - error: Optional[str] (error message if failed)
        """
        pass
    
    def validate_parameters(self, parameters: Dict[str, Any]) -> tuple[bool, Optional[str]]:
        """
        Validate parameters against the schema
        
        Returns:
            (is_valid, error_message)
        """
        schema = self.get_metadata().parameters_schema
        if not schema:
            return True, None
        
        # Basic validation - check required fields
        required = schema.get("required", [])
        for field in required:
            if field not in parameters:
                return False, f"Missing required parameter: {field}"
        
        return True, None
    
    def safe_execute(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute with validation and error handling"""
        # Validate parameters
        is_valid, error = self.validate_parameters(parameters)
        if not is_valid:
            return {
                "success": False,
                "result": None,
                "error": f"Parameter validation failed: {error}"
            }
        
        # Execute
        try:
            result = self.execute(parameters)
            if "success" not in result:
                result["success"] = True
            return result
        except Exception as e:
            self.logger.error(f"Tool execution failed: {e}", exc_info=True)
            return {
                "success": False,
                "result": None,
                "error": f"{type(e).__name__}: {str(e)}"
            }


class ToolRegistry:
    """Registry for managing available tools"""
    
    def __init__(self):
        self.tools: Dict[str, Tool] = {}
        self.logger = logging.getLogger("pf_agent.tools.registry")
    
    def register(self, tool: Tool):
        """Register a tool"""
        metadata = tool.get_metadata()
        self.tools[metadata.name] = tool
        self.logger.info(f"Registered tool: {metadata.name} ({metadata.category.value})")
    
    def get(self, tool_name: str) -> Optional[Tool]:
        """Get a tool by name"""
        return self.tools.get(tool_name)
    
    def list_tools(self, category: Optional[ToolCategory] = None) -> List[ToolMetadata]:
        """List all available tools, optionally filtered by category"""
        result = []
        for tool in self.tools.values():
            metadata = tool.get_metadata()
            if category is None or metadata.category == category:
                result.append(metadata)
        return result
    
    def execute_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a tool by name"""
        tool = self.get(tool_name)
        if not tool:
            return {
                "success": False,
                "result": None,
                "error": f"Tool not found: {tool_name}"
            }
        
        return tool.safe_execute(parameters)


# Global tool registry
_global_registry = ToolRegistry()


def get_tool_registry() -> ToolRegistry:
    """Get the global tool registry"""
    return _global_registry


def register_tool(tool: Tool):
    """Register a tool in the global registry"""
    _global_registry.register(tool)

