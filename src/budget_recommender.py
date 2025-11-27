"""
Budget Recommendation System
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Any
import logging
from datetime import datetime, timedelta

logger = logging.getLogger("pf_agent.budget")


class BudgetRecommender:
    """Recommends budgets based on historical spending and goals"""
    
    def __init__(self, savings_goal: float = 0.20):
        """
        Args:
            savings_goal: Target savings rate (0-1), default 20%
        """
        self.savings_goal = savings_goal
    
    def analyze_spending(self, transactions: List[Dict]) -> Dict[str, Any]:
        """Analyze historical spending patterns"""
        df = pd.DataFrame(transactions)
        
        if len(df) == 0:
            return {"error": "No transactions to analyze"}
        
        # Ensure date is datetime
        df['date'] = pd.to_datetime(df['date'])
        df['amount'] = pd.to_numeric(df['amount'], errors='coerce')
        
        # Calculate monthly averages by category
        df['month'] = df['date'].dt.to_period('M')
        
        # Separate income and expenses
        income_df = df[df['amount'] > 0]
        expense_df = df[df['amount'] < 0].copy()
        expense_df['amount'] = expense_df['amount'].abs()
        
        # Monthly totals
        monthly_income = income_df.groupby('month')['amount'].sum()
        monthly_expenses = expense_df.groupby('month')['amount'].sum()
        
        # Category averages
        if 'category' in expense_df.columns:
            category_avg = expense_df.groupby('category')['amount'].mean()
            category_total = expense_df.groupby('category')['amount'].sum()
        else:
            category_avg = pd.Series()
            category_total = pd.Series()
        
        analysis = {
            "avg_monthly_income": float(monthly_income.mean()) if len(monthly_income) > 0 else 0,
            "avg_monthly_expenses": float(monthly_expenses.mean()) if len(monthly_expenses) > 0 else 0,
            "category_averages": category_avg.to_dict(),
            "category_totals": category_total.to_dict(),
            "months_analyzed": len(monthly_expenses),
            "current_savings_rate": self._calculate_savings_rate(monthly_income, monthly_expenses)
        }
        
        return analysis
    
    def _calculate_savings_rate(self, income: pd.Series, expenses: pd.Series) -> float:
        """Calculate current savings rate"""
        if len(income) == 0 or income.mean() == 0:
            return 0.0
        avg_income = income.mean()
        avg_expenses = expenses.mean() if len(expenses) > 0 else 0
        return (avg_income - avg_expenses) / avg_income
    
    def recommend_budget(self, transactions: List[Dict], 
                        monthly_income: float = None) -> Dict[str, Any]:
        """
        Recommend a monthly budget
        
        Returns:
            {
                "monthly_income": float,
                "target_savings": float,
                "total_budget": float,
                "category_budgets": Dict[str, float],
                "recommendations": List[str]
            }
        """
        analysis = self.analyze_spending(transactions)
        
        if "error" in analysis:
            return analysis
        
        # Use provided income or calculated average
        if monthly_income is None:
            monthly_income = analysis["avg_monthly_income"]
        
        if monthly_income <= 0:
            return {"error": "No income data available"}
        
        # Calculate target savings
        target_savings = monthly_income * self.savings_goal
        total_budget = monthly_income - target_savings
        
        # Get category spending
        category_avg = analysis["category_averages"]
        current_total = sum(category_avg.values())
        
        # Allocate budget proportionally, with adjustments
        category_budgets = {}
        recommendations = []
        
        if current_total > 0:
            # Essential categories (allocate more generously)
            essential_categories = ['groceries', 'utilities', 'rent', 'mortgage', 'insurance', 'healthcare']
            
            # Calculate scaling factor
            scale_factor = total_budget / current_total
            
            for category, avg_spend in category_avg.items():
                if category.lower() in essential_categories:
                    # Give essentials 100% of historical average
                    category_budgets[category] = round(avg_spend, 2)
                else:
                    # Scale discretionary spending
                    category_budgets[category] = round(avg_spend * scale_factor, 2)
            
            # Adjust if over budget
            budget_sum = sum(category_budgets.values())
            if budget_sum > total_budget:
                adjustment_factor = total_budget / budget_sum
                category_budgets = {
                    cat: round(amt * adjustment_factor, 2)
                    for cat, amt in category_budgets.items()
                }
                recommendations.append(
                    f"Budget reduced by {(1-adjustment_factor)*100:.1f}% to meet savings goal"
                )
        
        # Add recommendations
        current_rate = analysis.get("current_savings_rate", 0)
        if current_rate < self.savings_goal:
            recommendations.append(
                f"Increase savings from {current_rate*100:.1f}% to {self.savings_goal*100:.1f}%"
            )
        
        # Identify top spending categories
        top_categories = sorted(category_avg.items(), key=lambda x: x[1], reverse=True)[:3]
        if top_categories:
            recommendations.append(
                f"Top spending: {', '.join(f'{cat} (${amt:.0f})' for cat, amt in top_categories)}"
            )
        
        return {
            "monthly_income": monthly_income,
            "target_savings": target_savings,
            "total_budget": total_budget,
            "category_budgets": category_budgets,
            "recommendations": recommendations,
            "current_spending": analysis["avg_monthly_expenses"],
            "adjustment_needed": analysis["avg_monthly_expenses"] - total_budget
        }
    
    def weekly_spending_plan(self, budget: Dict[str, Any], weeks: int = 4) -> List[Dict[str, float]]:
        """
        Break down monthly budget into weekly spending plan
        
        Args:
            budget: Result from recommend_budget
            weeks: Number of weeks (default 4)
        
        Returns:
            List of weekly allocations
        """
        category_budgets = budget.get("category_budgets", {})
        
        weekly_plan = []
        for week in range(weeks):
            week_budget = {
                category: round(amount / weeks, 2)
                for category, amount in category_budgets.items()
            }
            week_budget["week"] = week + 1
            week_budget["total"] = round(sum(week_budget.values()), 2)
            weekly_plan.append(week_budget)
        
        return weekly_plan

