from typing import Dict, Any
from app.database.connection import get_connection
from fastmcp.tools import tool

@tool()
async def get_row_count(schema:str, table_name:str)->Dict[str,Any]:
    """
    Returns the exact row count for a table.

    Call this before querying a table without a restrictive WHERE clause to decide whether
    to use LIMIT/OFFSET for pagination.
    If the count is large (e.g., over 1000 rows), always add a LIMIT/OFFSET to your query.

    Args:
        schema (str): The schema name (e.g., "public").
        table_name(str): The name of the table.

    Returns:
        dict: A dictionary containing 'schema', 'table', and 'row_count' (int).
              On failure, returns {"error": True, "code":"...", "message":"..."}.
    """

    try:
        async with get_connection(autocommit=True) as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT 1 FROM information_schema.tables WHERE table_schema=%s AND table_name=%s",
                    (schema, table_name)
                )
                if not await cur.fetchone():
                    return {
                        "error": True,
                        "code": "table_not_found",
                        "message": f"Table '{table_name}' does not exist in schema '{schema}'."
                    }
                
                await cur.execute(
                    "SELECT COUNT(*) FROM %s.%s;",
                    (schema, table_name)
                )
                count=(await cur.fetchone())[0]

                return {
                    "schema": schema,
                    "table": table_name,
                    "row_count": count
                }
    except Exception as e:
        return {
            "error": True,
            "code": "UNKNOW",
            "message": f"Could not retrieve row count for table '{table_name}': {str(e)}"
        }