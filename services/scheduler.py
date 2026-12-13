
import time
import logging
import argparse

from pathlib import Path
from logging.handlers import RotatingFileHandler

from services.telemetry import run_monitoring_cycle
from database.live_queries import write_heartbeat


# ==========================================
# CONFIGURATION
# ==========================================

DEFAULT_INTERVAL = 30

BASE_DIR = Path(__file__).resolve().parent.parent

LOG_DIR = BASE_DIR / "logs"

LOG_FILE = LOG_DIR / "monitor.log"


# ==========================================
# APPLICATION LOGGING
# ==========================================

def configure_logging():

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("SENTINEL")

    logger.setLevel(logging.INFO)
    logger.propagate = False

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s UTC | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    formatter.converter = time.gmtime

    console_handler = logging.StreamHandler()

    console_handler.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8"
    )

    file_handler.setFormatter(formatter)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger


# ==========================================
# SAFE HEARTBEAT PUBLISHING
# ==========================================

def publish_heartbeat(logger, status, interval):

    try:

        write_heartbeat(status, interval)

    except Exception:

        logger.exception(
            "Unable to publish worker heartbeat."
        )


# ==========================================
# MONITORING SCHEDULER
# ==========================================

def start_scheduler(interval=DEFAULT_INTERVAL, max_cycles=None):

    logger = configure_logging()

    cycle_count = 0

    failed_cycles = 0

    logger.info("SENTINEL monitoring service started.")

    logger.info("Monitoring interval: %s seconds", interval)

    publish_heartbeat(logger, "Starting", interval)

    try:

        while max_cycles is None or cycle_count < max_cycles:

            cycle_count += 1

            start_time = time.monotonic()

            logger.info(
                "Starting monitoring cycle #%s",
                cycle_count
            )

            try:

                records = run_monitoring_cycle()

                if not records:
                    raise RuntimeError(
                        "No registered services found."
                    )

                healthy = sum(
                    r["health_status"] == "Healthy"
                    for r in records
                )

                degraded = sum(
                    r["health_status"] == "Degraded"
                    for r in records
                )

                critical = sum(
                    r["health_status"] == "Critical"
                    for r in records
                )

                elapsed = time.monotonic() - start_time

                logger.info(
                    "Cycle #%s completed | "
                    "Services: %s | "
                    "Healthy: %s | "
                    "Degraded: %s | "
                    "Critical: %s | "
                    "Duration: %.2fs",
                    cycle_count,
                    len(records),
                    healthy,
                    degraded,
                    critical,
                    elapsed
                )

                for record in records:

                    if record["health_status"] == "Critical":

                        logger.warning(
                            "Critical service detected: %s | "
                            "Latency: %s ms | Error: %s",
                            record["service_name"],
                            record["latency_ms"],
                            record["error_message"] or
                            "Critical latency threshold exceeded"
                        )

                publish_heartbeat(
                    logger, "Running", interval
                )

            except Exception:

                failed_cycles += 1

                logger.exception(
                    "Monitoring cycle #%s failed.",
                    cycle_count
                )

                publish_heartbeat(
                    logger, "Error", interval
                )

                logger.info(
                    "Monitoring will retry on the next cycle."
                )

            if max_cycles is not None and cycle_count >= max_cycles:
                break

            logger.info(
                "Next monitoring cycle in %s seconds.",
                interval
            )

            time.sleep(interval)

    except KeyboardInterrupt:

        logger.info("Shutdown requested by operator.")

    finally:

        publish_heartbeat(
            logger, "Stopped", interval
        )

        logger.info(
            "Monitoring service stopped. "
            "Cycles attempted: %s | Failed cycles: %s",
            cycle_count,
            failed_cycles
        )

        logging.shutdown()

    return 1 if failed_cycles else 0


# ==========================================
# COMMAND LINE INTERFACE
# ==========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="SENTINEL Monitoring Scheduler"
    )

    parser.add_argument(
        "--interval",
        type=int,
        default=DEFAULT_INTERVAL
    )

    parser.add_argument(
        "--cycles",
        type=int,
        default=None
    )

    args = parser.parse_args()

    if args.interval < 1:
        parser.error("Interval must be at least 1 second.")

    if args.cycles is not None and args.cycles < 1:
        parser.error("Cycles must be at least 1.")

    raise SystemExit(
        start_scheduler(
            interval=args.interval,
            max_cycles=args.cycles
        )
    )
