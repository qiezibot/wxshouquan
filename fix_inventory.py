with open('C:/Users/lfy20/.openclaw/workspace/wechat-auth-platform/server/routes/api.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the exact position
idx = content.find('def manual_add_inventory')
# Find the specific lines to replace
old_start = '    data = request.get_json()\n    if not data:\n        return jsonify'
new_start = '    if request.is_json:\n        data = request.get_json()\n    else:\n        data = request.form.to_dict()\n    if not data:\n        return jsonify'

content = content.replace(old_start, new_start)

# Verify
if new_start in content:
    with open('C:/Users/lfy20/.openclaw/workspace/wechat-auth-platform/server/routes/api.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print('SUCCESS')
else:
    print('FAIL - checking escaped version...')
    # Try escaped
    old_start_e = '    data = request.get_json()\n    if not data:\n        return jsonify({\'success\': False, \'message\': \'\\u8bf7\\u63d0\\u4f9b\\u53c2\\u6570\'})'
    print('Escaped version found:', old_start_e in content)
