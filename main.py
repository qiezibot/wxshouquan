"""Compatibility entry point: Railway/nixpacks may default to `python main.py`."""
from app_factory import create_app
import os

app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 8000)), debug=False, use_reloader=False)
