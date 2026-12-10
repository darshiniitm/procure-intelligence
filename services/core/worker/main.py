import logging
import socket
import time

from core.config import get_settings
from core.db.heartbeat import beat

log = logging.getLogger("worker")


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    worker_id = socket.gethostname()
    interval = get_settings().heartbeat_interval_s
    while True:
        try:
            beat(worker_id)
        except Exception:
            log.exception("heartbeat failed")
        time.sleep(interval)


if __name__ == "__main__":
    main()
