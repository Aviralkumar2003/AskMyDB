from typing import Dict, Any, List
from app.database.connection import get_connection
from fastmcp.tools import tool

@tool()
async def get_table_details(schema:str, table_name:str)->Dict[str,Any]:
    """
    Returns the full column-level detail for a table:
    column names,
    data types,
    whether each column is nullable,
    default values,
    and foreign key relationships.

    Use this before writing a query against a table you haven't seend yet.
    Foreign key info is crucial for writing correct JOINs.

    Args:
        schema(str): The schema name (e.g., "public").
        table_name(str): The name of the table.

    Returns:
        dict: A dictionary containing 'schema', 'table', and a list of 'columns' with their details.
              On failure, returns {"error": True, "code":"...", "message":"..."}.
    """

    try:
        async with get_connection(autocommit=True) as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT 1 FROM information_schema.schemata WHERE table_schema=%s AND table_name=%s;",
                    (schema,table_name)
                )
                if not await cur.fetchone():
                    return {
                        "error": True,
                        "code": "TABLE_NOT_FOUND",
                        "message": f"Table '{table_name}' does not exist in schema '{schema}'."
                    }
                
                await cur.execute(
                    "SELECT column_name, data_type, is_nullable, column_default "
                    "FROM information_schema.columns WHERE table_schema=%s AND table_name=%s "
                    "ORDER BY ordinal_position;",
                    (schema, table_name)
                )
                columns_info=await cur.fetchall()

                await cur.execute(
                    """
                    SELECT
                        kcu.column_name,
                        ccu.table_name AS foreign_table_name,
                        ccu.column_name AS foreign_column_name
                    FROM
                        information_schema.table_constraints AS tc
                        JOIN information_schema.key_column_usage AS kcu
                            ON tc.constraint_name = kcu.constraint_name
                            AND tc.table_schema = kcu.table_schema
                        JOIN information_schema.constraint_column_usage AS ccu
                            ON ccu.constraint_name = tc.constraint_name
                            AND ccu.table_schema = tc.table_schema
                    WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema=%s
                    AND tc.table_name=%s;
                    """,
                    (schema,table_name)
                )

                fk_info=await cur.fetchall();
                fk_map={row[0]:{"reference_table": row[1], "reference_column": row[2]} for row in fk_info}

                columns: List[Dict[str, Any]] = []
                for col in columns_info:
                    col_name=col[0]
                    columns.append({
                        "name": col_name,
                        "type": col[1],
                        "nullable": col[2]=='YES',
                        "default": col[3],
                        "foreign_key":fk_map.get(col_name)
                    })
                
                return {
                    "schema": schema,
                    "table": table_name,
                    "columns": columns
                }
    except Exception as e:
        return {
            "error": True,
            "code": "UNKOWN",
            "message": f"Could not retrieve details for table '{table_name}': {str(e)}"
        }