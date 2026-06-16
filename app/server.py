import logging
from fastmcp import FastMCP
from app.tools import (
    list_schemas,
    list_tables,
    get_table_details,
    get_row_count,
    execute_readonly_sql
)

from app.database.connection import open_pool, close_pool

logger=logging.getLogger(__name__)

mcp=FastMCP("AskMyDB")

mcp.add_tool(list_schemas)
mcp.add_tool(list_tables)
mcp.add_tool(get_table_details)
mcp.add_tool(get_row_count)
mcp.add_tool(execute_readonly_sql)