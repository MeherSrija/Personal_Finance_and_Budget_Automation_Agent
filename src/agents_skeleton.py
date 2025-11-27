"""
Main entry point for Personal Finance Agent System
Run:
    python src/agents_skeleton.py sample_data/sample_transactions.csv
Output:
    output/report_<runid>.md and output/charts_<runid>.png
"""
import sys
import os
from pathlib import Path
from ingestion import IngestAgent
from categorization import CategorizationAgent
from forecast import ForecastAgent
from report import ReportAgent
from memory import InMemorySessionService, MemoryBank
from observability import setup_logging, RequestContext, get_global_metrics, ObservableAgent
from protocols.a2a import A2AProtocolHandler, create_ingest_request, MessageType
from config import Config
import logging

# Setup logging
setup_logging()
logger = logging.getLogger("pf_agent.coordinator")


class CoordinatorAgent(ObservableAgent):
    """
    Coordinator Agent - Orchestrates all sub-agents using A2A protocol
    Manages the complete pipeline from ingestion to report generation
    """
    
    def __init__(self, session_service, memory_bank):
        super().__init__("CoordinatorAgent", session_service, memory_bank)
        self.a2a_handler = A2AProtocolHandler("CoordinatorAgent")
        
        # Initialize sub-agents
        self.ingest_agent = IngestAgent(session_service, memory_bank)
        self.categorization_agent = CategorizationAgent(session_service, memory_bank)
        self.forecast_agent = ForecastAgent(session_service, memory_bank)
        self.report_agent = ReportAgent(session_service, memory_bank)

    def run_monthly_pipeline(self, csv_path: str, out_dir: str = "output", 
                            monthly_income: float = None) -> str:
        """
        Run complete monthly analysis pipeline
        
        Args:
            csv_path: Path to transaction CSV
            out_dir: Output directory for report
            monthly_income: Optional monthly income for budget recommendations
        
        Returns:
            Path to generated report
        """
        # Create request context for tracking
        request_ctx = RequestContext()
        request_ctx.metadata["csv_path"] = csv_path
        request_ctx.metadata["out_dir"] = out_dir
        
        with self.track_operation("run_monthly_pipeline", request_ctx):
            os.makedirs(out_dir, exist_ok=True)
            
            self.log("info", f"Starting pipeline for {csv_path}", request_ctx)
            
            try:
                # 1. Ingest
                self.log("info", "Step 1/4: Ingesting transactions", request_ctx)
                request_ctx.add_agent("IngestAgent")
                df = self.ingest_agent.ingest_csv(csv_path, request_ctx)
                
                if len(df) == 0:
                    raise ValueError("No transactions found in CSV")
                
                # 2. Categorize
                self.log("info", "Step 2/4: Categorizing transactions", request_ctx)
                request_ctx.add_agent("CategorizationAgent")
                df = self.categorization_agent.categorize(df, request_ctx)
                
                # 3. Forecast & Analyze
                self.log("info", "Step 3/4: Generating forecast and analysis", request_ctx)
                request_ctx.add_agent("ForecastAgent")
                analysis = self.forecast_agent.comprehensive_analysis(df, monthly_income, request_ctx)
                
                # 4. Generate Report
                self.log("info", "Step 4/4: Generating report", request_ctx)
                request_ctx.add_agent("ReportAgent")
                report_format = Config.REPORT_FORMAT
                report_path = self.report_agent.generate_comprehensive_report(
                    df, analysis, output_format=report_format, out_dir=out_dir, request_ctx=request_ctx
                )
                
                # Log completion
                self.log("info", f"Pipeline completed successfully in {request_ctx.elapsed():.2f}s", request_ctx)
                self.log("info", f"Report: {report_path}", request_ctx)
                
                # Save metrics
                global_metrics = get_global_metrics()
                if global_metrics:
                    metrics_path = Path(out_dir) / "metrics.json"
                    global_metrics.save_to_file(metrics_path)
                    self.log("info", f"Metrics saved to {metrics_path}", request_ctx)
                
                return report_path
                
            except Exception as e:
                self.log("error", f"Pipeline failed: {e}", request_ctx, error=str(e))
                raise
    
    def run_simple_pipeline(self, csv_path: str, out_dir: str = "output") -> str:
        """
        Run simple pipeline (backward compatibility with original skeleton)
        """
        request_ctx = RequestContext()
        
        with self.track_operation("run_simple_pipeline", request_ctx):
            os.makedirs(out_dir, exist_ok=True)
            
            self.log("info", f"Starting simple pipeline for {csv_path}", request_ctx)
            
            # Ingest
            df = self.ingest_agent.ingest_csv(csv_path, request_ctx)
            
            # Categorize
            df = self.categorization_agent.categorize(df, request_ctx)
            
            # Simple Forecast
            forecast = self.forecast_agent.simple_forecast(df, request_ctx=request_ctx)
            
            # Simple Report
            report_path = self.report_agent.generate_report(df, forecast, out_dir=out_dir, request_ctx=request_ctx)
            
            self.log("info", f"Simple pipeline completed. Report: {report_path}", request_ctx)
            
            return report_path
    
    def run_with_a2a(self, csv_path: str, out_dir: str = "output") -> str:
        """
        Run pipeline using A2A message passing (demonstration of A2A protocol)
        """
        request_ctx = RequestContext()
        
        with self.track_operation("run_with_a2a", request_ctx):
            self.log("info", "Running pipeline with A2A protocol", request_ctx)
            
            # Create ingest request message
            ingest_msg_dict = create_ingest_request(
                sender="CoordinatorAgent",
                source_type="csv",
                source_path=csv_path,
                request_id=request_ctx.request_id
            )
            
            # Convert dict to A2AMessage
            from protocols.a2a import A2AMessage
            ingest_msg = A2AMessage.from_dict(ingest_msg_dict)
            
            # Send to ingest agent
            response = self.ingest_agent.handle_a2a_message(ingest_msg, request_ctx)
            
            if response.message_type == MessageType.ERROR:
                raise ValueError(f"Ingestion failed: {response.payload}")
            
            self.log("info", "A2A pipeline demonstration completed", request_ctx)
            
            # Continue with normal pipeline
            return self.run_monthly_pipeline(csv_path, out_dir)


def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        print("Usage: python src/agents_skeleton.py <path_to_csv> [monthly_income]")
        print("Example: python src/agents_skeleton.py sample_data_csv 3000")
        sys.exit(1)
    
    csv_path = sys.argv[1]
    monthly_income = float(sys.argv[2]) if len(sys.argv) > 2 else None
    
    # Validate configuration
    config_issues = Config.validate()
    if config_issues:
        logger.warning("Configuration issues detected:")
        for issue in config_issues:
            logger.warning(f"  - {issue}")
    
    # Initialize services
    ss = InMemorySessionService()
    mb = MemoryBank()
    
    # Create coordinator
    coord = CoordinatorAgent(ss, mb)
    
    try:
        # Run pipeline
        logger.info("=" * 60)
        logger.info("Personal Finance Agent - Starting Analysis")
        logger.info("=" * 60)
        
        rpt = coord.run_monthly_pipeline(csv_path, out_dir="output", monthly_income=monthly_income)
        
        logger.info("=" * 60)
        logger.info(f"[OK] Analysis Complete!")
        logger.info(f"[OK] Report: {rpt}")
        logger.info("=" * 60)
        
        print(f"\n[OK] Success! Report generated: {rpt}\n")
        
    except Exception as e:
        logger.error(f"Pipeline failed: {e}", exc_info=True)
        print(f"\n[X] Error: {e}\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
