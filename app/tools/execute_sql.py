import psycopg
import sqlglot
from sqlglot import exp
from typing import Dict, Any
from app.database.connection import get_connection
from fastmcp.tools import tool

@tool()
async def execute_readonly_sql(query:str)->Dict[str,Any]:
    """
    Executes a read-only SQL SELECT query against the database and returns the results as JSON.
    
    Only SELECT statements are permitted. Any query containing write operations (INSERT, UPDATE, DELETE, 
    DROP, TRUNCATE, ALTER, CREATE, GRANT, etc.) will be rejected immediately by the AST safety layer. 
    For large result sets, always use LIMIT and OFFSET. Results are capped at 500 rows regardless of the query.
    
    Args:
        query (str): A valid PostgreSQL SELECT statement.
        
    Returns:
        dict: A dictionary containing 'columns', 'rows', 'row_count', and 'truncated' (bool).
              On failure, returns {"error": True, "code": "FORBIDDEN_OPERATION" | "SYNTAX_ERROR" | "TIMEOUT" | "UNKNOWN", "message": "..."}
    """

    try:
        parsed_statements=sqlglot.parse(query, read="postgres")
        parsed_statements=[stmt for stmt in parsed_statements if stmt is not None]

        if not parsed_statements:
            return {
                "error": True,
                "code": "FORBIDDEN_OPERATION",
                "message": "Empty query"
            }
        
        if len(parsed_statements) > 1:
            return {
                "error": True,
                "code": "FORBIDDEN_OPERATION",
                "message": "Multiple statements are not allowed"
            }
        
        stmt=parsed_statements[0]

        if not isinstance(stmt, exp.Select):
            return {
                "error": True,
                "code": "FORBIDDEN_OPERATION",
                "message": f"Only SELECT queries are allowed. Detected: {type(stmt).__name__}. Write operations and DDL are strictly blocked."
            }

    except sqlglot.errors.ParseError as e:
        return {
            "error": True,
            "code": "SYNTAX_ERROR",
            "message": f"AST parser rejected the query: {str(e)}"
        }
    
    except Exception as e:
        return {
            "error": True,
            "code": "UNKNOWN",
            "message": f"Safety validation failed: {str(e)}"
        }
    
    try:
        async with get_connection(autocommit=False) as conn:
            # SET LOCAL must be run outside of the server-side cursor 
            # because named cursors wrap queries in "DECLARE ... CURSOR FOR"
            await conn.execute("SET LOCAL statement_timeout='5s'")
            
            async with conn.cursor(name="mcp_fetch_cursor") as cur:
                await cur.execute(query)

                col_names=[desc[0] for desc in cur.description] if cur.description else []
                rows=await cur.fetchmany(501)
            
            await conn.rollback()

            truncated=len(rows)>500
            rows=rows[:500]

            rows_as_dicts=[dict(zip(col_names,r)) for r in rows]

            return{
                "columns": col_names,
                "rows": rows_as_dicts,
                "row_count": len(rows_as_dicts),
                "truncated": truncated
            }
    
    except psycopg.errors.QueryCanceled:
        return {
            "error": True,
            "code": "TIMEOUT",
            "message": "Query execution exceeded the 5-second limit. Please optimize the query or use tighter LIMITs."
        }
    
    except psycopg.errors.SyntaxError as e:
        return {
            "error": True,
            "code": "SYNTAX_ERROR",
            "message": str(e)
        }
    
    except Exception as e:
        return {
            "error": True,
            "code": "UNKNOWN",
            "message": f"Database error: {str(e)}"
        }
