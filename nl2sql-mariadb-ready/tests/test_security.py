import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.validators import is_sql_safe

client = TestClient(app)

class TestSecurity:
    def test_sql_injection_protection(self):
        """Test that dangerous SQL queries are blocked"""
        dangerous_queries = [
            "DROP TABLE users",
            "TRUNCATE TABLE customers",
            "DELETE FROM products",
            "ALTER TABLE orders ADD COLUMN hack text",
            "GRANT ALL ON *.* TO 'hacker'@'%'",
            "'; DROP TABLE users; --",
        ]
        
        for query in dangerous_queries:
            assert not is_sql_safe(query), f"Dangerous query was not blocked: {query}"
    
    def test_safe_queries_allowed(self):
        """Test that safe SELECT queries are allowed"""
        safe_queries = [
            "SELECT * FROM users",
            "SELECT name, email FROM customers WHERE id = 1",
            "SELECT COUNT(*) FROM orders",
            "SELECT u.name, o.amount FROM users u JOIN orders o ON u.id = o.user_id",
        ]
        
        for query in safe_queries:
            assert is_sql_safe(query), f"Safe query was blocked: {query}"
    
    def test_delete_without_where_blocked(self):
        """Test that DELETE without WHERE is blocked"""
        dangerous_delete = "DELETE FROM users"
        safe_delete = "DELETE FROM users WHERE id = 1"
        
        assert not is_sql_safe(dangerous_delete)
        assert is_sql_safe(safe_delete)
    
    def test_nl2sql_endpoint_security(self):
        """Test that the NL2SQL endpoint validates input"""
        # Test empty question
        response = client.post("/api/nl2sql", json={"question": ""})
        assert response.status_code == 422  # Validation error
        
        # Test very long question (potential DoS)
        long_question = "x" * 10001
        response = client.post("/api/nl2sql", json={"question": long_question})
        assert response.status_code == 422
    
    def test_query_execution_security(self):
        """Test that query execution endpoint blocks dangerous queries"""
        dangerous_payload = {"sql": "DROP TABLE users"}
        response = client.post("/api/execute", json=dangerous_payload)
        assert response.status_code == 400  # Should be blocked
        
        safe_payload = {"sql": "SELECT * FROM users LIMIT 10"}
        response = client.post("/api/execute", json=safe_payload)
        # Might be 500 if tables don't exist, but not 400 (blocked)
        assert response.status_code != 400

if __name__ == "__main__":
    pytest.main([__file__])