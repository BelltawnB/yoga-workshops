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
    new = sum(1 for e in events if e.get("is_new"))
    subject = f"Yoga workshops updated: {new} new, {len(events)} upcoming"
    html = (f"<p>The yoga workshop list for {escape(region_name)} has been updated.</p>"
            f"<p><b>{new}</b> new since last month &middot; {len(events)} upcoming in total</p>"
            f"<p><a href='{page_url}'>Open the list</a></p>")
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
