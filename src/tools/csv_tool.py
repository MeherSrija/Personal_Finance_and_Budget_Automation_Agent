"""
CSV Ingestion Tool
"""
import pandas as pd
from pathlib import Path
from typing import Dict, Any
from tools.base import Tool, ToolMetadata, ToolCategory


class CSVIngestionTool(Tool):
    """Tool for ingesting CSV transaction files"""
    
    def get_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="csv_ingestion",
            description="Ingest transactions from CSV files with various formats",
            category=ToolCategory.INGESTION,
            parameters_schema={
                "required": ["file_path"],
                "properties": {
                    "file_path": {"type": "string", "description": "Path to CSV file"},
                    "date_column": {"type": "string", "default": "date"},
                    "description_column": {"type": "string", "default": "description"},
                    "amount_column": {"type": "string", "default": "amount"},
                    "date_format": {"type": "string", "default": None}
                }
            }
        )
    
    def execute(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Read and normalize CSV transaction data
        
        Returns:
            {
                "success": bool,
                "result": {
                    "transactions": List[Dict],
                    "count": int,
                    "columns": List[str]
                }
            }
        """
        file_path = parameters["file_path"]
        date_col = parameters.get("date_column", "date")
        desc_col = parameters.get("description_column", "description")
        amount_col = parameters.get("amount_column", "amount")
        date_format = parameters.get("date_format")
        
        self.logger.info(f"Reading CSV from {file_path}")
        
        # Read CSV
        df = pd.read_csv(file_path)
        original_columns = df.columns.tolist()
        
        # Normalize column names (handle various formats)
        df.columns = df.columns.str.lower().str.strip()
        
        # Try to map columns
        column_mapping = {}
        for col in df.columns:
            if any(x in col for x in ["date", "time", "transaction_date"]):
                column_mapping[col] = "date"
            elif any(x in col for x in ["desc", "memo", "transaction", "merchant", "payee"]):
                column_mapping[col] = "description"
            elif any(x in col for x in ["amount", "value", "total", "debit", "credit"]):
                column_mapping[col] = "amount"
            elif any(x in col for x in ["category", "type"]):
                column_mapping[col] = "category"
        
        # Rename columns
        df = df.rename(columns=column_mapping)
        
        # Ensure required columns exist
        if "date" not in df.columns or "amount" not in df.columns:
            # Try the user-specified columns
            if date_col in df.columns and amount_col in df.columns:
                df = df.rename(columns={date_col: "date", amount_col: "amount"})
                if desc_col in df.columns:
                    df = df.rename(columns={desc_col: "description"})
        
        if "date" not in df.columns:
            return {
                "success": False,
                "error": f"Could not find date column. Available: {df.columns.tolist()}"
            }
        
        if "amount" not in df.columns:
            return {
                "success": False,
                "error": f"Could not find amount column. Available: {df.columns.tolist()}"
            }
        
        # Add description if missing
        if "description" not in df.columns:
            df["description"] = "Unknown"
        
        # Parse dates
        try:
            if date_format:
                df["date"] = pd.to_datetime(df["date"], format=date_format)
            else:
                df["date"] = pd.to_datetime(df["date"], infer_datetime_format=True)
        except Exception as e:
            return {
                "success": False,
                "error": f"Date parsing failed: {e}"
            }
        
        # Normalize amounts
        df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
        
        # Remove rows with invalid data
        before_count = len(df)
        df = df.dropna(subset=["date", "amount"])
        after_count = len(df)
        
        if before_count > after_count:
            self.logger.warning(f"Dropped {before_count - after_count} rows with invalid data")
        
        # Sort by date
        df = df.sort_values("date").reset_index(drop=True)
        
        # Add ID if not present
        if "id" not in df.columns:
            df["id"] = range(1, len(df) + 1)
        
        # Convert to dict
        transactions = df.to_dict(orient="records")
        
        self.logger.info(f"Successfully ingested {len(transactions)} transactions")
        
        return {
            "success": True,
            "result": {
                "transactions": transactions,
                "count": len(transactions),
                "columns": df.columns.tolist(),
                "date_range": {
                    "start": df["date"].min().isoformat() if len(df) > 0 else None,
                    "end": df["date"].max().isoformat() if len(df) > 0 else None
                }
            }
        }

