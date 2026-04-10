import os
import sqlite3
import tempfile
from pathlib import Path
from typing import Any, Tuple


DEFAULT_DB_DIR = Path(tempfile.gettempdir()) / "sql-debug-env"
DB_PATH = Path(os.getenv("SQL_DEBUG_DB_PATH", DEFAULT_DB_DIR / "sql_debug_env.db"))


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def setup_database():
    """Create all test tables and populate with sample data."""
    conn = get_connection()
    cursor = conn.cursor()

    # Users table
    cursor.execute("DROP TABLE IF EXISTS users")
    cursor.execute("""
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            age INTEGER,
            email TEXT,
            city TEXT,
            created_at TEXT
        )
    """)
    cursor.executemany(
        "INSERT INTO users VALUES (?, ?, ?, ?, ?, ?)",
        [
            (1, "Alice Johnson", 29, "alice@example.com", "New York", "2023-01-10"),
            (2, "Bob Smith", 34, "bob@example.com", "Chicago", "2023-02-15"),
            (3, "Carol White", 25, "carol@example.com", "New York", "2023-03-20"),
            (4, "David Brown", 41, "david@example.com", "Houston", "2023-04-05"),
            (5, "Eva Martinez", 30, "eva@example.com", "Chicago", "2023-05-11"),
            (6, "Frank Lee", 22, "frank@example.com", "New York", "2023-06-18"),
            (7, "Grace Kim", 37, "grace@example.com", "Houston", "2023-07-22"),
            (8, "Hank Wilson", 28, "hank@example.com", "Chicago", "2023-08-30"),
        ]
    )

    # Orders table
    cursor.execute("DROP TABLE IF EXISTS orders")
    cursor.execute("""
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            user_id INTEGER,
            amount REAL,
            status TEXT,
            product TEXT,
            order_date TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    cursor.executemany(
        "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)",
        [
            (1,  1, 150.00, "completed", "Laptop Stand",    "2024-01-05"),
            (2,  1, 200.00, "completed", "Keyboard",        "2024-01-20"),
            (3,  2, 75.00,  "pending",   "Mouse",           "2024-02-10"),
            (4,  2, 500.00, "completed", "Monitor",         "2024-02-28"),
            (5,  3, 30.00,  "cancelled", "USB Hub",         "2024-03-01"),
            (6,  3, 120.00, "completed", "Headphones",      "2024-03-15"),
            (7,  4, 999.00, "completed", "Gaming Chair",    "2024-03-20"),
            (8,  5, 45.00,  "pending",   "Webcam",          "2024-04-01"),
            (9,  5, 300.00, "completed", "SSD",             "2024-04-10"),
            (10, 6, 60.00,  "completed", "Mousepad",        "2024-04-15"),
            (11, 7, 180.00, "completed", "Desk Lamp",       "2024-04-20"),
            (12, 8, 90.00,  "cancelled", "Cable Set",       "2024-04-25"),
            (13, 1, 250.00, "completed", "Microphone",      "2024-05-01"),
            (14, 4, 400.00, "pending",   "Standing Desk",   "2024-05-05"),
            (15, 6, 80.00,  "completed", "Speaker",         "2024-05-10"),
        ]
    )

    # Products table
    cursor.execute("DROP TABLE IF EXISTS products")
    cursor.execute("""
        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            name TEXT,
            category TEXT,
            price REAL,
            stock INTEGER
        )
    """)
    cursor.executemany(
        "INSERT INTO products VALUES (?, ?, ?, ?, ?)",
        [
            (1, "Laptop Stand",   "Accessories", 49.99,  100),
            (2, "Keyboard",       "Peripherals", 89.99,  50),
            (3, "Mouse",          "Peripherals", 39.99,  75),
            (4, "Monitor",        "Displays",    299.99, 30),
            (5, "USB Hub",        "Accessories", 29.99,  120),
            (6, "Headphones",     "Audio",       149.99, 40),
            (7, "Gaming Chair",   "Furniture",   399.99, 15),
            (8, "Webcam",         "Peripherals", 59.99,  60),
            (9, "SSD",            "Storage",     119.99, 80),
            (10,"Mousepad",       "Accessories", 19.99,  200),
        ]
    )

    conn.commit()
    conn.close()


def run_query(sql: str) -> Tuple[bool, Any, str]:
    """
    Execute a SQL query safely.
    Returns (success, results, error_message)
    """
    # Block dangerous commands
    forbidden = ["drop ", "delete ", "truncate ", "alter ", "insert ", "update ", "create "]
    sql_lower = sql.strip().lower()
    for cmd in forbidden:
        if sql_lower.startswith(cmd):
            return False, None, f"Forbidden command: {cmd.strip().upper()} is not allowed."

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(sql)
        rows = cursor.fetchall()
        conn.close()
        result = [dict(row) for row in rows]
        return True, result, ""
    except Exception as e:
        return False, None, str(e)


def get_schema_info() -> str:
    return """
Tables available:
  users(id, name, age, email, city, created_at)
  orders(id, user_id, amount, status, product, order_date)
    status values: 'completed', 'pending', 'cancelled'
  products(id, name, category, price, stock)
""".strip()

