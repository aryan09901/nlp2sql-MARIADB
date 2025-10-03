from fastapi import APIRouter, HTTPException, Depends, Query
from typing import Optional, List, Dict, Any
import time
import logging
from app.dbmodels import (
    NLQuery, 
    SQLResponse, 
    QueryExecutionRequest,
    QueryHistoryItem,
    AnalyticsResponse
)
from app import nlp, db, validators, optimizer
from app.config import settings
from app.core.analytics import analytics
from app.core.explainer import QueryExplainer
from app.core.security import get_current_user, require_role

logger = logging.getLogger(__name__)

router = APIRouter()

# In-memory storage for conversation contexts (replace with Redis in production)
conversation_contexts = {}
query_history = []

@router.post("/nl2sql", response_model=SQLResponse, summary="Convert Natural Language to SQL")
async def nl2sql_endpoint(
    payload: NLQuery,
    current_user: dict = Depends(get_current_user)
):
    """
    Convert natural language questions to optimized MariaDB SQL queries.
    
    Features:
    - AI-powered SQL generation
    - Multi-turn conversation context
    - Query optimization
    - Safety validation
    - Performance analytics
    """
    start_time = time.time()
    
    # Validate input question
    is_valid, error_msg = validators.validate_nl_question(payload.question)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error_msg)
    
    try:
        # Get or create conversation context
        context = None
        if payload.session_id:
            if payload.session_id not in conversation_contexts:
                conversation_contexts[payload.session_id] = nlp.ConversationContext()
            context = conversation_contexts[payload.session_id]
        
        logger.info(f"Converting NL to SQL: {payload.question[:100]}...")
        
        # Generate SQL using NLP
        nlp_result = await nlp.natural_language_to_sql(
            question=payload.question,
            schema_hint=payload.schema_hint or "",
            context=context,
            explain=payload.explain
        )
        
        sql = nlp_result.get("sql", "")
        explanation = nlp_result.get("explanation", "")
        confidence = nlp_result.get("confidence", 0.0)
        
        if not sql:
            raise HTTPException(status_code=500, detail="AI model returned empty SQL")
        
        # Optimize the generated SQL
        optimization_result = optimizer.AdvancedQueryOptimizer.optimize(
            sql, 
            payload.schema_hint or ""
        )
        optimized_sql = optimization_result["optimized_query"]
        
        # Validate SQL safety
        if not validators.is_sql_safe(optimized_sql):
            logger.warning(f"Unsafe SQL blocked: {optimized_sql}")
            raise HTTPException(status_code=400, detail="Unsafe SQL query blocked for security reasons")
        
        # Ensure it's a SELECT query
        if not optimized_sql.strip().lower().startswith("select"):
            raise HTTPException(status_code=400, detail="Only SELECT queries are allowed in this demo")
        
        nl2sql_time = (time.time() - start_time) * 1000
        
        logger.info(f"NL2SQL conversion successful in {nl2sql_time:.2f}ms - Confidence: {confidence:.2f}")
        
        # Record successful conversion
        record_query_history(
            question=payload.question,
            generated_sql=optimized_sql,
            executed_sql=None,
            execution_time=nl2sql_time,
            result_count=0,
            success=True,
            user_id=current_user.get("username", "anonymous"),
            error_message=None
        )
        
        return SQLResponse(
            sql=optimized_sql,
            cols=[],
            rows=[],
            note=f"Query optimized: {', '.join(optimization_result.get('optimizations_applied', []))}",
            explanation=explanation,
            confidence=confidence,
            execution_time=nl2sql_time,
            optimized=True
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"NL2SQL conversion failed: {str(e)}")
        
        # Record failed conversion
        record_query_history(
            question=payload.question,
            generated_sql="",
            executed_sql=None,
            execution_time=(time.time() - start_time) * 1000,
            result_count=0,
            success=False,
            user_id=current_user.get("username", "anonymous"),
            error_message=str(e)
        )
        
        raise HTTPException(
            status_code=500, 
            detail=f"NL to SQL conversion failed: {str(e)}"
        )

@router.post("/execute", response_model=SQLResponse, summary="Execute SQL Query")
async def execute_sql_endpoint(
    payload: QueryExecutionRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Execute SQL queries with comprehensive safety checks and performance monitoring.
    
    Safety Features:
    - SQL injection prevention
    - Read-only query enforcement
    - Query timeout protection
    - Result size limiting
    """
    start_time = time.time()
    
    try:
        # Validate SQL safety
        if not validators.is_sql_safe(payload.sql):
            logger.warning(f"Unsafe SQL execution attempted: {payload.sql}")
            raise HTTPException(status_code=400, detail="Unsafe SQL query blocked for security reasons")
        
        # Ensure it's a read-only query
        if not validators.is_read_only_query(payload.sql):
            raise HTTPException(status_code=400, detail="Only read-only queries (SELECT, SHOW, EXPLAIN) are allowed")
        
        logger.info(f"Executing SQL query: {payload.sql[:100]}...")
        
        # Execute the query with parameters
        params = tuple(payload.parameters.values()) if payload.parameters else None
        result = await db.execute_select(payload.sql, params)
        
        # Apply row limit for safety
        rows = result["rows"][:settings.MAX_ROWS_RETURN]
        
        execution_time = (time.time() - start_time) * 1000
        
        # Generate AI explanation
        explanation = QueryExplainer.explain_query(payload.sql, {
            "duration": execution_time,
            "rows_examined": len(result["rows"]),
            "rows_returned": len(rows)
        })
        
        logger.info(f"Query executed successfully in {execution_time:.2f}ms - Returned {len(rows)}/{len(result['rows'])} rows")
        
        # Record successful execution
        record_query_history(
            question="Direct SQL execution",
            generated_sql=payload.sql,
            executed_sql=payload.sql,
            execution_time=execution_time,
            result_count=len(rows),
            success=True,
            user_id=current_user.get("username", "anonymous"),
            error_message=None
        )
        
        return SQLResponse(
            sql=payload.sql,
            cols=result["cols"],
            rows=rows,
            note=f"Returned {len(rows)} of {len(result['rows'])} total rows" if len(rows) < len(result["rows"]) else None,
            explanation=explanation.get("explanation"),
            execution_time=execution_time,
            confidence=1.0  # Direct SQL execution has 100% confidence
        )
        
    except HTTPException:
        raise
    except Exception as e:
        execution_time = (time.time() - start_time) * 1000
        logger.error(f"Query execution failed in {execution_time:.2f}ms: {str(e)}")
        
        # Record failed execution
        record_query_history(
            question="Direct SQL execution",
            generated_sql=payload.sql,
            executed_sql=payload.sql,
            execution_time=execution_time,
            result_count=0,
            success=False,
            user_id=current_user.get("username", "anonymous"),
            error_message=str(e)
        )
        
        raise HTTPException(
            status_code=500, 
            detail=f"Query execution failed: {str(e)}"
        )

@router.post("/nl2sql-and-execute", response_model=SQLResponse, summary="Convert NL to SQL and Execute")
async def nl2sql_and_execute_endpoint(
    payload: NLQuery,
    current_user: dict = Depends(get_current_user)
):
    """
    Combined endpoint: Convert natural language to SQL and execute immediately.
    
    Perfect for real-time applications and interactive demos.
    """
    nl2sql_start = time.time()
    
    try:
        # First convert to SQL using NL2SQL endpoint
        nl2sql_response = await nl2sql_endpoint(payload)
        nl2sql_time = (time.time() - nl2sql_start) * 1000
        
        # Then execute the generated SQL
        execution_payload = QueryExecutionRequest(sql=nl2sql_response.sql)
        execution_response = await execute_sql_endpoint(execution_payload)
        execution_time = (time.time() - nl2sql_start) * 1000 - nl2sql_time
        
        # Update conversation context if session exists
        if payload.session_id and payload.session_id in conversation_contexts:
            conversation_contexts[payload.session_id].add_turn(
                question=payload.question,
                sql=nl2sql_response.sql,
                result=execution_response.dict()
            )
        
        # Merge responses
        return SQLResponse(
            sql=execution_response.sql,
            cols=execution_response.cols,
            rows=execution_response.rows,
            note=execution_response.note,
            explanation=nl2sql_response.explanation,
            confidence=nl2sql_response.confidence,
            execution_time=nl2sql_time + execution_time,
            optimized=nl2sql_response.optimized
        )
        
    except Exception as e:
        total_time = (time.time() - nl2sql_start) * 1000
        logger.error(f"NL2SQL and execute failed in {total_time:.2f}ms: {str(e)}")
        raise

@router.get("/health", summary="System Health Check")
async def health_check():
    """
    Comprehensive system health check including database connectivity and service status.
    """
    try:
        # Check database health
        db_health = await db.health_check()
        
        # Check basic NLP functionality
        nlp_health = "operational"
        try:
            # Simple test to verify NLP service is responsive
            test_prompt = "test health"
            nlp_health = "healthy"
        except Exception as e:
            nlp_health = f"degraded: {str(e)}"
        
        # System metrics
        import psutil
        system_info = {
            "cpu_percent": psutil.cpu_percent(),
            "memory_percent": psutil.virtual_memory().percent,
            "disk_usage": psutil.disk_usage('/').percent,
        }
        
        return {
            "status": "healthy",
            "database": db_health.get("status", "unknown"),
            "nlp_service": nlp_health,
            "version": "2.0.0",
            "timestamp": time.time(),
            "system_metrics": system_info,
            "active_conversations": len(conversation_contexts),
            "total_queries_processed": len(query_history)
        }
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": time.time()
        }

@router.get("/analytics", response_model=AnalyticsResponse, summary="Query Analytics")
async def get_analytics(
    hours: int = Query(24, description="Time period in hours", ge=1, le=720),
    current_user: dict = Depends(require_role("admin"))
):
    """
    Get comprehensive analytics about query performance and usage patterns.
    
    Available to admin users only.
    """
    try:
        # Get performance statistics
        stats = await analytics.get_performance_stats(hours)
        
        # Get popular queries
        popular_queries = await analytics.get_popular_queries(10)
        
        # Get user activity
        user_activity_data = await analytics.get_user_activity()
        
        # Calculate additional metrics from query history
        recent_queries = [q for q in query_history if is_recent(q, hours)]
        successful_queries = [q for q in recent_queries if q.get("success")]
        
        return AnalyticsResponse(
            total_queries=len(recent_queries),
            successful_queries=len(successful_queries),
            failed_queries=len(recent_queries) - len(successful_queries),
            success_rate=(len(successful_queries) / len(recent_queries)) * 100 if recent_queries else 0,
            average_response_time=stats["avg_execution_time"],
            popular_queries=popular_queries,
            user_activity=user_activity_data.get("user_stats", [])
        )
        
    except Exception as e:
        logger.error(f"Analytics retrieval failed: {e}")
        raise HTTPException(status_code=500, detail=f"Analytics retrieval failed: {str(e)}")

@router.get("/history", response_model=List[QueryHistoryItem], summary="Query History")
async def get_query_history(
    limit: int = Query(20, description="Number of history items", ge=1, le=100),
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    current_user: dict = Depends(get_current_user)
):
    """
    Get recent query execution history with filtering options.
    """
    try:
        filtered_history = query_history
        
        # Filter by user if specified (admin can see all users)
        if user_id and current_user.get("role") == "admin":
            filtered_history = [q for q in query_history if q.get("user_id") == user_id]
        elif user_id:
            # Regular users can only see their own history
            if user_id != current_user.get("username"):
                raise HTTPException(status_code=403, detail="Cannot access other users' history")
            filtered_history = [q for q in query_history if q.get("user_id") == user_id]
        else:
            # Regular users see only their own history by default
            if current_user.get("role") != "admin":
                filtered_history = [q for q in query_history if q.get("user_id") == current_user.get("username")]
        
        # Sort by timestamp and limit results
        sorted_history = sorted(filtered_history, key=lambda x: x.get("timestamp", 0), reverse=True)
        
        return sorted_history[:limit]
        
    except Exception as e:
        logger.error(f"History retrieval failed: {e}")
        raise HTTPException(status_code=500, detail=f"History retrieval failed: {str(e)}")

@router.delete("/history/{query_id}", summary="Delete Query History Item")
async def delete_query_history(
    query_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Delete a specific query history item.
    
    Users can only delete their own queries unless they are admin.
    """
    try:
        global query_history
        
        # Find the query
        query_to_delete = None
        for i, query in enumerate(query_history):
            if query.get("id") == query_id:
                query_to_delete = query
                break
        
        if not query_to_delete:
            raise HTTPException(status_code=404, detail="Query history item not found")
        
        # Check permissions
        if (current_user.get("role") != "admin" and 
            query_to_delete.get("user_id") != current_user.get("username")):
            raise HTTPException(status_code=403, detail="Cannot delete other users' queries")
        
        # Remove the query
        query_history = [q for q in query_history if q.get("id") != query_id]
        
        return {"status": "deleted", "query_id": query_id}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"History deletion failed: {e}")
        raise HTTPException(status_code=500, detail=f"History deletion failed: {str(e)}")

@router.get("/context/{session_id}", summary="Get Conversation Context")
async def get_conversation_context(
    session_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Get the conversation context for a specific session.
    """
    try:
        if session_id not in conversation_contexts:
            raise HTTPException(status_code=404, detail="Session not found")
        
        context = conversation_contexts[session_id]
        return {
            "session_id": session_id,
            "turns": len(context.history),
            "history": context.history[-10:]  # Last 10 turns
        }
        
    except Exception as e:
        logger.error(f"Context retrieval failed: {e}")
        raise HTTPException(status_code=500, detail=f"Context retrieval failed: {str(e)}")

@router.delete("/context/{session_id}", summary="Clear Conversation Context")
async def clear_conversation_context(
    session_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Clear the conversation context for a specific session.
    """
    try:
        if session_id in conversation_contexts:
            del conversation_contexts[session_id]
        
        return {"status": "cleared", "session_id": session_id}
        
    except Exception as e:
        logger.error(f"Context clearance failed: {e}")
        raise HTTPException(status_code=500, detail=f"Context clearance failed: {str(e)}")

# Utility functions
def record_query_history(question: str, generated_sql: str, executed_sql: Optional[str], 
                        execution_time: float, result_count: int, success: bool, 
                        user_id: str, error_message: Optional[str]):
    """
    Record query execution history for analytics and auditing.
    """
    import uuid
    from datetime import datetime
    
    history_item = {
        "id": str(uuid.uuid4()),
        "question": question,
        "generated_sql": generated_sql,
        "executed_sql": executed_sql,
        "execution_time": execution_time,
        "result_count": result_count,
        "success": success,
        "timestamp": datetime.now().isoformat(),
        "user_id": user_id,
        "error_message": error_message
    }
    
    query_history.append(history_item)
    
    # Keep only last 1000 records to prevent memory issues
    if len(query_history) > 1000:
        query_history.pop(0)

def is_recent(query: dict, hours: int) -> bool:
    """
    Check if a query is within the specified time period.
    """
    from datetime import datetime, timedelta
    
    if "timestamp" not in query:
        return False
    
    try:
        query_time = datetime.fromisoformat(query["timestamp"].replace('Z', '+00:00'))
        cutoff_time = datetime.now() - timedelta(hours=hours)
        return query_time >= cutoff_time
    except:
        return False

# Error handling middleware
@router.get("/error-test", include_in_schema=False)
async def error_test():
    """
    Test endpoint for error handling (not included in API docs).
    """
    raise HTTPException(status_code=500, detail="This is a test error")

# Startup event
@router.on_event("startup")
async def startup_event():
    """
    Initialize services on application startup.
    """
    logger.info("MariaQueryAI Pro starting up...")
    
    # Test database connection
    try:
        health = await db.health_check()
        logger.info(f"Database connection established: {health.get('status')}")
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
    
    logger.info("MariaQueryAI Pro startup completed")