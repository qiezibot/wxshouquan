import sqlite3
conn = sqlite3.connect('database.db')
c = conn.cursor()

new_rc = 'wx39308a0a1bd83d22://oauth?code=***&state=deltaforce'

# Update or insert
c.execute("SELECT id FROM inventories WHERE id=4")
row = c.fetchone()
if row:
    c.execute("UPDATE inventories SET return_code=?, is_used=0 WHERE id=4", (new_rc,))
    print('Updated id=4')
else:
    c.execute('''INSERT INTO inventories (auth_code_id, auth_code, user_email, game_name, game_icon, appid, package_name, return_code, is_used, created_at, user_note)
VALUES (30, 'X23EI8TKOI352LJJ', 'test@email.cn', '三角洲行动', '', 'wxd8a4b7c2e1f3a5b7', 'com.tencent.tmgp.dfm', ?, 0, datetime('now'), '三角洲新授权')''', (new_rc,))
    print('Inserted new')

conn.commit()

c.execute("SELECT id, game_name, package_name, return_code, is_used FROM inventories ORDER BY id DESC LIMIT 1")
row = c.fetchone()
print(f'Result: [{row[0]}] {row[1]} pkg={row[2]} rc={str(row[3])[:40]} used={row[4]}')
conn.close()
