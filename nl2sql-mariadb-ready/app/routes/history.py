from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import json

router = APIRouter()

class QueryHistory(BaseModel):
    id: str
    question: str
    sql: str
    timestamp: datetime
    execution_time: Optional[float]
    result_count: Optional[int]
    user_id: Optional[str]

# In-memory storage (replace with database in production)
query_history_db = []

@router.get("/history", response_model=List[QueryHistory])
async def get_query_history(limit: int = 20, user_id: Optional[str] = None):
    """Get recent query history"""
    filtered_history = query_history_db
    if user_id:
        filtered_history = [q for q in query_history_db if q.get('user_id') == user_id]
    
    return sorted(filtered_history, key=lambda x: x['timestamp'], reverse=True)[:limit]

@router.post("/history/{query_id}/favorite")
async def toggle_favorite(query_id: str):
    """Toggle favorite status for a query"""
    for query in query_history_db:
        if query['id'] == query_id:
            query['favorite'] = not query.get('favorite', False)
            return {"status": "favorited" if query['favorite'] else "unfavorited"}
    
    raise HTTPException(status_code=404, detail="Query not found")

@router.get("/history/favorites", response_model=List[QueryHistory])
async def get_favorite_queries(user_id: Optional[str] = None):
    """Get favorite queries"""
    favorites = [q for q in query_history_db if q.get('favorite')]
    if user_id:
        favorites = [q for q in favorites if q.get('user_id') == user_id]
    
    return favorites