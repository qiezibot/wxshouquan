import sqlite3, datetime

conn = sqlite3.connect("database.db")
cur = conn.cursor()

now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# The APK expects: appid://oauth?code=CODE&state=STATE
appid = "wx39308a0a1bd83d22"
code_value = "0210hTkl2jw39i4Q0sol27T7Nw20hTk4"
return_code = f"{appid}://oauth?code={code_value}&state=deltaforce"

print(f"Will insert return_code: {return_code}")

# Fix inventory id=4 to use the correct format
cur.execute("UPDATE inventories SET appid=?, return_code=? WHERE id=4", 
    (appid, f"{appid}://oauth?code=091Bg00w3JwEt738sY3w3E1Xcb2Bg00c&state=deltaforce"))
print(f"Updated id=4: {cur.rowcount} row(s)")

# Fix inventory id=6 with the proper format
cur.execute("UPDATE inventories SET appid=?, return_code=? WHERE id=6",
    (appid, return_code))
print(f"Updated id=6: {cur.rowcount} row(s)")

conn.commit()

# Verify
cur.execute("SELECT id, appid, return_code, is_used FROM inventories ORDER BY id DESC LIMIT 5")
for row in cur.fetchall():
    print(" ", row)

conn.close()
