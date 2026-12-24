import sys; sys.path.insert(0, 'C:/Users/lfy20/.openclaw/workspace/wechat-auth-platform/server')
from app_factory import create_app, db
from models import User
import hashlib
app = create_app()
with app.app_context():
    u = User.query.filter_by(email='test@email.cn').first()
    if u:
        print('stored password:', u.password[:40])
        pw = 'I0y50yll'
        h = hashlib.sha256(pw.encode()).hexdigest()
        print('sha256 of I0y50yll:', h[:40])
        print('match:', u.password == h)
        test = '123456'
        print('sha256 of 123456:', hashlib.sha256(test.encode()).hexdigest()[:40])
        # Also check with set_password
        print('check_password(I0y50yll):', u.check_password('I0y50yll'))
        print('check_password(123456):', u.check_password('123456'))
