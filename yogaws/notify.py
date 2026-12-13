"""Email a monthly summary. Off unless SMTP_* and EMAIL_TO secrets are set."""
from __future__ import annotations

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape


def send_summary(region_name: str, events: list[dict], page_url: str, problems: int):
    host, user, pw, to = (os.getenv("SMTP_HOST"), os.getenv("SMTP_USER"),
                          os.getenv("SMTP_PASS"), os.getenv("EMAIL_TO"))
    if not all([host, user, pw, to]):
        print("Email not configured; skipping.")
        return
    new = [e for e in events if e.get("is_new")]
    subject = f"Yoga workshops — {region_name}: {len(events)} upcoming, {len(new)} new"

    rows = "".join(
        f"<li><b>{escape(e['start_date'])}</b> — "
        f"<a href='{escape(e.get('url') or page_url)}'>{escape(e['title'])}</a> "
        f"<span style='color:#666'>· {escape(e.get('venue',''))}, {escape(e.get('town',''))}</span></li>"
        for e in sorted(new, key=lambda e: e["start_date"])[:40]
    ) or "<li>No new events since last month.</li>"
    html = (f"<p><a href='{page_url}'>Open the full list ({len(events)} events)</a></p>"
            f"<h3>New since last run</h3><ul>{rows}</ul>"
            + (f"<p style='color:#a60'>{problems} sources had problems — see the bottom of the page.</p>"
               if problems else ""))

    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    msg.attach(MIMEText(html, "html"))
    port = int((os.getenv("SMTP_PORT") or "465").strip())
    if port == 465:
        with smtplib.SMTP_SSL(host, port) as s:
            s.login(user, pw)
            s.sendmail(user, [a.strip() for a in to.split(",")], msg.as_string())
    else:
        with smtplib.SMTP(host, port) as s:
            s.starttls()
            s.login(user, pw)
            s.sendmail(user, [a.strip() for a in to.split(",")], msg.as_string())
    print(f"Emailed {to}")
