with open('C:/Users/lfy20/.openclaw/workspace/wechat-auth-platform/server/routes/api.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace all timeout=5 with timeout=20 (for Railway cold start)
content = content.replace('timeout=5)', 'timeout=20)')
content = content.replace('timeout=5,', 'timeout=20,')
content = content.replace('timeout=3)', 'timeout=10)')

with open('C:/Users/lfy20/.openclaw/workspace/wechat-auth-platform/server/routes/api.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('OK')
