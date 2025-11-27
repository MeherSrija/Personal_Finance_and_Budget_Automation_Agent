import logging
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional
from observability import ObservableAgent, RequestContext
from protocols.a2a import A2AProtocolHandler, A2AMessage
from anomaly_detection import AnomalyDetector
from budget_recommender import BudgetRecommender
from config import Config

logger = logging.getLogger("pf_agent.forecast")

try:
    from prophet import Prophet
    PROPHET_AVAILABLE = True
except ImportError:
    PROPHET_AVAILABLE = False
    logger.warning("Prophet not available, using simple forecasting")


class ForecastAgent(ObservableAgent):
    """
    Forecast Agent - generates spending forecasts and detects anomalies
    Uses Prophet for time series forecasting when available
    """
    
    def __init__(self, session_service, memory_bank):
        super().__init__("ForecastAgent", session_service, memory_bank)
        self.a2a_handler = A2AProtocolHandler("ForecastAgent")
        self.anomaly_detector = AnomalyDetector(
            spike_threshold_sigma=Config.SPIKE_THRESHOLD_SIGMA,
            duplicate_window_hours=Config.DUPLICATE_TIME_WINDOW_HOURS
        )
        self.budget_recommender = BudgetRecommender(savings_goal=0.20)
        
        # Register A2A handlers
        self.a2a_handler.register_handler("forecast", self._handle_forecast_request)
        self.a2a_handler.register_handler("detect_anomalies", self._handle_anomaly_detection)
    
    def handle_a2a_message(self, message: A2AMessage, request_ctx: Optional[RequestContext] = None) -> A2AMessage:
        """Handle incoming A2A messages"""
        with self.track_operation("handle_a2a_message", request_ctx):
            return self.a2a_handler.handle_message(message)
    
    def _handle_forecast_request(self, parameters: Dict[str, Any], message: A2AMessage) -> Dict[str, Any]:
        """Handle forecast request via A2A"""
        transactions = parameters.get("transactions", [])
        horizon_months = parameters.get("horizon_months", Config.FORECAST_HORIZON_MONTHS)
        
        df = pd.DataFrame(transactions)
        if PROPHET_AVAILABLE:
            forecast = self.prophet_forecast(df, horizon_months)
        else:
            forecast = self.simple_forecast(df, horizon_months)
        
        return forecast
    
    def _handle_anomaly_detection(self, parameters: Dict[str, Any], message: A2AMessage) -> Dict[str, Any]:
        """Handle anomaly detection request via A2A"""
        transactions = parameters.get("transactions", [])
        anomalies = self.anomaly_detector.detect_all_anomalies(transactions)
        return anomalies

    def simple_forecast(self, df: pd.DataFrame, horizon_months: int = 3,
                       request_ctx: Optional[RequestContext] = None) -> Dict[str, Any]:
        """Simple baseline forecast using historical averages"""
        with self.track_operation("simple_forecast", request_ctx):
            df2 = df.copy()
            
            if len(df2) == 0:
                return {"error": "No data for forecasting"}
            
            # Ensure datetime
            df2['date'] = pd.to_datetime(df2['date'])
            df2['amount'] = pd.to_numeric(df2['amount'], errors='coerce').abs()
            df2 = df2.set_index('date')
            
            # Monthly aggregation
            monthly = df2['amount'].resample('M').sum()
            
            if len(monthly) >= 3:
                last_3_months = monthly.iloc[-3:].mean()
            elif len(monthly) > 0:
                last_3_months = monthly.mean()
            else:
                last_3_months = 0.0
            
            # Simple forecast: project last 3 months average
            forecast_values = [last_3_months] * horizon_months
            
            # Calculate confidence interval (using historical std)
            if len(monthly) > 1:
                std = monthly.std()
                lower_bound = [max(0, last_3_months - 1.96 * std)] * horizon_months
                upper_bound = [last_3_months + 1.96 * std] * horizon_months
            else:
                lower_bound = [last_3_months * 0.8] * horizon_months
                upper_bound = [last_3_months * 1.2] * horizon_months
            
            # Generate future dates
            if len(monthly) > 0:
                last_date = monthly.index[-1]
                future_dates = pd.date_range(start=last_date + pd.DateOffset(months=1), 
                                            periods=horizon_months, freq='M')
            else:
                future_dates = pd.date_range(start=pd.Timestamp.now(), periods=horizon_months, freq='M')
            
            result = {
                "method": "simple_average",
                "horizon_months": horizon_months,
                "baseline_monthly_forecast": float(last_3_months),
                "forecast": [
                    {
                        "date": date.strftime("%Y-%m"),
                        "forecast": float(val),
                        "lower_bound": float(lb),
                        "upper_bound": float(ub)
                    }
                    for date, val, lb, ub in zip(future_dates, forecast_values, lower_bound, upper_bound)
                ],
                "historical_monthly_avg": float(monthly.mean()) if len(monthly) > 0 else 0,
                "historical_monthly_std": float(monthly.std()) if len(monthly) > 1 else 0
            }
            
            self.log("info", f"Simple forecast: ${last_3_months:.2f}/month", request_ctx)
            self.session_service.append_action("global", {
                "agent": "ForecastAgent",
                "action": "forecast",
                "method": "simple",
                "forecast": float(last_3_months)
            })
            
            if self.metrics:
                self.metrics.record_value("forecast_amount", last_3_months)
            
            return result
    
    def prophet_forecast(self, df: pd.DataFrame, horizon_months: int = 3,
                        request_ctx: Optional[RequestContext] = None) -> Dict[str, Any]:
        """Advanced forecast using Prophet (if available)"""
        if not PROPHET_AVAILABLE:
            return self.simple_forecast(df, horizon_months, request_ctx)
        
        with self.track_operation("prophet_forecast", request_ctx):
            df2 = df.copy()
            
            if len(df2) < 10:  # Prophet needs enough data
                self.log("warning", "Insufficient data for Prophet, using simple forecast", request_ctx)
                return self.simple_forecast(df, horizon_months, request_ctx)
            
            # Prepare data for Prophet
            df2['date'] = pd.to_datetime(df2['date'])
            df2['amount'] = pd.to_numeric(df2['amount'], errors='coerce').abs()
            
            # Daily aggregation
            daily = df2.groupby('date')['amount'].sum().reset_index()
            daily.columns = ['ds', 'y']
            
            try:
                # Fit Prophet model
                model = Prophet(
                    daily_seasonality=False,
                    weekly_seasonality=True,
                    yearly_seasonality=False if len(daily) < 365 else True,
                    changepoint_prior_scale=0.05
                )
                model.fit(daily)
                
                # Create future dataframe
                future_days = horizon_months * 30
                future = model.make_future_dataframe(periods=future_days)
                forecast_df = model.predict(future)
                
                # Aggregate to monthly
                forecast_df['month'] = pd.to_datetime(forecast_df['ds']).dt.to_period('M')
                monthly_forecast = forecast_df.groupby('month').agg({
                    'yhat': 'sum',
                    'yhat_lower': 'sum',
                    'yhat_upper': 'sum'
                }).reset_index()
                
                # Get future months only
                last_historical_month = pd.to_datetime(daily['ds'].max()).to_period('M')
                future_months = monthly_forecast[monthly_forecast['month'] > last_historical_month].head(horizon_months)
                
                result = {
                    "method": "prophet",
                    "horizon_months": horizon_months,
                    "baseline_monthly_forecast": float(future_months['yhat'].mean()) if len(future_months) > 0 else 0,
                    "forecast": [
                        {
                            "date": str(row['month']),
                            "forecast": float(row['yhat']),
                            "lower_bound": float(max(0, row['yhat_lower'])),
                            "upper_bound": float(row['yhat_upper'])
                        }
                        for _, row in future_months.iterrows()
                    ]
                }
                
                self.log("info", f"Prophet forecast generated for {horizon_months} months", request_ctx)
                
                if self.metrics:
                    self.metrics.record_value("forecast_amount", result["baseline_monthly_forecast"])
                
                return result
                
            except Exception as e:
                self.log("error", f"Prophet forecasting failed: {e}", request_ctx)
                return self.simple_forecast(df, horizon_months, request_ctx)
    
    def comprehensive_analysis(self, df: pd.DataFrame, monthly_income: float = None,
                              request_ctx: Optional[RequestContext] = None) -> Dict[str, Any]:
        """
        Comprehensive analysis including forecast, anomalies, and budget recommendations
        """
        with self.track_operation("comprehensive_analysis", request_ctx):
            transactions = df.to_dict(orient='records') if isinstance(df, pd.DataFrame) else df
            
            # Generate forecast
            if PROPHET_AVAILABLE and len(df) >= 10:
                forecast = self.prophet_forecast(df, Config.FORECAST_HORIZON_MONTHS, request_ctx)
            else:
                forecast = self.simple_forecast(df, Config.FORECAST_HORIZON_MONTHS, request_ctx)
            
            # Detect anomalies
            anomalies = self.anomaly_detector.detect_all_anomalies(transactions)
            
            # Recommend budget
            budget = self.budget_recommender.recommend_budget(transactions, monthly_income)
            
            # Weekly plan
            if "category_budgets" in budget:
                weekly_plan = self.budget_recommender.weekly_spending_plan(budget)
            else:
                weekly_plan = []
            
            self.log("info", "Comprehensive analysis completed", request_ctx)
            
            return {
                "forecast": forecast,
                "anomalies": anomalies,
                "budget_recommendation": budget,
                "weekly_spending_plan": weekly_plan
            }
