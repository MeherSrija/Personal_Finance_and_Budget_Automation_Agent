"""
Anomaly Detection for transactions
Detects spikes, duplicates, and subscription renewals
"""
import pandas as pd
import numpy as np
from typing import List, Dict, Any, Tuple
from datetime import datetime, timedelta
import logging
from collections import defaultdict

logger = logging.getLogger("pf_agent.anomaly")


class AnomalyDetector:
    """Detect anomalies in transaction data"""
    
    def __init__(self, spike_threshold_sigma: float = 2.5, 
                 duplicate_window_hours: int = 24):
        """
        Args:
            spike_threshold_sigma: Number of standard deviations for spike detection
            duplicate_window_hours: Time window for duplicate detection
        """
        self.spike_threshold_sigma = spike_threshold_sigma
        self.duplicate_window_hours = duplicate_window_hours
    
    def detect_all_anomalies(self, transactions: List[Dict]) -> Dict[str, Any]:
        """
        Run all anomaly detection methods
        
        Returns:
            {
                "spikes": List[Dict],
                "duplicates": List[List[Dict]],
                "subscriptions": List[Dict],
                "summary": Dict
            }
        """
        df = pd.DataFrame(transactions)
        
        if len(df) == 0:
            return {
                "spikes": [],
                "duplicates": [],
                "subscriptions": [],
                "summary": {"total_anomalies": 0}
            }
        
        # Ensure proper types
        df['date'] = pd.to_datetime(df['date'])
        df['amount'] = pd.to_numeric(df['amount'], errors='coerce').abs()
        
        # Detect each type
        spikes = self.detect_spikes(df)
        duplicates = self.detect_duplicates(df)
        subscriptions = self.detect_subscriptions(df)
        
        summary = {
            "total_anomalies": len(spikes) + len(duplicates) + len(subscriptions),
            "spikes_count": len(spikes),
            "duplicate_groups": len(duplicates),
            "subscriptions_count": len(subscriptions)
        }
        
        return {
            "spikes": spikes,
            "duplicates": duplicates,
            "subscriptions": subscriptions,
            "summary": summary
        }
    
    def detect_spikes(self, df: pd.DataFrame) -> List[Dict]:
        """
        Detect spending spikes (amounts significantly higher than usual)
        
        Returns:
            List of spike transactions with context
        """
        if len(df) < 3:
            return []
        
        spikes = []
        
        # Overall spikes
        mean_amount = df['amount'].mean()
        std_amount = df['amount'].std()
        
        if std_amount > 0:
            threshold = mean_amount + (self.spike_threshold_sigma * std_amount)
            spike_mask = df['amount'] > threshold
            
            for idx, row in df[spike_mask].iterrows():
                spikes.append({
                    "transaction": row.to_dict(),
                    "type": "overall_spike",
                    "threshold": round(threshold, 2),
                    "deviation": round((row['amount'] - mean_amount) / std_amount, 2),
                    "severity": "high" if row['amount'] > threshold * 1.5 else "medium"
                })
        
        # Category-specific spikes
        if 'category' in df.columns:
            for category in df['category'].unique():
                cat_df = df[df['category'] == category]
                if len(cat_df) < 3:
                    continue
                
                cat_mean = cat_df['amount'].mean()
                cat_std = cat_df['amount'].std()
                
                if cat_std > 0:
                    cat_threshold = cat_mean + (self.spike_threshold_sigma * cat_std)
                    cat_spike_mask = cat_df['amount'] > cat_threshold
                    
                    for idx, row in cat_df[cat_spike_mask].iterrows():
                        # Avoid duplicates
                        if not any(s['transaction'].get('id') == row.get('id') for s in spikes):
                            spikes.append({
                                "transaction": row.to_dict(),
                                "type": "category_spike",
                                "category": category,
                                "threshold": round(cat_threshold, 2),
                                "deviation": round((row['amount'] - cat_mean) / cat_std, 2),
                                "severity": "medium"
                            })
        
        logger.info(f"Detected {len(spikes)} spending spikes")
        return spikes
    
    def detect_duplicates(self, df: pd.DataFrame) -> List[List[Dict]]:
        """
        Detect potential duplicate transactions
        
        Returns:
            List of duplicate groups (each group is a list of similar transactions)
        """
        if len(df) < 2:
            return []
        
        duplicate_groups = []
        processed_ids = set()
        
        # Sort by date
        df = df.sort_values('date').reset_index(drop=True)
        
        for i in range(len(df)):
            if i in processed_ids:
                continue
            
            row = df.iloc[i]
            duplicates = [row.to_dict()]
            
            # Look for similar transactions within time window
            time_window_start = row['date'] - timedelta(hours=self.duplicate_window_hours)
            time_window_end = row['date'] + timedelta(hours=self.duplicate_window_hours)
            
            # Find candidates
            candidates = df[
                (df['date'] >= time_window_start) &
                (df['date'] <= time_window_end) &
                (df.index != i)
            ]
            
            for j, candidate in candidates.iterrows():
                # Check if amounts are very similar (within 1%)
                if abs(candidate['amount'] - row['amount']) / max(row['amount'], 0.01) < 0.01:
                    # Check if descriptions are similar
                    if 'description' in row and 'description' in candidate:
                        if self._similarity(str(row['description']), str(candidate['description'])) > 0.8:
                            duplicates.append(candidate.to_dict())
                            processed_ids.add(j)
            
            if len(duplicates) > 1:
                duplicate_groups.append(duplicates)
                processed_ids.add(i)
        
        logger.info(f"Detected {len(duplicate_groups)} potential duplicate groups")
        return duplicate_groups
    
    def detect_subscriptions(self, df: pd.DataFrame) -> List[Dict]:
        """
        Detect recurring subscription-like payments
        
        Returns:
            List of detected subscriptions with metadata
        """
        if len(df) < 2:
            return []
        
        subscriptions = []
        
        # Group by description and amount (rounded)
        df['amount_rounded'] = df['amount'].round(0)
        
        if 'description' not in df.columns:
            return []
        
        # Find recurring patterns
        grouped = df.groupby(['description', 'amount_rounded'])
        
        for (desc, amount), group in grouped:
            if len(group) < 2:
                continue
            
            # Check if dates are roughly periodic
            dates = sorted(group['date'].tolist())
            intervals = [(dates[i+1] - dates[i]).days for i in range(len(dates)-1)]
            
            if len(intervals) > 0:
                avg_interval = np.mean(intervals)
                std_interval = np.std(intervals) if len(intervals) > 1 else 0
                
                # Check if intervals are consistent (monthly ~30 days, weekly ~7 days, etc.)
                is_monthly = 25 <= avg_interval <= 35 and std_interval < 5
                is_weekly = 5 <= avg_interval <= 9 and std_interval < 2
                is_annual = 350 <= avg_interval <= 380 and std_interval < 10
                
                if is_monthly or is_weekly or is_annual:
                    period = "monthly" if is_monthly else ("weekly" if is_weekly else "annual")
                    
                    # Check if there's a recent transaction (subscription still active)
                    last_date = dates[-1]
                    days_since = (datetime.now() - last_date).days
                    is_active = days_since < (avg_interval * 1.5)
                    
                    subscriptions.append({
                        "description": desc,
                        "amount": float(amount),
                        "period": period,
                        "avg_interval_days": round(avg_interval, 1),
                        "occurrences": len(group),
                        "first_seen": dates[0].isoformat(),
                        "last_seen": dates[-1].isoformat(),
                        "is_active": is_active,
                        "next_expected": (last_date + timedelta(days=avg_interval)).isoformat() if is_active else None
                    })
        
        logger.info(f"Detected {len(subscriptions)} recurring subscriptions")
        return subscriptions
    
    @staticmethod
    def _similarity(s1: str, s2: str) -> float:
        """Calculate simple string similarity (Jaccard similarity of words)"""
        words1 = set(s1.lower().split())
        words2 = set(s2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1 & words2
        union = words1 | words2
        
        return len(intersection) / len(union)

