import sqlite3

conn = sqlite3.connect('automation.db')
cursor = conn.cursor()

# Překlad názvů a typů strojů do češtiny
updates = [
    (1, 'CNC Fréza 1', 'CNC', 'Sektor B'),
    (2, 'CNC Soustruh 1', 'CNC', 'Sektor B'),
    (3, 'Svářečka 1', 'Svařování', 'Sektor C'),
    (4, 'Montážní linka 1', 'Montáž', 'Sektor D'),
    (5, 'Testovací stroj', 'Testování', 'Sektor A')
]

for machine_id, name, machine_type, location in updates:
    cursor.execute("UPDATE machines SET name = ?, type = ?, location = ? WHERE id = ?", 
                   (name, machine_type, location, machine_id))
    print(f'✅ Machine ID {machine_id} → {name} ({machine_type}) - {location}')

conn.commit()
conn.close()
print('\n✅ Všechny stroje přeloženy do češtiny!')
