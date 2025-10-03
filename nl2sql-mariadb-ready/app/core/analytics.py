from datetime import datetime, timedelta
from typing import Dict, List, Any
import asyncio
from collections import defaultdict

class QueryAnalytics:
    def __init__(self):
        self.query_history: List[Dict] = []
        self.performance_metrics: Dict[str, Any] = defaultdict(list)
        self.lock = asyncio.Lock()
    
    async def record_query(self, query: str, execution_time: float, success: bool, user: str = None):
        """Record a query execution for analytics"""
        async with self.lock:
            record = {
                "timestamp": datetime.now(),
                "query": query,
                "execution_time": execution_time,
                "success": success,
                "user": user
            }
            self.query_history.append(record)
            
            # Keep only last 1000 records to prevent memory issues
            if len(self.query_history) > 1000:
                self.query_history = self.query_history[-1000:]
    
    async def get_performance_stats(self, hours: int = 24) -> Dict[str, Any]:
        """Get performance statistics for the last N hours"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        recent_queries = [
            q for q in self.query_history 
            if q["timestamp"] >= cutoff_time
        ]
        
        if not recent_queries:
            return {
                "total_queries": 0,
                "success_rate": 0,
                "avg_execution_time": 0,
                "performance_trend": "stable"
            }
        
        successful_queries = [q for q in recent_queries if q["success"]]
        execution_times = [q["execution_time"] for q in recent_queries if q["execution_time"]]
        
        return {
            "total_queries": len(recent_queries),
            "success_rate": len(successful_queries) / len(recent_queries) * 100,
            "avg_execution_time": sum(execution_times) / len(execution_times) if execution_times else 0,
            "max_execution_time": max(execution_times) if execution_times else 0,
            "min_execution_time": min(execution_times) if execution_times else 0,
            "performance_trend": self._calculate_trend(recent_queries)
        }
    
    def _calculate_trend(self, queries: List[Dict]) -> str:
        """Calculate performance trend (improving/stable/degrading)"""
        if len(queries) < 10:
            return "stable"
        
        # Split into two time periods and compare
        mid_point = len(queries) // 2
        first_half = queries[:mid_point]
        second_half = queries[mid_point:]
        
        avg_first = sum(q.get("execution_time", 0) for q in first_half) / len(first_half)
        avg_second = sum(q.get("execution_time", 0) for q in second_half) / len(second_half)
        
        if avg_second < avg_first * 0.9:  # 10% improvement
            return "improving"
        elif avg_second > avg_first * 1.1:  # 10% degradation
            return "degrading"
        else:
            return "stable"
    
    async def get_popular_queries(self, limit: int = 10) -> List[Dict]:
        """Get most frequently executed queries"""
        query_counts = defaultdict(int)
        query_examples = {}
        
        for record in self.query_history:
            # Use a simplified version of the query for grouping
            simplified_query = self._simplify_query(record["query"])
            query_counts[simplified_query] += 1
            query_examples[simplified_query] = record["query"]
        
        popular = sorted(query_counts.items(), key=lambda x: x[1], reverse=True)[:limit]
        
        return [
            {
                "query_pattern": pattern,
                "example_query": query_examples[pattern],
                "execution_count": count,
                "frequency_percentage": (count / len(self.query_history)) * 100
            }
            for pattern, count in popular
        ]
    
    def _simplify_query(self, query: str) -> str:
        """Simplify query for pattern matching"""
        # Remove specific values and normalize whitespace
        simplified = query.lower().strip()
        # Replace specific values with placeholders
        simplified = simplified.replace('"', '').replace("'", "")
        # Collapse multiple spaces
        import re
        simplified = re.sub(r'\s+', ' ', simplified)
        return simplified
    
    async def get_user_activity(self) -> Dict[str, Any]:
        """Get user activity statistics"""
        user_activity = defaultdict(lambda: {"query_count": 0, "total_time": 0})
        
        for record in self.query_history:
            user = record.get("user", "anonymous")
            user_activity[user]["query_count"] += 1
            user_activity[user]["total_time"] += record.get("execution_time", 0)
        
        return {
            "total_users": len(user_activity),
            "user_stats": [
                {
                    "user": user,
                    "query_count": stats["query_count"],
                    "avg_time": stats["total_time"] / stats["query_count"] if stats["query_count"] > 0 else 0
                }
                for user, stats in user_activity.items()
            ]
        }

# Global analytics instance
analytics = QueryAnalytics()