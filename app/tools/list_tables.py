from typing import Dict, Any
from app.database.connection import get_connection
from fastmcp.tools import tool

@tool()
async def list_tables(schema:str="public")->Dict[str,Any]:
    """
    Returns all table names within a specified schema.

    Use this after identifying the relevant schema to understand what tables are available before querying.
    If you don't know the schema, default to "public".

    Args:
        schema(str): The name of the database schema (e.g., "public").
    
    Returns:
        dict: A JSON-serializable dictionary containing the requested 'schema' and a list of 'tables'.
              On failure, returns and error object: {"error":True, "code": "SCHEMA_NOT_FOUND" | "UNKNOWN", "message": "..."}
    """

    try:
        async with get_connection(autocommit=True) as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT 1 FROM information_schema.schemata WHERE schema_name=%s;",
                    (schema,)
                )

                if not await cur.fetchone():
                    return {
                        "error": True,
                        "code": "SCHEMA_NOT_FOUND",
                        "message": f"Schema '{schema}' does not exist."
                    }
                
                await cur.execute(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema=%s AND table_type='BASE TABLE';",
                    (schema, )
                )

                rows=await cur.fetchall()
                tables=[row[0] for row in rows]
                return {
                    "schema": schema,
                    "tables": tables
                }
    except Exception as e:
        return {
            "error": True,
            "code": "UNKNOWN",
            "message": f"Could not retrieve tables for schema '{schema}': {str(e)}"
        }