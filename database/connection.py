
import sqlite3
from pathlib import Path


# ==========================================
# DATABASE CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"

DB_PATH = DATA_DIR / "sentinel.db"


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# ==========================================
# CONNECTION TEST
# ==========================================

if __name__ == "__main__":

    connection = get_connection()

    print("Database connected successfully.")

    print(f"Database location: {DB_PATH}")

    connection.close()

    print("Database connection closed.")
