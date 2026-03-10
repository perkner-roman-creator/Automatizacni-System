import sqlite3

DB_PATH = "automation.db"

PRODUCT_UPDATES = [
    ("D\u00edl podvozku C-100", "C-100"),
    ("Hydraulick\u00fd lis HP-500", "HP-500"),
    ("Robotick\u00e9 rameno RR-3", "RR-3"),
]

CUSTOMER_UPDATES = [
    ("Z\u00e1kazn\u00edk A", "Customer A"),
    ("Z\u00e1kazn\u00edk B", "Customer B"),
    ("Z\u00e1kazn\u00edk C", "Customer C"),
    ("Z\u00e1kazn\u00edk D", "Customer D"),
]

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
try:
    for name, code in PRODUCT_UPDATES:
        cur.execute("UPDATE work_orders SET product_name=? WHERE product_code=?", (name, code))
        cur.execute("UPDATE production_plans SET product_name=? WHERE product_code=?", (name, code))
    for new_name, old_name in CUSTOMER_UPDATES:
        cur.execute("UPDATE work_orders SET customer=? WHERE customer=?", (new_name, old_name))
    conn.commit()
    print("Updated product names")
finally:
    conn.close()
