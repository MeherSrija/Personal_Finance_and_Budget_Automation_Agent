import logging
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
import pandas as pd
from typing import Dict, Any, List, Optional
from observability import ObservableAgent, RequestContext
from protocols.a2a import A2AProtocolHandler, A2AMessage
from llm.gemini_client import get_gemini_client
from config import Config

logger = logging.getLogger("pf_agent.categorize")

# Default categories
DEFAULT_CATEGORIES = [
    "groceries", "transport", "dining", "entertainment", "utilities",
    "rent", "healthcare", "shopping", "income", "savings", "other"
]


class CategorizationAgent(ObservableAgent):
    """
    Categorization Agent - categorizes transactions using hybrid approach:
    1. Rule-based matching from user feedback
    2. ML classifier (sklearn)
    3. LLM fallback for uncertain cases (if Gemini enabled)
    """
    
    def __init__(self, session_service, memory_bank, model=None):
        super().__init__("CategorizationAgent", session_service, memory_bank)
        self.model = model
        self.categories = DEFAULT_CATEGORIES
        self.gemini_client = get_gemini_client() if Config.USE_GEMINI else None
        self.a2a_handler = A2AProtocolHandler("CategorizationAgent")
        
        # Register A2A handlers
        self.a2a_handler.register_handler("categorize", self._handle_categorize_request)
        
        # Build initial model
        self._build_simple_model()
        
        # Load user feedback rules
        self._load_category_rules()
    
    def handle_a2a_message(self, message: A2AMessage, request_ctx: Optional[RequestContext] = None) -> A2AMessage:
        """Handle incoming A2A messages"""
        with self.track_operation("handle_a2a_message", request_ctx):
            return self.a2a_handler.handle_message(message)
    
    def _handle_categorize_request(self, parameters: Dict[str, Any], message: A2AMessage) -> Dict[str, Any]:
        """Handle categorization request via A2A"""
        transactions = parameters.get("transactions", [])
        df = pd.DataFrame(transactions)
        df = self.categorize(df)
        return {
            "transactions": df.to_dict(orient="records"),
            "count": len(df)
        }
    
    def _load_category_rules(self):
        """Load categorization rules from memory"""
        self.rules = self.memory_bank.get_category_rules()
        self.log("info", f"Loaded {len(self.rules)} categorization rules")
    
    def _build_simple_model(self):
        """Build initial toy model - will be replaced with training pipeline"""
        # toy examples – replace with training pipeline later
        examples = [
            "grocery store", "whole foods", "safeway", "walmart",
            "uber ride", "lyft", "taxi", "metro", "bus",
            "netflix subscription", "spotify", "hulu", "disney",
            "electric bill", "water bill", "gas bill", "internet",
            "salary", "paycheck", "income", "refund",
            "gas station", "shell", "chevron", "bp",
            "restaurant", "cafe", "diner", "fast food"
        ]
        labels = [
            "groceries", "groceries", "groceries", "groceries",
            "transport", "transport", "transport", "transport", "transport",
            "entertainment", "entertainment", "entertainment", "entertainment",
            "utilities", "utilities", "utilities", "utilities",
            "income", "income", "income", "income",
            "transport", "transport", "transport", "transport",
            "dining", "dining", "dining", "dining"
        ]
        
        self.vec = TfidfVectorizer(ngram_range=(1, 2), max_features=100)
        X = self.vec.fit_transform(examples)
        self.clf = LogisticRegression(max_iter=500, random_state=42).fit(X, labels)

    def categorize(self, df: pd.DataFrame, request_ctx: Optional[RequestContext] = None) -> pd.DataFrame:
        """Categorize transactions using hybrid approach"""
        with self.track_operation("categorize", request_ctx):
            if len(df) == 0:
                return df
            
            self.log("info", f"Categorizing {len(df)} transactions", request_ctx)
            
            # Ensure description column
            if 'description' not in df.columns:
                df['description'] = "Unknown"
            
            descs = df['description'].fillna("").astype(str).tolist()
            categories = []
            confidences = []
            methods = []
            
            for i, desc in enumerate(descs):
                amount = df.iloc[i].get('amount', 0) if 'amount' in df.columns else 0
                
                # Try rule-based first
                rule_cat = self._apply_rules(desc)
                if rule_cat:
                    categories.append(rule_cat)
                    confidences.append(1.0)
                    methods.append("rule")
                    continue
                
                # Try ML classifier
                X = self.vec.transform([desc])
                pred_cat = self.clf.predict(X)[0]
                
                # Get confidence (probability)
                try:
                    proba = self.clf.predict_proba(X)[0]
                    max_prob = max(proba)
                except:
                    max_prob = 0.5
                
                # If confidence is low and Gemini is available, use LLM
                if max_prob < Config.CATEGORIZATION_CONFIDENCE_THRESHOLD and self.gemini_client and self.gemini_client.is_available():
                    llm_result = self.gemini_client.categorize_transaction(desc, amount, self.categories)
                    categories.append(llm_result.get("category", pred_cat))
                    confidences.append(llm_result.get("confidence", max_prob))
                    methods.append("llm")
                else:
                    categories.append(pred_cat)
                    confidences.append(max_prob)
                    methods.append("ml")
            
            df['category'] = categories
            df['category_confidence'] = confidences
            df['category_method'] = methods
            
            # Track metrics
            if self.metrics:
                self.metrics.increment("transactions_categorized", len(df))
                for method in set(methods):
                    self.metrics.increment(f"categorization_method_{method}", methods.count(method))
            
            self.session_service.append_action("global", {
                "agent": "CategorizationAgent",
                "action": "categorize",
                "n": len(df)
            })
            
            self.log("info", f"Categorized {len(df)} transactions", request_ctx)
            return df
    
    def _apply_rules(self, description: str) -> Optional[str]:
        """Apply user-defined categorization rules"""
        desc_lower = description.lower()
        
        for rule in self.rules:
            pattern = rule.get("pattern", "").lower()
            rule_type = rule.get("type", "keyword")
            
            if rule_type == "keyword" and pattern in desc_lower:
                return rule.get("category")
            elif rule_type == "exact" and pattern == desc_lower:
                return rule.get("category")
        
        return None
    
    def add_feedback(self, transaction_id: str, original_category: str, 
                    corrected_category: str, description: str,
                    request_ctx: Optional[RequestContext] = None):
        """
        Add user feedback to improve categorization
        
        This creates a rule for future categorization
        """
        with self.track_operation("add_feedback", request_ctx):
            # Store feedback
            self.memory_bank.add_categorization_feedback(
                transaction_id, original_category, corrected_category, description
            )
            
            # Create a rule based on feedback
            # Extract keywords from description
            keywords = description.lower().split()
            for keyword in keywords:
                if len(keyword) > 3:  # Skip short words
                    self.memory_bank.add_category_rule(keyword, corrected_category, "keyword")
            
            # Reload rules
            self._load_category_rules()
            
            self.log("info", f"Added feedback: {description} -> {corrected_category}", request_ctx)
    
    def get_categorization_stats(self) -> Dict[str, Any]:
        """Get statistics about categorization performance"""
        feedback = self.memory_bank.get_categorization_feedback()
        
        if not feedback:
            return {
                "total_feedback": 0,
                "accuracy": None
            }
        
        # Calculate accuracy based on feedback
        # (Transactions with feedback are those that needed correction)
        total_transactions = len(self.memory_bank.get_transactions())
        corrections = len(feedback)
        
        # Rough estimate: transactions without feedback were correct
        estimated_accuracy = (total_transactions - corrections) / max(total_transactions, 1)
        
        return {
            "total_feedback": corrections,
            "total_transactions": total_transactions,
            "estimated_accuracy": estimated_accuracy,
            "rules_count": len(self.rules)
        }
