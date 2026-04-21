"""Main loop scheduler — runs 7x24, polls GitHub Issues, dispatches to workers."""
import json
import logging
import sys
import time
from pathlib import Path

from orchestrator import Orchestrator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("scheduler")


def load_config(path: str = "config.json") -> dict:
    p = Path(path)
    if not p.exists():
        log.error("Config not found: %s", path)
        sys.exit(1)
    return json.loads(p.read_text())


def run(config_path: str = "config.json"):
    config = load_config(config_path)
    orch = Orchestrator(config)
    interval = config.get("poll_interval", 60)

    log.info("Agent Swarm started | repo=%s | workers=%s | interval=%ds",
             config["repo"], config["workers"], interval)

    while True:
        try:
            orch.run_cycle()
        except KeyboardInterrupt:
            log.info("Shutting down gracefully.")
            break
        except Exception as e:
            log.exception("Cycle error: %s", e)

        try:
            time.sleep(interval)
        except KeyboardInterrupt:
            log.info("Shutting down gracefully.")
            break


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Agent Swarm Scheduler")
    parser.add_argument("-c", "--config", default="config.json", help="Config file path")
    args = parser.parse_args()
    run(args.config)


if __name__ == "__main__":
    main()
