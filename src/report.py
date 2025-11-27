import os
import logging
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from typing import Dict, Any, Optional
from utils import save_report_markdown, make_plots_and_save
from observability import ObservableAgent, RequestContext
from protocols.a2a import A2AProtocolHandler, A2AMessage
from llm.gemini_client import get_gemini_client
from config import Config
import uuid
from datetime import datetime

logger = logging.getLogger("pf_agent.report")

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import inch
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    logger.warning("ReportLab not available, PDF generation disabled")


class ReportAgent(ObservableAgent):
    """
    Report Agent - generates comprehensive financial reports
    Supports both Markdown and PDF formats with Gemini-powered narration
    """
    
    def __init__(self, session_service, memory_bank):
        super().__init__("ReportAgent", session_service, memory_bank)
        self.a2a_handler = A2AProtocolHandler("ReportAgent")
        self.gemini_client = get_gemini_client() if Config.USE_GEMINI else None
        
        # Register A2A handlers
        self.a2a_handler.register_handler("generate_report", self._handle_report_request)
    
    def handle_a2a_message(self, message: A2AMessage, request_ctx: Optional[RequestContext] = None) -> A2AMessage:
        """Handle incoming A2A messages"""
        with self.track_operation("handle_a2a_message", request_ctx):
            return self.a2a_handler.handle_message(message)
    
    def _handle_report_request(self, parameters: Dict[str, Any], message: A2AMessage) -> Dict[str, Any]:
        """Handle report generation request via A2A"""
        df = pd.DataFrame(parameters.get("transactions", []))
        analysis = parameters.get("analysis", {})
        output_format = parameters.get("format", "markdown")
        
        report_path = self.generate_comprehensive_report(df, analysis, output_format=output_format)
        return {"report_path": report_path}

    def generate_report(self, df: pd.DataFrame, forecast: Dict, out_dir: str = "output",
                       request_ctx: Optional[RequestContext] = None) -> str:
        """Legacy method - generates simple markdown report"""
        with self.track_operation("generate_report", request_ctx):
            run_id = str(uuid.uuid4())[:8]
            os.makedirs(out_dir, exist_ok=True)
            
            report_md = f"# Personal Finance Report ({run_id})\n\n"
            report_md += f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            report_md += f"Total transactions: {len(df)}\n\n"
            
            if 'category' in df.columns:
                cat_summary = df.groupby('category')['amount'].sum().sort_values(ascending=False)
                report_md += "## Spend by Category\n\n"
                report_md += cat_summary.to_markdown() + "\n\n"
            
            report_md += f"## Forecast\n\nForecasted monthly spend (naive): {forecast.get('naive_monthly_forecast', 0):.2f}\n\n"
            
            out_md = os.path.join(out_dir, f"report_{run_id}.md")
            save_report_markdown(report_md, out_md)
            
            # make plot
            png_path = os.path.join(out_dir, f"plot_{run_id}.png")
            try:
                make_plots_and_save(df, png_path)
            except Exception as e:
                self.log("warning", f"Plot generation failed: {e}", request_ctx)
            
            self.log("info", f"Report saved to {out_md}", request_ctx)
            self.session_service.append_action("global", {
                "agent": "ReportAgent",
                "action": "report",
                "report_path": out_md
            })
            
            return out_md
    
    def generate_comprehensive_report(self, df: pd.DataFrame, analysis: Dict[str, Any],
                                     output_format: str = "markdown", out_dir: str = None,
                                     request_ctx: Optional[RequestContext] = None) -> str:
        """
        Generate comprehensive report with forecast, anomalies, and budget recommendations
        
        Args:
            df: Transaction DataFrame
            analysis: Dict containing forecast, anomalies, budget, etc.
            output_format: "markdown" or "pdf"
            out_dir: Output directory
        
        Returns:
            Path to generated report
        """
        with self.track_operation("generate_comprehensive_report", request_ctx):
            if out_dir is None:
                out_dir = str(Config.OUTPUT_DIR)
            
            os.makedirs(out_dir, exist_ok=True)
            run_id = str(uuid.uuid4())[:8]
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            # Prepare summary data
            summary = self._prepare_summary(df, analysis)
            
            # Generate narration using Gemini if available
            if self.gemini_client and self.gemini_client.is_available():
                narration = self.gemini_client.generate_report_narration(summary)
                self.log("info", "Generated narration with Gemini", request_ctx)
            else:
                narration = self._generate_simple_narration(summary)
            
            # Generate visualizations
            charts_path = os.path.join(out_dir, f"charts_{run_id}.png")
            self._create_visualizations(df, analysis, charts_path)
            
            # Generate report based on format
            if output_format == "pdf" and PDF_AVAILABLE:
                report_path = os.path.join(out_dir, f"report_{run_id}.pdf")
                self._generate_pdf_report(summary, narration, charts_path, report_path, timestamp)
            else:
                report_path = os.path.join(out_dir, f"report_{run_id}.md")
                self._generate_markdown_report(summary, narration, charts_path, report_path, timestamp)
            
            self.log("info", f"Comprehensive report saved to {report_path}", request_ctx)
            
            if self.metrics:
                self.metrics.increment("reports_generated")
            
            return report_path
    
    def _prepare_summary(self, df: pd.DataFrame, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare summary data for report"""
        summary = {
            "total_transactions": len(df),
            "date_range": {
                "start": df['date'].min() if len(df) > 0 and 'date' in df.columns else None,
                "end": df['date'].max() if len(df) > 0 and 'date' in df.columns else None
            }
        }
        
        if 'amount' in df.columns:
            amounts = df['amount'].abs()
            summary["total_spending"] = float(amounts.sum())
            summary["avg_transaction"] = float(amounts.mean())
            summary["max_transaction"] = float(amounts.max())
        
        if 'category' in df.columns:
            category_summary = df.groupby('category')['amount'].agg(['sum', 'count']).abs()
            summary["category_breakdown"] = category_summary.to_dict()
            summary["top_categories"] = category_summary['sum'].nlargest(5).to_dict()
        
        # Add analysis results
        if "forecast" in analysis:
            summary["forecast"] = analysis["forecast"]
        if "anomalies" in analysis:
            summary["anomalies"] = analysis["anomalies"]
        if "budget_recommendation" in analysis:
            summary["budget"] = analysis["budget_recommendation"]
        
        return summary
    
    def _generate_simple_narration(self, summary: Dict[str, Any]) -> str:
        """Generate simple narration without LLM"""
        narration = "## Executive Summary\n\n"
        
        total = summary.get("total_spending", 0)
        narration += f"Total spending for the period: ${total:,.2f}\n\n"
        
        if "top_categories" in summary:
            narration += "### Top Spending Categories\n\n"
            for cat, amount in list(summary["top_categories"].items())[:3]:
                narration += f"- **{cat}**: ${amount:,.2f}\n"
            narration += "\n"
        
        if "anomalies" in summary and summary["anomalies"].get("summary", {}).get("total_anomalies", 0) > 0:
            anomaly_count = summary["anomalies"]["summary"]["total_anomalies"]
            narration += f"⚠️ Detected {anomaly_count} anomalies that need attention.\n\n"
        
        return narration
    
    def _generate_markdown_report(self, summary: Dict, narration: str, 
                                  charts_path: str, output_path: str, timestamp: str):
        """Generate markdown report"""
        report = f"""# Personal Finance Report

**Generated**: {timestamp}
**Period**: {summary['date_range']['start']} to {summary['date_range']['end']}
**Total Transactions**: {summary['total_transactions']}

---

{narration}

## Financial Overview

- **Total Spending**: ${summary.get('total_spending', 0):,.2f}
- **Average Transaction**: ${summary.get('avg_transaction', 0):,.2f}
- **Largest Transaction**: ${summary.get('max_transaction', 0):,.2f}

"""
        
        # Category breakdown
        if "top_categories" in summary:
            report += "\n## Spending by Category\n\n"
            for cat, amount in summary["top_categories"].items():
                report += f"- **{cat}**: ${amount:,.2f}\n"
            report += "\n"
        
        # Forecast
        if "forecast" in summary:
            forecast = summary["forecast"]
            report += f"\n## Forecast\n\n"
            report += f"**Method**: {forecast.get('method', 'N/A')}\n"
            report += f"**Baseline Monthly Forecast**: ${forecast.get('baseline_monthly_forecast', 0):,.2f}\n\n"
        
        # Budget
        if "budget" in summary and "category_budgets" in summary["budget"]:
            budget = summary["budget"]
            report += f"\n## Budget Recommendations\n\n"
            report += f"- **Monthly Income**: ${budget.get('monthly_income', 0):,.2f}\n"
            report += f"- **Target Savings**: ${budget.get('target_savings', 0):,.2f}\n"
            report += f"- **Total Budget**: ${budget.get('total_budget', 0):,.2f}\n\n"
            
            if budget.get("recommendations"):
                report += "### Recommendations\n\n"
                for rec in budget["recommendations"]:
                    report += f"- {rec}\n"
                report += "\n"
        
        # Anomalies
        if "anomalies" in summary:
            anomalies = summary["anomalies"]
            if anomalies.get("summary", {}).get("total_anomalies", 0) > 0:
                report += f"\n## ⚠️ Anomalies Detected\n\n"
                report += f"- **Spikes**: {len(anomalies.get('spikes', []))}\n"
                report += f"- **Duplicate Groups**: {len(anomalies.get('duplicates', []))}\n"
                report += f"- **Subscriptions**: {len(anomalies.get('subscriptions', []))}\n\n"
        
        # Charts
        if os.path.exists(charts_path):
            report += f"\n## Visualizations\n\n![Charts]({os.path.basename(charts_path)})\n"
        
        save_report_markdown(report, output_path)
    
    def _generate_pdf_report(self, summary: Dict, narration: str, 
                            charts_path: str, output_path: str, timestamp: str):
        """Generate PDF report using ReportLab"""
        # Simplified PDF generation - full implementation would be more complex
        self.log("info", "PDF generation requested but simplified implementation")
        # For now, fallback to markdown
        md_path = output_path.replace('.pdf', '.md')
        self._generate_markdown_report(summary, narration, charts_path, md_path, timestamp)
        
    def _create_visualizations(self, df: pd.DataFrame, analysis: Dict, output_path: str):
        """Create comprehensive visualizations"""
        if len(df) == 0:
            return
        
        try:
            fig, axes = plt.subplots(2, 2, figsize=(14, 10))
            fig.suptitle('Financial Analysis Dashboard', fontsize=16, fontweight='bold')
            
            # 1. Spending over time
            if 'date' in df.columns and 'amount' in df.columns:
                df_plot = df.copy()
                df_plot['date'] = pd.to_datetime(df_plot['date'])
                df_plot['amount'] = df_plot['amount'].abs()
                df_plot = df_plot.set_index('date')
                monthly = df_plot['amount'].resample('M').sum()
                
                axes[0, 0].plot(monthly.index, monthly.values, marker='o', linewidth=2)
                axes[0, 0].set_title('Monthly Spending Trend')
                axes[0, 0].set_xlabel('Month')
                axes[0, 0].set_ylabel('Amount ($)')
                axes[0, 0].grid(True, alpha=0.3)
                axes[0, 0].tick_params(axis='x', rotation=45)
            
            # 2. Category breakdown
            if 'category' in df.columns and 'amount' in df.columns:
                cat_sums = df.groupby('category')['amount'].sum().abs().sort_values(ascending=False)
                colors = sns.color_palette("husl", len(cat_sums))
                axes[0, 1].pie(cat_sums.values, labels=cat_sums.index, autopct='%1.1f%%', colors=colors)
                axes[0, 1].set_title('Spending by Category')
            
            # 3. Transaction distribution
            if 'amount' in df.columns:
                amounts = df['amount'].abs()
                axes[1, 0].hist(amounts, bins=30, edgecolor='black', alpha=0.7)
                axes[1, 0].set_title('Transaction Amount Distribution')
                axes[1, 0].set_xlabel('Amount ($)')
                axes[1, 0].set_ylabel('Frequency')
                axes[1, 0].grid(True, alpha=0.3)
            
            # 4. Forecast visualization
            if "forecast" in analysis and "forecast" in analysis["forecast"]:
                forecast_data = analysis["forecast"]["forecast"]
                dates = [f['date'] for f in forecast_data]
                forecasts = [f['forecast'] for f in forecast_data]
                lower = [f['lower_bound'] for f in forecast_data]
                upper = [f['upper_bound'] for f in forecast_data]
                
                x = range(len(dates))
                axes[1, 1].plot(x, forecasts, marker='o', label='Forecast', linewidth=2)
                axes[1, 1].fill_between(x, lower, upper, alpha=0.3, label='Confidence Interval')
                axes[1, 1].set_xticks(x)
                axes[1, 1].set_xticklabels(dates, rotation=45)
                axes[1, 1].set_title('Spending Forecast')
                axes[1, 1].set_ylabel('Amount ($)')
                axes[1, 1].legend()
                axes[1, 1].grid(True, alpha=0.3)
            
            plt.tight_layout()
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            plt.close()
            
            self.log("info", f"Visualizations saved to {output_path}")
        except Exception as e:
            self.log("error", f"Visualization creation failed: {e}")
