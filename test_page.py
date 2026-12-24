import requests, sys
sys.stdout.reconfigure(encoding='utf-8')
s = requests.Session()
s.post('http://127.0.0.1:99/login', json={'email':'test@email.cn','password':'123456'})
r = s.get('http://127.0.0.1:99/yyb_accounts')
html = r.text
checks = ['refreshList', '暂无账号', 'RubpzNclo', 'owNAX6kSYYHl', '获取Code']
for c in checks:
    ok = c in html
    print(f'  {"OK" if ok else "MISS"} {c}')
