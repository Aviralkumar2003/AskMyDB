import sys
import asyncio
import os
import logging

# Required for psycopg async mode on Windows
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from dotenv import load_dotenv

# Load env vars before importing anything that depends on them
load_dotenv()

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

from app.server import mcp

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    logger.info(f"Starting FastMCP server on port {port}...")
    
    # Run FastMCP in Streamable HTTP mode
    mcp.run(transport="sse", port=port)