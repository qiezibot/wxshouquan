import requests
s = requests.Session()
s.post('http://127.0.0.1:99/login', json={'email':'test@email.cn','password':'123456'})

# 测试 yyb_qr
r1 = s.post('http://127.0.0.1:99/api/yyb_qr')
d1 = r1.json()
print(f'yyb_qr: success={d1.get("success")}, has_image={"image" in d1}, session_id={d1.get("session_id","")[:20]}')

# 测试 yyb_accounts
r2 = s.get('http://127.0.0.1:99/api/yyb_accounts')
d2 = r2.json()
print(f'yyb_accounts: success={d2.get("success")}, count={len(d2.get("data", []))}')
for a in d2.get('data', []):
    print(f'  id={a["id"]} nickname={a.get("nickname","")} status={a.get("status","")}')
