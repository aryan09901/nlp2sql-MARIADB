from fastapi import APIRouter, HTTPException
from app.db import execute_select
from app.config import settings

router = APIRouter()

@router.get("/schema")
async def get_database_schema():
    """Get database schema information"""
    try:
        # Get all tables
        tables_result = await execute_select("""
            SELECT TABLE_NAME, TABLE_COMMENT 
            FROM information_schema.TABLES 
            WHERE TABLE_SCHEMA = %s
        """, (settings.MARIADB_DB,))
        
        tables = []
        for table_row in tables_result["rows"]:
            table_name = table_row[0]
            
            # Get columns for this table
            columns_result = await execute_select("""
                SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_KEY, COLUMN_COMMENT
                FROM information_schema.COLUMNS 
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                ORDER BY ORDINAL_POSITION
            """, (settings.MARIADB_DB, table_name))
            
            columns = []
            for col_row in columns_result["rows"]:
                columns.append({
                    "name": col_row[0],
                    "type": col_row[1],
                    "nullable": col_row[2] == "YES",
                    "key": col_row[3],
                    "comment": col_row[4]
                })
            
            tables.append({
                "name": table_name,
                "comment": table_row[1],
                "columns": columns,
                "row_count": await get_table_row_count(table_name)
            })
        
        return {
            "database": settings.MARIADB_DB,
            "tables": tables,
            "total_tables": len(tables)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch schema: {e}")

async def get_table_row_count(table_name: str) -> int:
    """Get row count for a table"""
    try:
        result = await execute_select(f"SELECT COUNT(*) FROM {table_name}")
        return result["rows"][0][0] if result["rows"] else 0
    except:
        return 0

@router.get("/schema/{table_name}")
async def get_table_details(table_name: str):
    """Get detailed information about a specific table"""
    try:
        # Validate table name to prevent SQL injection
        if not table_name.replace('_', '').isalnum():
            raise HTTPException(status_code=400, detail="Invalid table name")
        
        # Get table info
        table_info = await execute_select("""
            SELECT TABLE_NAME, TABLE_TYPE, ENGINE, TABLE_ROWS, AVG_ROW_LENGTH, 
                   DATA_LENGTH, INDEX_LENGTH, TABLE_COMMENT
            FROM information_schema.TABLES 
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
        """, (settings.MARIADB_DB, table_name))
        
        if not table_info["rows"]:
            raise HTTPException(status_code=404, detail="Table not found")
        
        # Get columns
        columns_result = await execute_select("""
            SELECT COLUMN_NAME, DATA_TYPE, COLUMN_TYPE, IS_NULLABLE, 
                   COLUMN_KEY, EXTRA, COLUMN_DEFAULT, COLUMN_COMMENT
            FROM information_schema.COLUMNS 
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
            ORDER BY ORDINAL_POSITION
        """, (settings.MARIADB_DB, table_name))
        
        columns = []
        for col in columns_result["rows"]:
            columns.append({
                "name": col[0],
                "data_type": col[1],
                "full_type": col[2],
                "nullable": col[3] == "YES",
                "key": col[4],
                "extra": col[5],
                "default": col[6],
                "comment": col[7]
            })
        
        # Get indexes
        indexes_result = await execute_select("""
            SELECT INDEX_NAME, COLUMN_NAME, NON_UNIQUE, SEQ_IN_INDEX
            FROM information_schema.STATISTICS 
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
            ORDER BY INDEX_NAME, SEQ_IN_INDEX
        """, (settings.MARIADB_DB, table_name))
        
        indexes = {}
        for idx in indexes_result["rows"]:
            idx_name = idx[0]
            if idx_name not in indexes:
                indexes[idx_name] = {
                    "name": idx_name,
                    "unique": idx[2] == 0,
                    "columns": []
                }
            indexes[idx_name]["columns"].append(idx[1])
        
        table_data = table_info["rows"][0]
        return {
            "name": table_data[0],
            "type": table_data[1],
            "engine": table_data[2],
            "row_count": table_data[3],
            "avg_row_length": table_data[4],
            "data_size": table_data[5],
            "index_size": table_data[6],
            "comment": table_data[7],
            "columns": columns,
            "indexes": list(indexes.values())
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch table details: {e}")