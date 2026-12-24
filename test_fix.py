import requests
s = requests.Session()
s.post('http://127.0.0.1:99/login', json={'email':'test@email.cn','password':'123456'})

# 1. 不带 ref，应该自动选账号 id=2
r1 = s.post('http://127.0.0.1:99/api/fetch_code_yyb', json={
    'auth_code_id': 3,
    'game_name': '三角洲行动'
})
print(f'Without ref: {r1.json().get("success")} => code={r1.json().get("code","-")[:20]}')

# 2. 带 ref=2
r2 = s.post('http://127.0.0.1:99/api/fetch_code_yyb', json={
    'auth_code_id': 3,
    'game_name': '三角洲行动',
    'ref': '2'
})
print(f'With ref=2: {r2.json().get("success")} => code={r2.json().get("code","-")[:20]}')
