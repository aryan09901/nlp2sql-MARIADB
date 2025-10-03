from fastapi import APIRouter, HTTPException, Depends
from app.core.security import get_current_user, require_role
from app.db import execute_select
from app.config import settings
import json

router = APIRouter()

@router.get("/admin/stats")
async def get_admin_stats(current_user: dict = Depends(require_role("admin"))):
    """Get administrative statistics"""
    try:
        # Database size
        db_size = await execute_select("""
            SELECT SUM(data_length + index_length) as size
            FROM information_schema.TABLES 
            WHERE table_schema = %s
        """, (settings.MARIADB_DB,))
        
        # Table statistics
        table_stats = await execute_select("""
            SELECT TABLE_NAME, TABLE_ROWS, DATA_LENGTH, INDEX_LENGTH, 
                   (DATA_LENGTH + INDEX_LENGTH) as total_size
            FROM information_schema.TABLES 
            WHERE TABLE_SCHEMA = %s
            ORDER BY total_size DESC
        """, (settings.MARIADB_DB,))
        
        # Connection info
        connections = await execute_select("SHOW STATUS LIKE 'Threads_connected'")
        
        # Performance metrics
        performance = await execute_select("SHOW STATUS LIKE 'Innodb_rows_read'")
        
        return {
            "database_size": db_size["rows"][0][0] if db_size["rows"] else 0,
            "active_connections": connections["rows"][0][1] if connections["rows"] else 0,
            "tables": [
                {
                    "name": row[0],
                    "rows": row[1],
                    "data_size": row[2],
                    "index_size": row[3],
                    "total_size": row[4]
                } for row in table_stats["rows"]
            ],
            "performance_metrics": {
                "rows_read": performance["rows"][0][1] if performance["rows"] else 0
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch admin stats: {e}")

@router.post("/admin/query")
async def execute_admin_query(
    query: str, 
    current_user: dict = Depends(require_role("admin"))
):
    """Execute administrative SQL query (with safety checks)"""
    try:
        # Basic safety check - only allow SELECT queries for admin API
        query_lower = query.strip().lower()
        dangerous_keywords = ["drop", "truncate", "delete", "alter", "grant", "revoke"]
        
        if any(keyword in query_lower for keyword in dangerous_keywords):
            raise HTTPException(status_code=400, detail="Potentially dangerous query blocked")
        
        if not query_lower.startswith("select"):
            raise HTTPException(status_code=400, detail="Only SELECT queries are allowed")
        
        result = await execute_select(query)
        return {
            "success": True,
            "columns": result["cols"],
            "rows": result["rows"][:100],  # Limit results for admin queries
            "total_rows": len(result["rows"])
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query execution failed: {e}")

@router.get("/admin/health")
async def get_system_health(current_user: dict = Depends(require_role("admin"))):
    """Get comprehensive system health information"""
    try:
        # Database health
        db_health = await execute_select("SELECT 1 as health_check")
        
        # System variables
        variables = await execute_select("SHOW VARIABLES LIKE '%version%'")
        
        # Process list
        processes = await execute_select("SHOW PROCESSLIST")
        
        return {
            "database_health": "healthy" if db_health["rows"] else "unhealthy",
            "versions": {row[0]: row[1] for row in variables["rows"]},
            "active_processes": len(processes["rows"]),
            "system_status": "operational"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Health check failed: {e}")