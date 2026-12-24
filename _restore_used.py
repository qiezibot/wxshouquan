import sys
sys.path.insert(0, r'C:\Users\lfy20\.openclaw\workspace\wechat-auth-platform\server')
from app_factory import create_app
from models import db, Inventory
import random, urllib.request, json

app = create_app()
app.app_context().push()

refs = ['2','3','4']
items = Inventory.query.filter(Inventory.id>=30, Inventory.id<=52).all()
print(f'Found {len(items)} items to restore...')

for i in items:
    i.is_used = False
    i.used_time = None
    ref = random.choice(refs)
    data = json.dumps({'ref': ref, 'app_id': 'wx39308a0a1bd83d22'}).encode()
    req = urllib.request.Request('http://127.0.0.1:8000/wxapp/getCode', data=data, headers={'Content-Type':'application/json'})
    try:
        resp = urllib.request.urlopen(req, timeout=15)
        result = json.loads(resp.read().decode())
        if result.get('code') == 0:
            code = result['data']['result']['code']
            i.return_code = 'wx39308a0a1bd83d22://oauth?code=' + code + '&state=deltaforce'
            print(f'  id={i.id} OK')
        else:
            print(f'  id={i.id} FAIL getCode')
    except Exception as e:
        print(f'  id={i.id} ERROR {e}')

db.session.commit()
print('Done!')
