import os
import sys
import threading
import webbrowser
from pathlib import Path

from waitress import serve

from .app import create

os.umask(0o077)
port = int(os.getenv("PAPERPAL_PORT", "8765"))
default = Path.home() / ".paperpal"
if sys.platform == "darwin" and not default.exists():
    default = Path.home() / "Library/Application Support/Paperpal"
app = create(
    os.getenv("PAPERPAL_HOME", default),
    port,
    sender_only=os.getenv("PAPERPAL_SENDER_ONLY") == "1",
    label=os.getenv("PAPERPAL_LABEL", ""),
)
threading.Thread(target=app.listener, daemon=True).start()
url = f"http://127.0.0.1:{port}/"
print(url, flush=True)
if not os.getenv("PAPERPAL_HEADLESS"):
    threading.Timer(1, webbrowser.open, args=(url,)).start()
serve(app, host="127.0.0.1", port=port, max_request_body_size=13 * 1024 * 1024)
