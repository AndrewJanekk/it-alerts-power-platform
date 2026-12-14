"""IT Alerts monitor.

Pings a list of hosts and sends an alert to an Azure Logic App (HTTP trigger)
when a host goes down or comes back up. The Logic App writes the alert to the
SharePoint list "Alerts", which the IT Alerts Power App displays.

Usage:
    python monitor.py --once        # single check of all hosts
    python monitor.py               # loop every INTERVAL_SECONDS
    python monitor.py --dry-run     # print alerts instead of sending them
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = BASE_DIR / "state.json"
HOSTS_FILE = BASE_DIR / "hosts.json"


def load_hosts() -> list[dict]:
    with HOSTS_FILE.open(encoding="utf-8") as f:
        return json.load(f)


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def ping(address: str, timeout_s: int = 2) -> bool:
    """Return True if the host answers one ICMP echo request."""
    if platform.system() == "Windows":
        cmd = ["ping", "-n", "1", "-w", str(timeout_s * 1000), address]
    elif platform.system() == "Darwin":
        cmd = ["ping", "-c", "1", "-t", str(timeout_s), address]
    else:
        cmd = ["ping", "-c", "1", "-W", str(timeout_s), address]
    try:
        result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except FileNotFoundError:
        sys.exit("The 'ping' command is not available on this system.")
    return result.returncode == 0


def build_alert(host: dict, is_up: bool) -> dict:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    if is_up:
        return {
            "title": f"{host['name']} back online",
            "device": host["name"],
            "severity": "low",
            "message": f"{host['address']} responds to ping again ({now})",
        }
    return {
        "title": f"{host['name']} down",
        "device": host["name"],
        "severity": host.get("severity", "high"),
        "message": f"{host['address']} does not respond to ping ({now})",
    }


def send_alert(url: str, alert: dict, dry_run: bool) -> None:
    if dry_run:
        print("[dry-run] would send:", json.dumps(alert, ensure_ascii=False))
        return
    response = requests.post(url, json=alert, timeout=15)
    response.raise_for_status()
    print(f"sent: {alert['title']} (HTTP {response.status_code})")


def check_all(url: str, dry_run: bool) -> None:
    hosts = load_hosts()
    state = load_state()
    for host in hosts:
        is_up = ping(host["address"])
        was_up = state.get(host["name"], True)  # unknown host = assume it was up
        print(f"{host['name']:<12} {host['address']:<16} {'UP' if is_up else 'DOWN'}")
        if is_up != was_up:  # alert only on a state change, not every loop
            try:
                send_alert(url, build_alert(host, is_up), dry_run)
            except requests.RequestException as exc:
                print(f"error sending alert for {host['name']}: {exc}", file=sys.stderr)
                continue  # keep old state so the alert is retried next loop
        state[host["name"]] = is_up
    save_state(state)


def main() -> None:
    load_dotenv(BASE_DIR / ".env")
    parser = argparse.ArgumentParser(description="Ping hosts and send alerts to a Logic App")
    parser.add_argument("--once", action="store_true", help="run a single check and exit")
    parser.add_argument("--dry-run", action="store_true", help="print alerts instead of sending")
    args = parser.parse_args()

    url = os.getenv("LOGIC_APP_URL", "")
    if not url and not args.dry_run:
        sys.exit("LOGIC_APP_URL is not set. Copy .env.example to .env and paste the trigger URL.")
    interval = int(os.getenv("INTERVAL_SECONDS", "60"))

    while True:
        check_all(url, args.dry_run)
        if args.once:
            break
        time.sleep(interval)


if __name__ == "__main__":
    main()
