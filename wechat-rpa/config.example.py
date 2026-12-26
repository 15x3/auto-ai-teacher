"""Copy to config.py only on a fresh checkout. Empty allowlists block sending."""
import os
WHITELIST_GROUPS = {}
WHITELIST_PRIVATE = []
FORBIDDEN = {"文件传输助手"}
PRIVATE_INTERVAL = (60, 180)
GROUP_INTERVAL = 30
DAILY_PRIVATE_CAP = 60
CAMPAIGN_CAP = 30
SEND_WINDOW = (450, 1320)
DEDUP_WINDOW_HOURS = 72
MAX_CONSECUTIVE_FAILS = 3
BASE = os.path.dirname(os.path.abspath(__file__))
QUEUE_DIR = os.path.join(BASE, "queues")
LOG_DIR = os.path.join(BASE, "logs")
SHOT_DIR = os.path.join(BASE, "shots")
for path in (QUEUE_DIR, LOG_DIR, SHOT_DIR):
    os.makedirs(path, exist_ok=True)
SENT_HISTORY = os.path.join(LOG_DIR, "sent_history.jsonl")
RUN_LOG = os.path.join(LOG_DIR, "rpa_log.txt")
