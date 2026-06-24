import pymysql
import os
from dotenv import load_dotenv

load_dotenv()

def reset_database():
    db_url = os.getenv("DATABASE_URL")
    print(f"Connecting to: {db_url}")
    
    try:
        clean_url = db_url.replace("mysql+pymysql://", "")
        auth, host_db = clean_url.split("@")
        user, password = auth.split(":")
        host, db_name = host_db.split("/")
        
        # Connect to MySQL server
        connection = pymysql.connect(
            host=host,
            user=user,
            password=password,
            autocommit=True
        )
        
        with connection.cursor() as cursor:
            # Drop and recreate database
            print(f"Dropping database '{db_name}'...")
            cursor.execute(f"DROP DATABASE IF EXISTS {db_name}")
            print(f"Creating database '{db_name}'...")
            cursor.execute(f"CREATE DATABASE {db_name} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            
            # Switch to the database
            cursor.execute(f"USE {db_name}")
            
            # Execute schema.sql
            print("Executing schema.sql...")
            schema_path = os.path.join("..", "database", "schema.sql")
            with open(schema_path, 'r', encoding='utf-8') as f:
                schema_sql = f.read()
                # Split by semicolon to execute one by one (simplified)
                for statement in schema_sql.split(';'):
                    if statement.strip():
                        cursor.execute(statement)
            
            # Execute seed.sql
            print("Executing seed.sql...")
            seed_path = os.path.join("..", "database", "seed.sql")
            with open(seed_path, 'r', encoding='utf-8') as f:
                seed_sql = f.read()
                # seed.sql might have some complex statements or just simple inserts
                # For safety, we'll try to execute it as a whole if possible or split
                for statement in seed_sql.split(';'):
                    if statement.strip():
                        cursor.execute(statement)
            
        connection.close()
        print("Database reset and seeded successfully.")
        return True
    except Exception as e:
        print(f"Error during database reset: {e}")
        return False

if __name__ == "__main__":
    reset_database()
