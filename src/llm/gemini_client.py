"""
Gemini LLM Client for categorization and report narration
"""
import os
from typing import List, Dict, Any, Optional
from config import Config
import logging

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

logger = logging.getLogger("pf_agent.llm.gemini")


class GeminiClient:
    """Client for interacting with Gemini API"""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or Config.GEMINI_API_KEY
        self.model = None
        
        if self.api_key and GEMINI_AVAILABLE:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-pro')
            logger.info("Gemini client initialized")
        else:
            if not GEMINI_AVAILABLE:
                logger.warning("google-generativeai not installed")
            else:
                logger.warning("No Gemini API key configured")
    
    def is_available(self) -> bool:
        """Check if Gemini is available"""
        return self.model is not None
    
    def categorize_transaction(self, description: str, amount: float, 
                               available_categories: List[str]) -> Dict[str, Any]:
        """
        Categorize a single transaction using Gemini
        
        Returns:
            {
                "category": str,
                "confidence": float,
                "reasoning": str
            }
        """
        if not self.is_available():
            return {
                "category": "uncategorized",
                "confidence": 0.0,
                "reasoning": "Gemini not available"
            }
        
        prompt = f"""Categorize this transaction:
Description: {description}
Amount: ${amount:.2f}

Available categories: {', '.join(available_categories)}

Respond in JSON format:
{{
    "category": "<best matching category>",
    "confidence": <0.0 to 1.0>,
    "reasoning": "<brief explanation>"
}}"""
        
        try:
            response = self.model.generate_content(prompt)
            text = response.text.strip()
            
            # Extract JSON from response
            import json
            import re
            
            # Try to find JSON in response
            json_match = re.search(r'\{.*\}', text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                return result
            else:
                logger.warning(f"Could not parse Gemini response: {text}")
                return {
                    "category": "uncategorized",
                    "confidence": 0.5,
                    "reasoning": "Failed to parse response"
                }
        except Exception as e:
            logger.error(f"Gemini categorization failed: {e}")
            return {
                "category": "uncategorized",
                "confidence": 0.0,
                "reasoning": f"Error: {e}"
            }
    
    def generate_report_narration(self, summary_data: Dict[str, Any]) -> str:
        """
        Generate natural language narration for a financial report
        
        Args:
            summary_data: Dict containing spending summary, trends, etc.
        
        Returns:
            Natural language narration
        """
        if not self.is_available():
            return "# Financial Summary\n\n(Gemini narration not available)"
        
        prompt = f"""You are a financial advisor. Create a friendly, professional monthly financial summary based on this data:

{summary_data}

Write a 2-3 paragraph summary that:
1. Highlights total spending and income
2. Identifies top spending categories
3. Mentions any notable trends or anomalies
4. Provides 1-2 actionable recommendations

Keep it concise and actionable."""
        
        try:
            response = self.model.generate_content(prompt)
            return response.text.strip()
        except Exception as e:
            logger.error(f"Gemini narration failed: {e}")
            return f"# Financial Summary\n\n(Error generating narration: {e})"
    
    def suggest_budget(self, historical_spending: Dict[str, float],
                      income: float, savings_goal: float = 0.2) -> Dict[str, float]:
        """
        Suggest budget allocations using Gemini
        
        Args:
            historical_spending: Category -> average monthly amount
            income: Monthly income
            savings_goal: Target savings rate (default 20%)
        
        Returns:
            Dict of category -> recommended budget
        """
        if not self.is_available():
            # Return simple proportional budget
            return historical_spending
        
        prompt = f"""As a financial advisor, suggest a monthly budget based on:

Monthly Income: ${income:.2f}
Savings Goal: {savings_goal * 100:.0f}%

Historical Spending (monthly averages):
{chr(10).join(f'- {cat}: ${amt:.2f}' for cat, amt in historical_spending.items())}

Suggest a realistic budget for each category that:
1. Respects the savings goal
2. Accounts for essential vs discretionary spending
3. Allows slight reduction in discretionary categories if needed

Respond in JSON format:
{{
    "category_name": budget_amount,
    ...
}}"""
        
        try:
            response = self.model.generate_content(prompt)
            text = response.text.strip()
            
            import json
            import re
            
            json_match = re.search(r'\{.*\}', text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                return result
            else:
                logger.warning("Could not parse budget suggestion")
                return historical_spending
        except Exception as e:
            logger.error(f"Gemini budget suggestion failed: {e}")
            return historical_spending


# Global client instance
_gemini_client = None


def get_gemini_client() -> GeminiClient:
    """Get or create global Gemini client"""
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = GeminiClient()
    return _gemini_client
