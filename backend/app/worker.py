"""
The notification worker: one process that (1) runs the daily scan at the configured business time, catching up after a missed run,
and (2) delivers queued emails with retry. Run it next to the API:  python -m app.worker
"""

import logging
import time

from . import notify
from .db import Base, SessionLocal, engine

log = logging.getLogger("northstar.worker")


def tick() -> dict:
    with SessionLocal() as db:
        scanned = notify.scheduled_scan(db)
    with SessionLocal() as db:
        sent = notify.deliver_due(db)
    if scanned or sent["claimed"]:
        log.info("scan=%s delivery=%s", scanned, sent)
    return {"scan": scanned, "delivery": sent}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    Base.metadata.create_all(engine)
    log.info("notification worker started")
    while True:
        try:
            tick()
        except Exception:  # a failed tick must not stop the worker
            log.exception("worker tick failed")
        time.sleep(30)


if __name__ == "__main__":
    main()
