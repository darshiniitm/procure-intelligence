import asyncio
import logging
import socket
import threading
import time

from core.config import get_settings
from core.db.heartbeat import beat
from core.queue import QUEUE, make_app
from worker.tasks import register

log = logging.getLogger("worker")


def _heartbeat_loop() -> None:
    worker_id = socket.gethostname()
    interval = get_settings().heartbeat_interval_s
    while True:
        try:
            beat(worker_id)
        except Exception:
            log.exception("heartbeat failed")
        time.sleep(interval)


async def _run() -> None:
    app = make_app("worker")
    register(app)
    async with app.open_async():
        await app.run_worker_async(queues=[QUEUE], wait=True, install_signal_handlers=True)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    threading.Thread(target=_heartbeat_loop, daemon=True).start()
    asyncio.run(_run())


if __name__ == "__main__":
    main()
