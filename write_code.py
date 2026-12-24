import sqlite3

conn = sqlite3.connect("database.db")
cur = conn.cursor()

# Show tables
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
print("Tables:", cur.fetchall())

# Show inventory table schema
cur.execute("PRAGMA table_info(user_inventory)")
print("\nuser_inventory columns:")
for row in cur.fetchall():
    print(" ", row)

# Insert the new code for 三角洲行动
# Get the auth_code_id for 三角洲行动
cur.execute("SELECT id, auth_code FROM auth_codes WHERE game_name='三角洲行动'")
rows = cur.fetchall()
print("\n三角洲行动 auth codes:")
for row in rows:
    print(" ", row)

# Insert into inventory
# Game: 三角洲行动, code: 0210hTkl2jw39i4Q0sol27T7Nw20hTk4
import json
import datetime

now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# Get auth_code_id for 三角洲行动 (X23EI8TKOI352LJJ)
cur.execute("SELECT id FROM auth_codes WHERE auth_code='X23EI8TKOI352LJJ'")
result = cur.fetchone()
if result:
    auth_code_id = result[0]
    print(f"\nAuth code id: {auth_code_id}")
    
    # Insert - using the fields I know
    # user_inventory: id, auth_code_id, email, game_name, appid, return_code, created_at, is_used, ...
    # Need to see what game info to use
    cur.execute("SELECT appid, appid_url, package_name FROM private_games WHERE game_name='三角洲行动'")
    game = cur.fetchone()
    print(f"\nGame info: {game}")
    
    if game:
        appid = game[0]
        url = game[1]
        pkg = game[2]
        
        cur.execute("""
            INSERT INTO user_inventory 
            (auth_code_id, email, game_name, appid, return_code, created_at, is_used, user_email)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            auth_code_id,
            "l202200@email.cn",
            "三角洲行动",
            appid,
            "0210hTkl2jw39i4Q0sol27T7Nw20hTk4",
            now,
            0,
            "l202200@email.cn"
        ))
        conn.commit()
        print("Inserted successfully!")
        
        # Verify
        cur.execute("SELECT id, auth_code_id, game_name, return_code, is_used FROM user_inventory ORDER BY id DESC LIMIT 5")
        print("\nLatest inventory entries:")
        for row in cur.fetchall():
            print(" ", row)

conn.close()
