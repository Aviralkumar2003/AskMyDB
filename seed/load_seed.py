import os
import psycopg
from dotenv import load_dotenv

def load_seed():
    # Load environment variables from .env
    load_dotenv()
    
    db_url = os.environ.get("POSTGRES_URL")
    if not db_url:
        print("Error: POSTGRES_URL environment variable not found in .env file.")
        return

    schema_file = os.path.join(os.path.dirname(__file__), "schema.sql")
    seed_file = os.path.join(os.path.dirname(__file__), "seed.sql")

    if not os.path.exists(schema_file) or not os.path.exists(seed_file):
        print("Error: schema.sql or seed.sql not found. Please run generate_seed.py first.")
        return

    print("Connecting to the database...")
    try:
        # Use a sync connection for the loader script
        with psycopg.connect(db_url) as conn:
            with conn.cursor() as cur:
                print("Executing schema.sql...")
                with open(schema_file, 'r', encoding='utf-8') as f:
                    schema_sql = f.read()
                    cur.execute(schema_sql)
                
                print("Executing seed.sql (this may take a moment)...")
                with open(seed_file, 'r', encoding='utf-8') as f:
                    seed_sql = f.read()
                    cur.execute(seed_sql)
                
            # Commit the transaction
            conn.commit()
            print("Successfully loaded schema and seed data into the database!")
            
    except Exception as e:
        print(f"An error occurred while loading data:\n{e}")

if __name__ == "__main__":
    load_seed()
