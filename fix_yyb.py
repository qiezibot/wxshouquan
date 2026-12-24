with open('C:/Users/lfy20/.openclaw/workspace/wechat-auth-platform/server/routes/api.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix yyb response parsing
old = "        result = r.json()\n        if result.get('errMsg') == 'login:ok' and result.get('code'):\n            code = result['code']"
new = "        result = r.json()\n        data = result.get('data', {})\n        inner = data.get('result', {})\n        if inner.get('errMsg') == 'login:ok' and inner.get('code'):\n            code = inner['code']"
content = content.replace(old, new)

with open('C:/Users/lfy20/.openclaw/workspace/wechat-auth-platform/server/routes/api.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('OK')
