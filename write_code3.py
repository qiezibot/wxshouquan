import sqlite3, datetime

conn = sqlite3.connect("database.db")
cur = conn.cursor()

now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# Use the yyb-generated code
return_code = "0210hTkl2jw39i4Q0sol27T7Nw20hTk4"
appid = "wx39308a0a1bd83d22"
pkg = "com.tencent.tmgp.dfm"

# Insert into inventories
cur.execute("""
    INSERT INTO inventories 
    (auth_code_id, auth_code, user_email, game_name, game_icon, appid, package_name, return_code, user_note, is_used, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""", (
    1,  # auth_code_id for X23EI8TKOI352LJJ
    "X23EI8TKOI352LJJ",
    "test@email.cn",
    "三角洲行动",
    "",
    appid,
    pkg,
    return_code,
    "YYB自动获取-真实code",
    0,
    now
))
conn.commit()
print("Inserted new inventory entry!")

# Verify
cur.execute("SELECT id, auth_code, game_name, return_code, is_used FROM inventories ORDER BY id DESC LIMIT 5")
print("\nLatest entries:")
for row in cur.fetchall():
    print(" ", row)

conn.close()
