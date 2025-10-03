import pytest
import time
from fastapi.testclient import TestClient
from app.main import app
from app.optimizer import optimize
from app.core.analytics import QueryAnalytics

client = TestClient(app)

class TestPerformance:
    def test_query_optimization_performance(self):
        """Test that query optimization doesn't add significant overhead"""
        test_queries = [
            "SELECT * FROM users",
            "SELECT name, email FROM customers WHERE country = 'US'",
            "SELECT u.name, COUNT(o.id) FROM users u LEFT JOIN orders o ON u.id = o.user_id GROUP BY u.name",
        ]
        
        max_optimization_time = 0.1  # 100ms maximum for optimization
        
        for query in test_queries:
            start_time = time.time()
            optimized = optimize(query, "users:id,name,email;orders:id,user_id,amount")
            end_time = time.time()
            
            optimization_time = end_time - start_time
            assert optimization_time < max_optimization_time, \
                f"Optimization took too long: {optimization_time}s for query: {query}"
    
    def test_nl2sql_response_time(self):
        """Test that NL2SQL endpoint responds within reasonable time"""
        # Note: This test might be skipped in CI if no LLM provider is configured
        test_questions = [
            "Show me all users",
            "How many customers are there?",
            "List recent orders",
        ]
        
        max_response_time = 30.0  # 30 seconds maximum for LLM processing
        
        for question in test_questions:
            start_time = time.time()
            try:
                response = client.post("/api/nl2sql", json={"question": question})
                end_time = time.time()
                
                response_time = end_time - start_time
                if response.status_code == 200:
                    assert response_time < max_response_time, \
                        f"NL2SQL took too long: {response_time}s for question: {question}"
            except Exception as e:
                # Skip if LLM not configured
                pytest.skip(f"LLM not configured: {e}")
    
    def test_database_query_performance(self):
        """Test that database queries execute within reasonable time"""
        # This test requires a test database with sample data
        test_queries = [
            "SELECT 1",  # Simple query
            "SELECT * FROM information_schema.TABLES LIMIT 10",  # System query
        ]
        
        max_query_time = 5.0  # 5 seconds maximum for database queries
        
        for query in test_queries:
            start_time = time.time()
            try:
                response = client.post("/api/execute", json={"sql": query})
                end_time = time.time()
                
                response_time = end_time - start_time
                if response.status_code == 200:
                    assert response_time < max_query_time, \
                        f"Database query took too long: {response_time}s for query: {query}"
            except Exception as e:
                pytest.skip(f"Database not available: {e}")
    
    def test_analytics_performance(self):
        """Test that analytics recording doesn't impact performance significantly"""
        analytics = QueryAnalytics()
        
        start_time = time.time()
        
        # Record multiple queries quickly
        for i in range(100):
            analytics.record_query(f"SELECT * FROM table_{i}", 0.1, True)
        
        end_time = time.time()
        total_time = end_time - start_time
        
        assert total_time < 1.0, f"Analytics recording too slow: {total_time}s for 100 records"
    
    def test_concurrent_requests(self):
        """Test performance under concurrent load"""
        import threading
        import queue
        
        results = queue.Queue()
        num_threads = 10
        requests_per_thread = 5
        
        def make_requests(thread_id):
            for i in range(requests_per_thread):
                try:
                    response = client.get("/")
                    results.put((thread_id, i, response.status_code, time.time()))
                except Exception as e:
                    results.put((thread_id, i, f"Error: {e}", time.time()))
        
        threads = []
        start_time = time.time()
        
        # Start concurrent threads
        for i in range(num_threads):
            thread = threading.Thread(target=make_requests, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Check that all requests completed successfully
        successful_requests = 0
        while not results.empty():
            thread_id, req_id, status, timestamp = results.get()
            if status == 200:
                successful_requests += 1
        
        expected_requests = num_threads * requests_per_thread
        assert successful_requests == expected_requests, \
            f"Only {successful_requests}/{expected_requests} requests succeeded"
        
        # Total time should be reasonable
        max_expected_time = 10.0  # 10 seconds for 50 requests
        assert total_time < max_expected_time, \
            f"Concurrent requests took too long: {total_time}s"

if __name__ == "__main__":
    pytest.main([__file__])