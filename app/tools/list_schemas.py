from typing import Dict, Any
from app.database.connection import get_connection
from fastmcp.tools import tool

@tool()
async def list_schemas()->Dict[str,Any]:
    """
    Returns the list of all schema names in the database.

    Call this first when you need to explain the database structure ow when the user's question doesn't specify a schema.
    In most e-commerce use cases, the relevant schema is `public`.

    Returns:
        dict: A JSON-serializable dictionary with a 'schemas' key mapping to a list of schema names.
              On failure, returns an error object: {"error":True, "code":"UNKNOWN", "message":"..."}
    """

    try:
        async with get_connection(autocommit=True) as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                   "SELECT schema_name FROM information_schema.schemata "
                   "WHERE schema_name NOT IN ('information_schema', 'pg_catalog') "
                   "AND schema_name NOT LIKE 'pg_toast%';"
                )
                rows=await cur.fetchall()
                schemas=[row[0] for row in rows]
                return {"schemas": schemas}
    except Exception as e:
        return {
            "error": True,
            "code": "UNKNOWN",
            "message": f"Could not retrieve schemas: {str(e)}"
        }