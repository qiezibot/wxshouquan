import sqlite3
conn = sqlite3.connect('C:\\Users\\lfy20\\.openclaw\\workspace\\wechat-auth-platform\\server\\database.db')
cur = conn.execute('PRAGMA table_info(auth_codes)')
cols = [row[1] for row in cur.fetchall()]
print('Columns:', cols)
if 'game_name' not in cols:
    conn.execute("ALTER TABLE auth_codes ADD COLUMN game_name VARCHAR(128) DEFAULT ''")
    conn.commit()
    print('Added game_name column')
else:
    print('game_name already exists')
conn.close()
