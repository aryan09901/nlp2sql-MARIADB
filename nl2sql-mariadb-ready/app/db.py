import aiomysql
import asyncio 
from app.config import settings 
from app.core.analytics import analytics
import time
import logging

logger = logging.getLogger(__name__)

_pool = None 
_lock = asyncio.Lock() 

async def get_pool():
    global _pool 
    if _pool is None:
        async with _lock:
            if _pool is None:
                try:
                    _pool = await aiomysql.create_pool(
                        host=settings.MARIADB_HOST,
                        port=settings.MARIADB_PORT,
                        user=settings.MARIADB_USER,
                        password=settings.MARIADB_PASSWORD,
                        db=settings.MARIADB_DB,
                        autocommit=True,
                        minsize=1,
                        maxsize=10,
                        connect_timeout=10,
                        ping_interval=60,
                    )
                    logger.info("Database connection pool created successfully")
                except Exception as e:
                    logger.error(f"Failed to create database connection pool: {e}")
                    raise
    return _pool

async def execute_select(query: str, params: tuple = None) -> dict:
    """
    Execute a SELECT query safely with performance monitoring
    """
    start_time = time.time()
    success = False
    error_msg = None
    
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(query, params)
                rows = await cur.fetchall()
                cols = [d[0] for d in cur.description] if cur.description else []
                
                success = True
                execution_time = (time.time() - start_time) * 1000  # Convert to milliseconds
                
                logger.info(f"Query executed successfully in {execution_time:.2f}ms: {query[:100]}...")
                
                return {
                    "cols": cols,
                    "rows": rows,
                    "execution_time": execution_time,
                    "row_count": len(rows)
                }
                
    except Exception as e:
        error_msg = str(e)
        execution_time = (time.time() - start_time) * 1000
        logger.error(f"Query execution failed after {execution_time:.2f}ms: {error_msg}")
        raise e
        
    finally:
        # Record analytics
        if settings.ENABLE_ANALYTICS:
            await analytics.record_query(
                query=query,
                execution_time=execution_time if 'execution_time' in locals() else 0,
                success=success,
                user=None  # Could be enhanced with user tracking
            )

async def execute_query(query: str, params: tuple = None) -> dict:
    """
    Execute any SQL query (with safety checks)
    """
    # Basic safety check - only allow SELECT for now
    query_lower = query.strip().lower()
    if not query_lower.startswith('select'):
        raise ValueError("Only SELECT queries are allowed for security reasons")
    
    return await execute_select(query, params)

async def health_check() -> dict:
    """
    Check database health and connection status
    """
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cur:
                # Test basic query
                await cur.execute("SELECT 1 as health_check")
                result = await cur.fetchone()
                
                # Get database version
                await cur.execute("SELECT VERSION() as version")
                version_result = await cur.fetchone()
                
                # Get connection stats
                await cur.execute("SHOW STATUS LIKE 'Threads_connected'")
                connections_result = await cur.fetchone()
                
                return {
                    "status": "healthy" if result and result[0] == 1 else "unhealthy",
                    "version": version_result[0] if version_result else "unknown",
                    "active_connections": connections_result[1] if connections_result else 0,
                    "timestamp": time.time()
                }
                
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": time.time()
        }

async def get_database_info() -> dict:
    """
    Get comprehensive database information
    """
    try:
        # Database size
        size_query = """
            SELECT 
                table_schema as database_name,
                SUM(data_length + index_length) as size_bytes,
                ROUND(SUM(data_length + index_length) / 1024 / 1024, 2) as size_mb
            FROM information_schema.TABLES 
            WHERE table_schema = %s
            GROUP BY table_schema
        """
        
        size_result = await execute_select(size_query, (settings.MARIADB_DB,))
        
        # Table counts
        table_query = """
            SELECT COUNT(*) as table_count
            FROM information_schema.TABLES 
            WHERE table_schema = %s
        """
        
        table_result = await execute_select(table_query, (settings.MARIADB_DB,))
        
        return {
            "database_name": settings.MARIADB_DB,
            "size_bytes": size_result["rows"][0]["size_bytes"] if size_result["rows"] else 0,
            "size_mb": size_result["rows"][0]["size_mb"] if size_result["rows"] else 0,
            "table_count": table_result["rows"][0]["table_count"] if table_result["rows"] else 0,
            "connection_info": await health_check()
        }
        
    except Exception as e:
        logger.error(f"Failed to get database info: {e}")
        return {"error": str(e)}

async def close_pool():
    """
    Close the database connection pool
    """
    global _pool
    if _pool:
        _pool.close()
        await _pool.wait_closed()
        _pool = None
        logger.info("Database connection pool closed")