import sqlparse
from sqlparse.sql import Token
from typing import List, Dict

class QueryExplainer:
    @staticmethod
    def explain_query(sql: str, execution_plan: dict = None) -> Dict:
        """Generate natural language explanation of SQL query"""
        parsed = sqlparse.parse(sql)
        if not parsed:
            return {"explanation": "Unable to parse query"}
        
        stmt = parsed ['']
        explanation_parts = []
        
        # Analyze SELECT clause
        select_found = False
        from_found = False
        tables = []
        columns = []
        conditions = []
        
        for token in stmt.tokens:
            if token.ttype is sqlparse.tokens.Keyword.DML and token.value.upper() == 'SELECT':
                select_found = True
            elif token.ttype is sqlparse.tokens.Keyword and token.value.upper() == 'FROM':
                from_found = True
            elif from_found and isinstance(token, sqlparse.sql.Identifier):
                tables.append(token.value)
            elif select_found and not from_found and isinstance(token, sqlparse.sql.IdentifierList):
                columns = [id.value for id in token.get_identifiers()]
        
        # Build explanation
        if tables:
            explanation_parts.append(f"This query retrieves data from {', '.join(tables)}")
        
        if columns:
            if '*' in columns:
                explanation_parts.append("selecting all available columns")
            else:
                explanation_parts.append(f"selecting columns: {', '.join(columns[:5])}{'...' if len(columns) > 5 else ''}")
        
        # Add execution plan insights if available
        if execution_plan:
            explanation_parts.append(f"Execution time: {execution_plan.get('duration', 'N/A')}ms")
            if execution_plan.get('rows_examined'):
                explanation_parts.append(f"Examined {execution_plan['rows_examined']} rows")
        
        return {
            "explanation": " ".join(explanation_parts),
            "complexity": QueryExplainer._assess_complexity(stmt),
            "tables_used": tables,
            "columns_selected": columns
        }
    
    @staticmethod
    def _assess_complexity(stmt) -> str:
        """Assess query complexity"""
        complexity_score = 0
        keywords = ['JOIN', 'WHERE', 'GROUP BY', 'HAVING', 'ORDER BY', 'SUBQUERY']
        
        query_text = str(stmt).upper()
        for keyword in keywords:
            if keyword in query_text:
                complexity_score += 1
        
        if complexity_score <= 1:
            return "Simple"
        elif complexity_score <= 3:
            return "Moderate"
        else:
            return "Complex"