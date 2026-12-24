import requests, sys
sys.stdout.reconfigure(encoding='utf-8')
r = requests.get('http://127.0.0.1:99/test_accts')
print(f'test_accts: status={r.status_code} len={len(r.text)}')
r2 = requests.get('http://127.0.0.1:99/yyb_accounts')
print(f'yyb_accts: status={r2.status_code} len={len(r2.text)}')
print(f'暂无账号 in body: {"暂无账号" in r2.text}')
print(f'RubpzNclo in body: {"RubpzNclo" in r2.text}')
