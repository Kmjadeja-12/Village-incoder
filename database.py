import os
import psycopg2
from supabase import create_client, Client
from config import SUPABASE_URL, SUPABASE_KEY, DATABASE_URL

def get_supabase_client() -> Client:
    """Returns an authenticated Supabase client."""
    return create_client(SUPABASE_URL, SUPABASE_KEY)

def setup_database():
    """
    Automatically adds latitude, longitude, and location columns if they don't exist.
    Also sets up a database view for the SQL join, and a PostGIS trigger to auto-update
    the GEOGRAPHY column whenever latitude/longitude are updated.
    
    Requires DATABASE_URL to be set in .env.
    """
    if not DATABASE_URL:
        print("Warning: DATABASE_URL not found in .env. Skipping automatic schema setup.")
        print("Please ensure columns, views, and triggers are created manually using setup.sql.")
        return
        
    try:
        conn = psycopg2.connect(DATABASE_URL)
        conn.autocommit = True
        
        # Read the setup.sql file
        setup_file_path = os.path.join(os.path.dirname(__file__), 'setup.sql')
        with open(setup_file_path, 'r', encoding='utf-8') as f:
            sql_script = f.read()
            
        with conn.cursor() as cur:
            cur.execute(sql_script)
            print("Database schema verified and updated successfully.")
            
    except Exception as e:
        print(f"Failed to setup database automatically: {e}")
        print("You may need to run setup.sql manually in your Supabase SQL Editor.")
    finally:
        if 'conn' in locals():
            conn.close()
