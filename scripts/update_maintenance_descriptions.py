import sqlite3

DB_PATH = "automation.db"

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
try:
    cur.execute(
        "UPDATE maintenance_tasks SET description=REPLACE(description, 'Udrzba', 'Údržba') "
        "WHERE description LIKE 'Udrzba %'"
    )
    cur.execute(
        "UPDATE maintenance_tasks SET notes=REPLACE(notes, 'Pravidelna', 'Pravidelná') "
        "WHERE notes LIKE 'Pravidelna %'"
    )
    conn.commit()
    print("Updated maintenance descriptions")
finally:
    conn.close()
