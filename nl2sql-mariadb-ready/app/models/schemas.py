from pydantic import BaseModel
from typing import Optional, List, Any, Dict
from datetime import datetime

# Request/Response schemas for API endpoints

class NLQueryRequest(BaseModel):
    question: str
    schema_hint: Optional[str] = ""
    explain: Optional[bool] = False
    session_id: Optional[str] = None

class SQLExecuteRequest(BaseModel):
    sql: str
    parameters: Optional[Dict[str, Any]] = None

class QueryResponse(BaseModel):
    sql: str
    explanation: Optional[str] = ""
    confidence: float
    optimized: bool = False

class ExecutionResult(BaseModel):
    success: bool
    columns: List[str]
    rows: List[List[Any]]
    execution_time: float
    row_count: int
    performance_metrics: Optional[Dict[str, Any]] = None

class SchemaTable(BaseModel):
    name: str
    comment: Optional[str]
    columns: List[Dict[str, Any]]
    row_count: int

class DatabaseSchema(BaseModel):
    database: str
    tables: List[SchemaTable]
    total_tables: int

class UserLogin(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str
    user: Dict[str, Any]

class AnalyticsResponse(BaseModel):
    total_queries: int
    success_rate: float
    avg_execution_time: float
    performance_trend: str
    popular_queries: List[Dict[str, Any]]

class HealthCheck(BaseModel):
    status: str
    database: str
    version: str
    timestamp: datetime