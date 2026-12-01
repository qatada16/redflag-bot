"""Keep a free Render instance from going to sleep by visiting its own public URL.

Render puts a free web service to sleep after 15 minutes without inbound traffic, and a sleeping
service only wakes for some callers: requests from cron-job.org's servers get a "waking up" page
instead, so an outside pinger can't bring the bot back once it has slept. A request from the bot to
its own public address goes through Render's front door like any visitor, so the bot keeps itself
awake for as long as it runs.

The URL is KEEP_AWAKE_URL, or RENDER_EXTERNAL_URL (set by Render) plus the health path. With
neither set (local runs, tests) nothing starts.
"""

from __future__ import annotations

import logging
import os
import threading

import requests

logger = logging.getLogger(__name__)

HEALTH_PATH = "/whatsapp/health"
INTERVAL_MIN = 10          # well inside Render's 15 idle minutes
TIMEOUT_S = 60             # a cold start takes about 50 seconds


def target_url() -> str | None:
    explicit = os.getenv("KEEP_AWAKE_URL", "").strip()
    if explicit:
        return explicit
    external = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
    return external + HEALTH_PATH if external else None


def ping(url: str) -> bool:
    try:
        response = requests.get(url, timeout=TIMEOUT_S, headers={"User-Agent": "redflag-bot keep-awake"})
        return response.ok
    except requests.RequestException as error:
        logger.warning(f"Keep-awake ping failed: {type(error).__name__}")
        return False


def _loop(url: str, stop: threading.Event) -> None:
    while not stop.wait(INTERVAL_MIN * 60):
        if not ping(url):
            logger.warning("Keep-awake ping did not get OK")


def start_in_background(stop: threading.Event | None = None) -> threading.Thread | None:
    url = target_url()
    if not url:
        return None
    logger.info(f"Keep-awake: visiting {url} every {INTERVAL_MIN} minutes")
    thread = threading.Thread(target=_loop, args=(url, stop or threading.Event()), daemon=True)
    thread.start()
    return thread
