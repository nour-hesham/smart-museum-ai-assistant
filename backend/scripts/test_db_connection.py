import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is missing. Check your .env file.")

try:
    conn = psycopg2.connect(DATABASE_URL)
    cur = conn.cursor()

    cur.execute("SELECT current_database();")
    db_name = cur.fetchone()[0]

    cur.execute("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
        ORDER BY table_name;
    """)
    tables = cur.fetchall()

    print("Connected successfully.")
    print("Database:", db_name)
    print("Tables:")
    for table in tables:
        print("-", table[0])

    cur.close()
    conn.close()

except Exception as e:
    print("Database connection failed.")
    print(e)
