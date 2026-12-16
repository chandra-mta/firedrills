#!/usr/bin/env python3
"""
Send the advance notice for upcoming MTA firedrills to sot_yellow_alert.

The firedrill schedule is read from the crontab of the user running this script
(``crontab -l``), so the crontab is the only place the schedule is defined.
Intended to run from that same crontab every Monday:

    0 9 * * 1 /proj/sot/ska3/flight/bin/python3 /data/mta4/Script/firedrills/firedrill_reminder.py

On each run the script finds the firedrill_*.pl lines that will fire in the next
seven days (evaluating the cron fields and any ``[ "$(date +\\%u)" -eq N ]`` check)
and sends one notice per drill day. If no drill falls in that window it sends nothing.

Cron fields are expected to be numeric (no month/day names, no @-keywords). The list
and email heading for each script come from FIREDRILLS below; scripts not listed there
(e.g. firedrill_cfa_mtadude.pl) are not announced.
"""

import argparse
import datetime
import getpass
import itertools
import re
import smtplib
import socket
import subprocess
import sys
from dataclasses import dataclass
from email.message import EmailMessage
from zoneinfo import ZoneInfo

DEFAULT_TO = "sot_yellow_alert@cfa.harvard.edu"
DEFAULT_SMTP = "localhost"
TIMEZONE = ZoneInfo("America/New_York")

#: Days ahead (including today) searched for drills on a normal run.
WINDOW_DAYS = 7
#: How far ahead --force (and the dry-run "next drill" hint) looks.
HORIZON_DAYS = 731

#: Announced firedrill scripts: script name -> (distribution list, email heading).
FIREDRILLS = {
    "firedrill_cfa_red.pl": ("sot_red_alert@cfa", "@cfa"),
    "firedrill_cfa_yellow.pl": ("sot_yellow_alert@cfa", "@cfa"),
    "firedrill_cfa_safemode.pl": ("sot_safemode_alert@cfa", "@cfa"),
    "firedrill_cfa_ace.pl": ("sot_ace_alert@cfa", "@cfa"),
    "firedrill_ipa_red.pl": ("sot_red_alert@ipa", "@ipa"),
    "firedrill_ipa_yellow.pl": ("sot_yellow_alert@ipa", "@ipa"),
    "firedrill_ipa_safemode.pl": ("sot_safemode_alert@ipa", "@ipa"),
    "firedrill_ipa_occ_red.pl": ("occ_red_alert@ipa", "OCC/MP"),
    "firedrill_cfa_replan_alerts.pl": ("replan_alerts@cfa", "OCC/MP"),
}

FIREDRILL_RE = re.compile(r"(firedrill_\w+\.pl)\b")
WEEKDAY_GUARD_RE = re.compile(r'\[\s*"?\$\(date \+\\?%u\)"?\s+-eq\s+([1-7])\s*\]')


class CrontabError(Exception):
    pass


def parse_field(field, lo, hi):
    """Expand one numeric cron field (``*``, ``*/2``, ``1-7``, ``1,3,5`` ...) to a set."""
    values = set()
    for part in field.split(","):
        rng, _, step = part.partition("/")
        step = int(step) if step else 1
        if rng == "*":
            start, end = lo, hi
        else:
            a, _, b = rng.partition("-")
            start = int(a)
            end = int(b) if b else (hi if step > 1 else start)
        if step < 1 or not (lo <= start <= end <= hi):
            raise CrontabError(f"field {field!r} is outside {lo}-{hi}")
        values.update(range(start, end + 1, step))
    return values


@dataclass
class Drill:
    minutes: set
    hours: set
    doms: set
    months: set
    dows: set            # cron numbering, Sunday = 0
    dom_star: bool
    dow_star: bool
    guard_isodow: int    # N from [ "$(date +%u)" -eq N ], or None
    recipient: str       # e.g. sot_red_alert@cfa
    heading: str         # e.g. @cfa

    def runs_on(self, day):
        if day.month not in self.months:
            return False
        dom_ok = day.day in self.doms
        dow_ok = day.isoweekday() % 7 in self.dows
        # Cron's rule: when both day fields are restricted, either one matching is enough.
        if self.dom_star or self.dow_star:
            match = dom_ok and dow_ok
        else:
            match = dom_ok or dow_ok
        if self.guard_isodow is not None:
            match = match and day.isoweekday() == self.guard_isodow
        return match

    def times(self):
        return [datetime.time(h, m)
                for h, m in itertools.product(sorted(self.hours), sorted(self.minutes))]


def parse_crontab(text):
    """Return a Drill for each active (uncommented) line running an announced firedrill."""
    drills = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        script = FIREDRILL_RE.search(line)
        if line.startswith("#") or not script or script.group(1) not in FIREDRILLS:
            continue
        recipient, heading = FIREDRILLS[script.group(1)]
        try:
            fields = line.split(None, 5)
            if len(fields) < 6:
                raise CrontabError("expected five time fields followed by a command")
            minute, hour, dom, month, dow, command = fields
            guard = WEEKDAY_GUARD_RE.search(command)
            if "$(date" in command and not guard:
                raise CrontabError("unrecognized date check in command")
            drills.append(Drill(
                minutes=parse_field(minute, 0, 59),
                hours=parse_field(hour, 0, 23),
                doms=parse_field(dom, 1, 31),
                months=parse_field(month, 1, 12),
                dows={d % 7 for d in parse_field(dow, 0, 7)},
                dom_star=dom.startswith("*"),
                dow_star=dow.startswith("*"),
                guard_isodow=int(guard.group(1)) if guard else None,
                recipient=recipient,
                heading=heading,
            ))
        except (CrontabError, ValueError) as e:
            raise CrontabError(f"crontab line {lineno}: {e}\n    {raw}") from None
    return drills


def read_crontab(source):
    if source == "-":
        return sys.stdin.read()
    if source:
        with open(source) as f:
            return f.read()
    result = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    if result.returncode != 0:
        raise CrontabError(f"crontab -l failed: {result.stderr.strip()}")
    return result.stdout


def drill_days(drills, start, ndays):
    """{date: [(time, Drill), ...]} for drills firing in [start, start + ndays)."""
    found = {}
    for offset in range(ndays):
        day = start + datetime.timedelta(days=offset)
        runs = sorted(((t, d) for d in drills if d.runs_on(day) for t in d.times()),
                      key=lambda run: run[0])
        if runs:
            found[day] = runs
    return found


def fmt_time(t, upper=True):
    """9:15AM / 9:15 am, without the leading zero on the hour."""
    hour = t.hour % 12 or 12
    suffix = "AM" if t.hour < 12 else "PM"
    if upper:
        return f"{hour}:{t.minute:02d}{suffix}"
    return f"{hour}:{t.minute:02d} {suffix.lower()}"


def build_message(day, runs, sender, to):
    start, end = runs[0][0], runs[-1][0]
    date_str = day.strftime("%A %m/%d/%y")
    tz = datetime.datetime.combine(day, start, tzinfo=TIMEZONE).tzname()
    n = len(runs)

    groups = []  # consecutive runs sharing a heading, in time order
    for t, drill in runs:
        if not groups or groups[-1][0] != drill.heading:
            groups.append((drill.heading, []))
        groups[-1][1].append(f"{fmt_time(t)}: {drill.recipient}")

    lines = [
        f"A test of MTA alerts will take place on {date_str}, starting at {fmt_time(start)} {tz} and "
        f"finishing at {fmt_time(end)} {tz}." if end != start else
        f"A test of MTA alerts will take place on {date_str} at {fmt_time(start)} {tz}.",
        "",
        "The following alerts will be issued to these distribution lists:",
        "",
    ]
    for heading, entries in groups:
        lines += [heading, "", *entries, ""]
    lines += [
        "All alerts will be prominently marked in the headline and in the description "
        "with [TEST TEST TEST] to make clear that the alerts are not real.",
        "",
        f"Depending on your settings, expect up to {n} email notifications and up to {n} "
        "sms notifications: x two -- because of the direct MTA notifications and ALRMNS "
        f"notifications -- as well as up to {n} voice notifications from ALRMNS.",
        "",
        "Please refer to ALRMNS Web on Chandra TWiki for help in getting your ALRMNS "
        "account set up. You may choose to tune into all, or the subset of interest to you.",
        "",
        "Please contact:",
        "",
        "Scott Wolk with questions regarding MTA mailing/sms lists setup.",
        "David Jones with questions regarding ALRMNS account setup.",
        "",
        "Thank you,",
        "MTA",
        "",
    ]

    msg = EmailMessage()
    # The Google group prepends "[sot_yellow_alert]" to the subject itself.
    span = fmt_time(start, upper=False)
    if end != start:
        span += f" - {fmt_time(end, upper=False)}"
    msg["Subject"] = f"MTA alert testing {date_str}, {span}"
    msg["From"] = sender
    msg["To"] = to
    msg.set_content("\n".join(lines))
    return msg


def parse_args():
    p = argparse.ArgumentParser(
        description="Send the notice for firedrills in the coming week, as scheduled in the crontab.")
    p.add_argument("--crontab", metavar="FILE",
                   help="Read the schedule from FILE ('-' for stdin) instead of `crontab -l`.")
    p.add_argument("--date", type=datetime.date.fromisoformat,
                   help="Pretend today is YYYY-MM-DD (for testing).")
    p.add_argument("--to", default=DEFAULT_TO, help="Recipient (default: %(default)s).")
    p.add_argument(
        "--sender",
        default=f"{getpass.getuser()}@{socket.getfqdn()}",
        help="From address (default: %(default)s).",
    )
    p.add_argument("--smtp", default=DEFAULT_SMTP, help="SMTP host (default: %(default)s).")
    p.add_argument("--force", action="store_true",
                   help="Send for the next drill day even if it is not in the coming week.")
    p.add_argument("--dry-run", action="store_true", help="Print the email instead of sending.")
    return p.parse_args()


def main():
    args = parse_args()
    today = args.date or datetime.datetime.now(TIMEZONE).date()
    try:
        drills = parse_crontab(read_crontab(args.crontab))
    except (CrontabError, OSError) as e:
        print(f"firedrill_reminder: {e}", file=sys.stderr)
        return 1
    if not drills:
        print("firedrill_reminder: no active firedrill lines found in the crontab", file=sys.stderr)
        return 1

    days = drill_days(drills, today, WINDOW_DAYS)
    if not days:
        upcoming = drill_days(drills, today, HORIZON_DAYS)
        if not args.force:
            if args.dry_run:
                nxt = min(upcoming) if upcoming else "none within two years"
                print(f"No firedrill in the next {WINDOW_DAYS} days; next is {nxt}.")
            return 0
        if not upcoming:
            print("firedrill_reminder: no firedrill found within two years", file=sys.stderr)
            return 1
        first = min(upcoming)
        days = {first: upcoming[first]}

    messages = [build_message(day, runs, args.sender, args.to) for day, runs in sorted(days.items())]
    if args.dry_run:
        for msg in messages:
            for key in ("Subject", "From", "To"):
                print(f"{key}: {msg[key]}")
            print()
            print(msg.get_content())
        return 0

    with smtplib.SMTP(args.smtp) as smtp:
        for msg in messages:
            smtp.send_message(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
