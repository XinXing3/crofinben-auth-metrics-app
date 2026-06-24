import pymysql
import os
from dotenv import load_dotenv

load_dotenv()

def setup_database():
    # Parse DB URL
    # DATABASE_URL=mysql+pymysql://root:LSQ123456@localhost/crofinben
    db_url = os.getenv("DATABASE_URL")
    print(f"Connecting to: {db_url}")
    
    # Simple parsing (assuming standard format)
    try:
        # Remove prefix
        clean_url = db_url.replace("mysql+pymysql://", "")
        auth, host_db = clean_url.split("@")
        user, password = auth.split(":")
        host, db_name = host_db.split("/")
        
        print(f"User: {user}, Host: {host}, DB: {db_name}")
        
        # Connect without DB first
        connection = pymysql.connect(
            host=host,
            user=user,
            password=password
        )
        
        with connection.cursor() as cursor:
            # Create database if not exists
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_name} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            print(f"Database '{db_name}' ensured.")
        
        connection.close()
        return True
    except Exception as e:
        print(f"Error connecting to MySQL: {e}")
        return False

if __name__ == "__main__":
    setup_database()
