"""Port 8000 fixed server entry (Railway-free, avoids $PORT interpolation issues)."""
from app_factory import create_app
import os

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT') or 8000)
    print('[start] binding', port, flush=True)
    app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False, threaded=True)
