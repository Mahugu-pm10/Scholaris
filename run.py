"""
Entry point for Scholaris - AI Academic Advisory Agent.

Usage:
    python run.py

Then open http://127.0.0.1:5001 in a web browser.
"""

import os

from backend.app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    print(f"\n  Scholaris is running at http://127.0.0.1:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=debug)
