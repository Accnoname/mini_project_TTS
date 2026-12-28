import logging
import os
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from services.sync import SyncBusy, run_sync

logger = logging.getLogger("worker")


def scheduled_sync():
    try:
        run_sync()
    except SyncBusy:
        logger.info("Skipped scheduled sync: another job is running")


def build_scheduler():
    timezone = os.getenv("SYNC_TIMEZONE", "Asia/Ho_Chi_Minh")
    scheduler = BlockingScheduler(timezone=timezone)
    scheduler.add_job(scheduled_sync, CronTrigger(hour=int(os.getenv("SYNC_HOUR", "2")), minute=0, timezone=timezone),
                      id="daily_products", max_instances=1, coalesce=True, misfire_grace_time=3600)
    return scheduler


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    build_scheduler().start()
