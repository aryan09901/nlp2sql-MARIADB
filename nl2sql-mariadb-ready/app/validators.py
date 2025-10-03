import sqlparse 
import re
from app.config import settings

# Dangerous SQL operations to block
DANGEROUS_KEYWORDS = {
    "drop", "truncate", "shutdown", "alter", "grant", "revoke", 
    "delete", "insert", "update", "replace", "create", "modify",
    "lock", "unlock", "load", "handler", "procedure", "function",
    "trigger", "event", "prepare", "execute", "kill"
}

# Safe operations that are allowed
SAFE_KEYWORDS = {"select", "show", "explain", "describe", "desc"}

def is_sql_safe(query: str) -> bool:
    """
    Validate SQL query for safety - block dangerous operations
    """
    if not query or not query.strip():
        return False
    
    # Check query length
    if len(query) > settings.MAX_QUERY_LENGTH:
        return False
    
    q = query.strip().lower()
    
    # Remove comments and normalize whitespace
    q = re.sub(r'--.*?$', '', q, flags=re.MULTILINE)  # Remove line comments
    q = re.sub(r'/\*.*?\*/', '', q, flags=re.DOTALL)  # Remove block comments
    q = re.sub(r'\s+', ' ', q)  # Normalize whitespace
    
    # Parse SQL to get first meaningful token
    try:
        parsed = sqlparse.parse(q)
        if not parsed:
            return False
        
        stmt = parsed[0]
        
        # Get first meaningful token (skip whitespace/comments)
        first_token = None
        for token in stmt.tokens:
            if not token.is_whitespace and not isinstance(token, sqlparse.sql.Comment):
                first_token = token
                break
        
        if not first_token:
            return False
        
        first_token_value = first_token.value.lower()
        
        # Check if it starts with dangerous keyword
        if any(first_token_value.startswith(keyword) for keyword in DANGEROUS_KEYWORDS):
            return False
        
        # Allow only safe operations
        if not any(first_token_value.startswith(keyword) for keyword in SAFE_KEYWORDS):
            return False
        
        # Additional safety checks for specific patterns
        if contains_dangerous_patterns(q):
            return False
        
        # Special checks for DELETE operations
        if "delete" in q and "where" not in q:
            return False
            
        # Check for potential SQL injection patterns
        if has_sql_injection_indicators(q):
            return False
            
        return True
        
    except Exception as e:
        # If parsing fails, be conservative and reject
        return False

def contains_dangerous_patterns(query: str) -> bool:
    """
    Check for dangerous SQL patterns
    """
    dangerous_patterns = [
        r'\bdelete\s+from\s+\w+\s*$',  # DELETE without WHERE
        r'\bdrop\s+database\b',
        r'\btruncate\s+table\b',
        r'\balter\s+table\b',
        r'\bgrant\s+.*\bto\b',
        r'\brevoke\s+.*\bfrom\b',
        r';.*(drop|delete|truncate|alter)',  # Multiple statements with dangerous ops
        r'union.*select',  # Basic UNION injection pattern
        r'exec\s*\(',  # EXEC command
        r'xp_cmdshell',  # Dangerous extended procedure
        r'load_file\s*\(',  # File reading
        r'into\s+outfile',  # File writing
        r'into\s+dumpfile',  # Binary file writing
    ]
    
    for pattern in dangerous_patterns:
        if re.search(pattern, query, re.IGNORECASE):
            return True
    
    return False

def has_sql_injection_indicators(query: str) -> bool:
    """
    Check for common SQL injection indicators
    """
    injection_indicators = [
        r"1\s*=\s*1",  # Always true condition
        r"';",  # Quote termination
        r'";',  # Double quote termination
        r"sleep\s*\(",  # Sleep function
        r"benchmark\s*\(",  # Benchmark function
        r"waitfor\s+delay",  # SQL Server delay
        r"@@version",  # Version checking
        r"information_schema",  # Schema probing (though sometimes legitimate)
        r"concat\s*\(.*\)",  # Suspicious concatenation
    ]
    
    for pattern in injection_indicators:
        if re.search(pattern, query, re.IGNORECASE):
            return True
    
    return False

def validate_nl_question(question: str) -> tuple[bool, str]:
    """
    Validate natural language question
    """
    if not question or not question.strip():
        return False, "Question cannot be empty"
    
    if len(question) > settings.MAX_QUESTION_LENGTH:
        return False, f"Question too long (max {settings.MAX_QUESTION_LENGTH} characters)"
    
    # Check for suspicious patterns in natural language
    suspicious_patterns = [
        r"drop.*table",
        r"delete.*all",
        r"password",
        r"credit.*card",
        r"social.*security",
        r"private.*key",
    ]
    
    for pattern in suspicious_patterns:
        if re.search(pattern, question, re.IGNORECASE):
            return False, "Question contains suspicious patterns"
    
    return True, "Valid"

def sanitize_sql_query(query: str) -> str:
    """
    Basic SQL sanitization (remove comments, extra whitespace)
    """
    if not query:
        return ""
    
    # Remove SQL comments
    query = re.sub(r'--.*?$', '', query, flags=re.MULTILINE)
    query = re.sub(r'/\*.*?\*/', '', query, flags=re.DOTALL)
    
    # Normalize whitespace
    query = re.sub(r'\s+', ' ', query).strip()
    
    # Ensure semicolon at the end
    if not query.endswith(';'):
        query += ';'
    
    return query

def is_read_only_query(query: str) -> bool:
    """
    Check if query is read-only (SELECT, SHOW, etc.)
    """
    if not query:
        return False
    
    q = query.strip().lower()
    read_only_keywords = {"select", "show", "explain", "describe", "desc"}
    
    return any(q.startswith(keyword) for keyword in read_only_keywords)