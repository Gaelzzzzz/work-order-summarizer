#!/usr/bin/env python3
"""Compile technical work-order notes into plain-language email and SMS updates."""

from __future__ import annotations

import argparse
import base64
from email.message import EmailMessage
import json
import os
import re
import smtplib
import sys
from typing import Dict, List, Optional
import urllib.parse
import urllib.request

# Plain-English replacements for common technician shorthand and acronyms.
# shortcut: static jargon map handles common IT/field-service terms; swap in an LLM API call for arbitrary domain jargon.
JARGON_MAP: Dict[str, str] = {
    "w/": "with ",
    "w/o": "without ",
    "repl": "replaced",
    "chkd": "checked",
    "cfg": "configured",
    "sw": "software",
    "hw": "hardware",
    "fw": "firmware",
    "cust": "customer",
    "tech": "technician",
    "recd": "received",
    "psu": "power supply",
    "hdd": "hard drive",
    "ssd": "solid-state drive",
    "ram": "memory (RAM)",
    "cpu": "processor",
    "os": "operating system",
    "nic": "network card",
    "dns": "domain name settings (DNS)",
    "dhcp": "automatic network addressing (DHCP)",
    "vpn": "remote access connection (VPN)",
    "bios": "system startup settings (BIOS)",
    "rma": "warranty replacement",
    "eta": "estimated arrival",
    "hvac": "heating and cooling system",
}

_ABBREV_PATTERN = re.compile(
    r"(?<!\w)(" + "|".join(re.escape(k) for k in sorted(JARGON_MAP, key=len, reverse=True)) + r")(?!\w)",
    re.IGNORECASE,
)


def _simplify_line(line: str) -> str:
    """Clean bullet prefixes and expand shorthand into plain English."""
    cleaned = re.sub(r"^\s*[-*•\d.)]+\s*", "", line).strip()
    if not cleaned:
        return ""
    expanded = _ABBREV_PATTERN.sub(lambda m: JARGON_MAP[m.group(0).lower()], cleaned)
    expanded = re.sub(r"\s{2,}", " ", expanded).strip()
    if expanded and expanded[0].islower():
        expanded = expanded[0].upper() + expanded[1:]
    if expanded and expanded[-1] not in ".!?":
        expanded += "."
    return expanded


def summarize_notes(raw_notes: str, customer_name: str = "Customer", order_id: str = "") -> Dict[str, str]:
    """Compile raw work-order notes into a subject, email body, and SMS body."""
    if not raw_notes or not raw_notes.strip():
        raise ValueError("Work-order notes cannot be empty.")

    items: List[str] = []
    for line in raw_notes.splitlines():
        simple = _simplify_line(line)
        if simple:
            items.append(simple)

    if not items:
        raise ValueError("Work-order notes contain no readable lines.")

    order_label = f" #{order_id.strip()}" if order_id.strip() else ""
    subject = f"Work Order{order_label} Completed - Summary"

    bullets = "\n".join(f"- {item}" for item in items)
    email_body = (
        f"Hi {customer_name.strip() or 'Customer'},\n\n"
        f"Your work order{order_label} is complete. Here is a plain-language summary of what was done:\n\n"
        f"{bullets}\n\n"
        f"Please reply to this message if you have any questions."
    )

    sms_summary = " ".join(items)
    sms_prefix = f"Work order{order_label} complete: "
    max_sms_len = 300
    if len(sms_prefix) + len(sms_summary) > max_sms_len:
        cutoff = max_sms_len - len(sms_prefix) - 3
        sms_summary = sms_summary[: max(cutoff, 0)].rstrip() + "..."
    sms_body = f"{sms_prefix}{sms_summary}"

    return {"subject": subject, "email_body": email_body, "sms_body": sms_body}


def send_email(to_email: str, subject: str, body: str) -> None:
    """Send an email via SMTP using environment configuration."""
    host = os.environ.get("SMTP_HOST", "").strip()
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASS", "").strip()
    from_email = os.environ.get("FROM_EMAIL", user).strip()

    if not host or not from_email:
        raise RuntimeError("Missing SMTP_HOST or FROM_EMAIL/SMTP_USER environment variables.")

    msg = EmailMessage()
    msg["From"] = from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(host, port, timeout=15) as server:
        server.starttls()
        if user and password:
            server.login(user, password)
        server.send_message(msg)


def send_sms(to_phone: str, body: str) -> str:
    """Send an SMS via Twilio REST API using Python stdlib."""
    sid = os.environ.get("TWILIO_ACCOUNT_SID", "").strip()
    token = os.environ.get("TWILIO_AUTH_TOKEN", "").strip()
    from_phone = os.environ.get("TWILIO_FROM_NUMBER", "").strip()

    if not sid or not token or not from_phone:
        raise RuntimeError("Missing TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, or TWILIO_FROM_NUMBER.")

    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    payload = urllib.parse.urlencode({"To": to_phone, "From": from_phone, "Body": body}).encode("utf-8")
    auth = base64.b64encode(f"{sid}:{token}".encode("utf-8")).decode("ascii")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Authorization": f"Basic {auth}", "Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return str(data.get("sid", ""))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Compile work-order notes and notify via email/SMS.")
    parser.add_argument("--notes", help="Raw work-order notes text.")
    parser.add_argument("--file", help="Path to a text file containing raw work-order notes.")
    parser.add_argument("--customer", default="Customer", help="Customer name for greeting.")
    parser.add_argument("--order-id", default="", help="Optional work-order ID.")
    parser.add_argument("--email", help="Recipient email address.")
    parser.add_argument("--phone", help="Recipient phone number (E.164, e.g. +15551234567).")
    parser.add_argument("--dry-run", action="store_true", help="Print compiled messages without sending.")
    args = parser.parse_args(argv)

    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            raw_notes = f.read()
    elif args.notes:
        raw_notes = args.notes
    elif not sys.stdin.isatty():
        raw_notes = sys.stdin.read()
    else:
        parser.error("Provide --notes, --file, or pipe notes via stdin.")
        return 2

    compiled = summarize_notes(raw_notes, customer_name=args.customer, order_id=args.order_id)

    if args.dry_run or (not args.email and not args.phone):
        print("=== SUBJECT ===")
        print(compiled["subject"])
        print("\n=== EMAIL ===")
        print(compiled["email_body"])
        print("\n=== SMS ===")
        print(compiled["sms_body"])
        return 0

    if args.email:
        send_email(args.email, compiled["subject"], compiled["email_body"])
        print(f"Email sent to {args.email}")
    if args.phone:
        sid = send_sms(args.phone, compiled["sms_body"])
        print(f"SMS sent to {args.phone} (SID: {sid})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
