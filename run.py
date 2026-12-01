import sys
import os
import threading

# Force UTF-8 encoding for stdout/stderr to avoid emoji crashes on Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

from src import create_app
from src.config.settings import Config

app = create_app()


def warm_up():
    """Load the embedding model and the index now, so the first patient does not wait for them."""
    try:
        from src.modules.retrieval.retrieve import retrieve
        retrieve("warm up")
        app.logger.info("Guideline retrieval is ready")
    except Exception as e:
        app.logger.error(f"Guideline retrieval is NOT available, cases will be triaged without it: {e}")


if __name__ == "__main__":
    threading.Thread(target=warm_up, daemon=True).start()
    from src.modules.whatsapp.keep_awake import start_in_background as keep_awake
    keep_awake()
    if Config.WHATSAPP_PROVIDER == "greenapi":
        from src.modules.whatsapp.greenapi import start_in_background as start_greenapi
        start_greenapi()
    elif Config.WAWP_POLL:
        from src.modules.whatsapp.poller import start_in_background
        start_in_background()
    # Debug mode is off by default: its debugger must never be reachable through a public tunnel.
    # The reloader stays off to prevent restart loops on file access.
    app.run(debug=Config.FLASK_DEBUG, use_reloader=False, host=Config.HOST, port=Config.PORT)
