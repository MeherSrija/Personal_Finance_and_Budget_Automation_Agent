import pandas as pd
import logging
from memory import InMemorySessionService, MemoryBank
from observability import ObservableAgent, RequestContext
from protocols.a2a import A2AProtocolHandler, A2AMessage, MessageStatus
from tools.base import get_tool_registry
from tools.csv_tool import CSVIngestionTool
from typing import Dict, Any, List, Optional

logger = logging.getLogger("pf_agent.ingest")

def read_csv_transactions(path: str) -> pd.DataFrame:
    """Legacy function - now uses CSV tool"""
    logger.info(f"[tool] read_csv_transactions {path}")
    tool = CSVIngestionTool()
    result = tool.execute({"file_path": path})
    if result["success"]:
        return pd.DataFrame(result["result"]["transactions"])
    else:
        raise ValueError(result.get("error", "CSV ingestion failed"))


class IngestAgent(ObservableAgent):
    """
    Ingestion Agent - handles multi-source transaction ingestion
    Supports CSV, OCR receipts, email parsing, and manual entry
    """
    
    def __init__(self, session_service: InMemorySessionService, memory_bank: MemoryBank):
        super().__init__("IngestAgent", session_service, memory_bank)
        self.a2a_handler = A2AProtocolHandler("IngestAgent")
        self.tool_registry = get_tool_registry()
        
        # Register CSV tool
        self.tool_registry.register(CSVIngestionTool())
        
        # Register A2A handlers
        self.a2a_handler.register_handler("ingest", self._handle_ingest_request)
        self.a2a_handler.register_handler("ingest_csv", self._handle_ingest_csv)
    
    def handle_a2a_message(self, message: A2AMessage, request_ctx: Optional[RequestContext] = None) -> A2AMessage:
        """Handle incoming A2A messages"""
        with self.track_operation("handle_a2a_message", request_ctx):
            return self.a2a_handler.handle_message(message)
    
    def _handle_ingest_request(self, parameters: Dict[str, Any], message: A2AMessage) -> Dict[str, Any]:
        """Handle generic ingest request via A2A"""
        source_type = parameters.get("source_type", "csv")
        source_path = parameters.get("source_path")
        
        if source_type == "csv":
            df = self.ingest_csv(source_path)
            return {
                "count": len(df),
                "columns": df.columns.tolist(),
                "source": source_path
            }
        else:
            raise ValueError(f"Unsupported source type: {source_type}")
    
    def _handle_ingest_csv(self, parameters: Dict[str, Any], message: A2AMessage) -> Dict[str, Any]:
        """Handle CSV-specific ingest request"""
        csv_path = parameters.get("file_path") or parameters.get("csv_path")
        df = self.ingest_csv(csv_path)
        return {
            "count": len(df),
            "transactions": df.to_dict(orient="records")
        }
    
    def ingest_csv(self, csv_path: str, request_ctx: Optional[RequestContext] = None) -> pd.DataFrame:
        """Ingest transactions from CSV file"""
        with self.track_operation("ingest_csv", request_ctx):
            self.log("info", f"Ingesting CSV: {csv_path}", request_ctx)
            
            # Use CSV tool
            result = self.tool_registry.execute_tool("csv_ingestion", {"file_path": csv_path})
            
            if not result["success"]:
                error_msg = result.get("error", "Unknown error")
                self.log("error", f"CSV ingestion failed: {error_msg}", request_ctx)
                raise ValueError(error_msg)
            
            transactions = result["result"]["transactions"]
            df = pd.DataFrame(transactions)
            
            # Store to memory
            self.memory_bank.add_transactions(transactions)
            self.session_service.append_action("global", {
                "agent": "IngestAgent",
                "action": "ingest_csv",
                "csv": csv_path,
                "n_rows": len(df)
            })
            
            if self.metrics:
                self.metrics.increment("transactions_ingested", len(df))
                self.metrics.record_value("csv_file_size", len(transactions))
            
            self.log("info", f"Successfully ingested {len(df)} transactions", request_ctx)
            return df
    
    def ingest_multiple_sources(self, sources: List[Dict[str, str]], 
                                request_ctx: Optional[RequestContext] = None) -> pd.DataFrame:
        """
        Ingest from multiple sources and combine
        
        Args:
            sources: List of dicts with 'type' and 'path' keys
        
        Returns:
            Combined DataFrame of all transactions
        """
        with self.track_operation("ingest_multiple_sources", request_ctx):
            all_transactions = []
            
            for source in sources:
                source_type = source.get("type", "csv")
                source_path = source["path"]
                
                try:
                    if source_type == "csv":
                        df = self.ingest_csv(source_path, request_ctx)
                        all_transactions.extend(df.to_dict(orient="records"))
                    else:
                        self.log("warning", f"Unsupported source type: {source_type}", request_ctx)
                except Exception as e:
                    self.log("error", f"Failed to ingest {source_path}: {e}", request_ctx)
            
            if not all_transactions:
                return pd.DataFrame()
            
            # Combine and deduplicate
            combined_df = pd.DataFrame(all_transactions)
            combined_df = self._deduplicate_transactions(combined_df)
            
            self.log("info", f"Combined {len(combined_df)} transactions from {len(sources)} sources", 
                    request_ctx)
            return combined_df
    
    def _deduplicate_transactions(self, df: pd.DataFrame) -> pd.DataFrame:
        """Remove duplicate transactions"""
        if len(df) == 0:
            return df
        
        # Try to deduplicate based on date, description, and amount
        if all(col in df.columns for col in ['date', 'description', 'amount']):
            before_count = len(df)
            df = df.drop_duplicates(subset=['date', 'description', 'amount'], keep='first')
            after_count = len(df)
            
            if before_count > after_count:
                logger.info(f"Removed {before_count - after_count} duplicate transactions")
        
        return df
