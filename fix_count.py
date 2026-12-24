# Fix inventory_count to real-time count
with open('C:/Users/lfy20/.openclaw/workspace/wechat-auth-platform/server/routes/api.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Change line: from models import AuthCode -> from models import AuthCode, Inventory
old1 = "    from models import AuthCode\n    query = AuthCode.query.filter_by(user_email=user_email)"
new1 = "    from models import AuthCode, Inventory\n    query = AuthCode.query.filter_by(user_email=user_email)"
content = content.replace(old1, new1)

# Change inventory_count from field to real-time count
old2 = "            'inventory_count': c.inventory_count,"
new2 = "            'inventory_count': Inventory.query.filter_by(auth_code=c.auth_code).count(),"
# Only replace the first occurrence (in auth_codes list)
idx = content.find(old2)
if idx >= 0:
    content = content[:idx] + new2 + content[idx+len(old2):]

with open('C:/Users/lfy20/.openclaw/workspace/wechat-auth-platform/server/routes/api.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('OK')
