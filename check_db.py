import sqlite3
conn = sqlite3.connect('C:/Users/lfy20/.openclaw/workspace/wechat-auth-platform/server/database.db')
c = conn.cursor()
c.execute('SELECT auth_code, count(*) FROM inventories GROUP BY auth_code')
rows = c.fetchall()
print('Stock count per auth_code:')
for r in rows:
    print('  %s -> %d' % (r[0], r[1]))
c.execute('SELECT id, auth_code, inventory_count FROM auth_codes')
print()
print('auth_codes inventory_count:')
for r in c.fetchall():
    print('  %d: %s -> %d' % r)
c.execute('SELECT id, auth_code, game_name, is_used FROM inventories')
print()
print('All inventories:')
for r in c.fetchall():
    print('  %s' % (r,))
conn.close()
