import sqlite3
conn = sqlite3.connect('wechat-auth-platform/server/database.db')
# Delete old genshin inventory
conn.execute('DELETE FROM inventories WHERE id=3')
# Keep only id=4 (new delta force code)
cur = conn.execute('SELECT id, game_name, is_used, return_code FROM inventories')
for r in cur.fetchall():
    print(r)
conn.commit()
conn.close()
