from pydantic import BaseModel, Field
from typing import Any, List, Optional, Dict
from datetime import datetime
from pydantic import BaseModel, Field

class NLQuery(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000, description="Natural language question")
    schema_hint: Optional[str] = Field("", description="Optional schema hints for better SQL generation")
    explain: Optional[bool] = Field(False, description="Whether to include AI explanation")
    session_id: Optional[str] = Field(None, description="Session ID for conversation context")

class SQLResponse(BaseModel):
    sql: str = Field(..., description="Generated SQL query")
    cols: List[str] = Field([], description="Result columns")
    rows: List[List[Any]] = Field([], description="Result rows")
    note: Optional[str] = Field(None, description="Additional notes or warnings")
    explanation: Optional[str] = Field(None, description="AI explanation of the query")
    confidence: Optional[float] = Field(None, description="Confidence score of SQL generation")
    execution_time: Optional[float] = Field(None, description="Query execution time in milliseconds")
    optimized: Optional[bool] = Field(False, description="Whether query was optimized")

class QueryExecutionRequest(BaseModel):
    sql: str = Field(..., min_length=1, description="SQL query to execute")
    parameters: Optional[Dict[str, Any]] = Field(None, description="Query parameters")

class QueryHistoryItem(BaseModel):
    id: str
    question: str
    generated_sql: str
    executed_sql: Optional[str]
    execution_time: Optional[float]
    result_count: Optional[int]
    success: bool
    timestamp: datetime
    user_id: Optional[str]
    error_message: Optional[str]

class HealthCheck(BaseModel):
    status: str
    database: str
    version: str
    timestamp: datetime
    uptime: float
    active_connections: int

class AnalyticsResponse(BaseModel):
    total_queries: int
    successful_queries: int
    failed_queries: int
    success_rate: float
    average_response_time: float
    popular_queries: List[Dict[str, Any]]
    user_activity: Dict[str, int]

class UserLogin(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=100)

class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
    user: Dict[str, Any]
from typing import Any, List, Optional, Dict
from datetime import datetime

class NLQuery(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000, description="Natural language question")
    schema_hint: Optional[str] = Field("", description="Optional schema hints for better SQL generation")
    explain: Optional[bool] = Field(False, description="Whether to include AI explanation")
    session_id: Optional[str] = Field(None, description="Session ID for conversation context")

class SQLResponse(BaseModel):
    sql: str = Field(..., description="Generated SQL query")
    cols: List[str] = Field([], description="Result columns")
    rows: List[List[Any]] = Field([], description="Result rows")
    note: Optional[str] = Field(None, description="Additional notes or warnings")
    explanation: Optional[str] = Field(None, description="AI explanation of the query")
    confidence: Optional[float] = Field(None, description="Confidence score of SQL generation")
    execution_time: Optional[float] = Field(None, description="Query execution time in milliseconds")
    optimized: Optional[bool] = Field(False, description="Whether query was optimized")

class QueryExecutionRequest(BaseModel):
    sql: str = Field(..., min_length=1, description="SQL query to execute")
    parameters: Optional[Dict[str, Any]] = Field(None, description="Query parameters")

class QueryHistoryItem(BaseModel):
    id: str
    question: str
    generated_sql: str
    executed_sql: Optional[str]
    execution_time: Optional[float]
    result_count: Optional[int]
    success: bool
    timestamp: datetime
    user_id: Optional[str]
    error_message: Optional[str]

class HealthCheck(BaseModel):
    status: str
    database: str
    version: str
    timestamp: datetime
    uptime: float
    active_connections: int

class AnalyticsResponse(BaseModel):
    total_queries: int
    successful_queries: int
    failed_queries: int
    success_rate: float
    average_response_time: float
    popular_queries: List[Dict[str, Any]]
    user_activity: Dict[str, int]

class UserLogin(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=100)

class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
    user: Dict[str, Any]