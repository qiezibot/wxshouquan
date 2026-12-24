import requests
s = requests.Session()
s.post('http://127.0.0.1:99/login', json={
    'email': 'lfy202301@gmail.com',
    'password': 'WxAuth2024!'
})

r = s.get('http://127.0.0.1:99/api/games')
games = r.json().get('games', [])
for g in games:
    print(str(g['id']) + ': ' + g['name'])

r2 = s.get('http://127.0.0.1:99/api/auth_codes')
codes = r2.json().get('auth_codes', [])
for c in codes:
    print(str(c['id']) + ': ' + c['auth_code'] + ' game=' + str(c.get('game_name', '')))
