import sqlite3

conn = sqlite3.connect("database.db")
cur = conn.cursor()

# Check all tables schemas
for table in ['users', 'auth_codes', 'private_games', 'inventories', 'auth_sessions', 'cards']:
    cur.execute(f"PRAGMA table_info({table})")
    cols = cur.fetchall()
    print(f"\n{table}:")
    for col in cols:
        print(" ", col)

# Check auth_codes content  
print("\n\nauth_codes:")
cur.execute("SELECT * FROM auth_codes")
for row in cur.fetchall():
    print(" ", row)

print("\n\ninventories:")
cur.execute("SELECT * FROM inventories")
for row in cur.fetchall():
    print(" ", row)

print("\n\nprivate_games:")
cur.execute("SELECT * FROM private_games")
for row in cur.fetchall():
    print(" ", row)

conn.close()
