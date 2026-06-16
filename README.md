# AskMyDB

AskMyDB is a FastMCP Python server that exposes tools to safely interact with a PostgreSQL database. It allows AI models to inspect the database schema, count rows, and execute read-only SQL queries. 

## Features

Provides the following tools via the Model Context Protocol (MCP):
- **`list_schemas`**: List all schemas in the database.
- **`list_tables`**: List all tables in a specific schema.
- **`get_table_details`**: Retrieve column definitions, primary keys, and foreign keys for a table.
- **`get_row_count`**: Count the number of rows in a table.
- **`execute_readonly_sql`**: Execute SQL queries securely. Queries are parsed and validated to ensure they are read-only, preventing accidental data mutation.

## Prerequisites

- Python 3.8+
- PostgreSQL database

## Setup Instructions

1. **Clone or Download the Repository**
   Navigate to the project directory:
   ```bash
   cd AskMyDB
   ```

2. **Create a Virtual Environment**
   ```bash
   python -m venv .venv
   ```

3. **Activate the Virtual Environment**
   - **Windows (PowerShell):**
     ```powershell
     .\.venv\Scripts\activate
     ```
   - **macOS/Linux:**
     ```bash
     source .venv/bin/activate
     ```

4. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

5. **Configure Environment Variables**
   Copy the example environment file and update it with your database credentials:
   ```bash
   cp .env.example .env
   ```
   Open the `.env` file and set the `POSTGRES_URL`:
   ```env
   POSTGRES_URL=postgresql://username:password@localhost:5432/dbname
   ```

## Running the Server

Start the FastMCP server:
```bash
python main.py
```
By default, the server starts on port `8000` using Server-Sent Events (SSE) transport. You can change the port by setting the `PORT` environment variable.

## Database Seeding (Optional)

If you don't have an existing database and want to test the server, you can generate and load mock data:

1. Generate the schema and seed data:
   ```bash
   python seed/generate_seed.py
   ```
   This will create `schema.sql` and `seed.sql` in the `seed/` directory.

2. Load the seed data into your database (make sure `POSTGRES_URL` is set in your `.env`):
   ```bash
   python seed/load_seed.py
   ```
