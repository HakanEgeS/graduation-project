import sqlite3

SORTABLE = {"name", "created_at", "price"}


def list_products(conn: sqlite3.Connection, sort_by: str, max_price: float):
    if sort_by not in SORTABLE:
        sort_by = "name"
    query = f"SELECT id, name, price FROM products WHERE price <= ? ORDER BY {sort_by}"
    return conn.execute(query, (max_price,)).fetchall()
