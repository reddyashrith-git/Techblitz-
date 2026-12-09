import os

from backend.app import app, create_app


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5050))
    print(f"Starting TECHBLITZ platform on http://127.0.0.1:{port}")
    app.run(host='0.0.0.0', port=port, debug=False)
