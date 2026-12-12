"""Sends one-time codes by email (Gmail SMTP). Falls back to the console when not configured."""
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from flask import current_app

COPY = {
    "signup": ("Welcome to Gamio!", "Your verification code is:"),
    "reset": ("Reset your Gamio password", "Use this code to reset your password:"),
}


def send_otp_email(recipient, code, purpose="signup"):
    """Returns (sent: bool, error: str | None)."""
    cfg = current_app.config
    heading, intro = COPY.get(purpose, COPY["signup"])
    spaced = " ".join(str(code).strip())

    text = f"{heading}\n\n{intro}\n\n{spaced}\n\nIf you did not request this code, you can ignore this email."
    html = f"""<!DOCTYPE html><html><body style="margin:0;padding:28px 18px;background:#ffffff;
font-family:Tahoma,Segoe UI,Arial,sans-serif;color:#111827;">
<div style="max-width:540px;margin:0 auto;">
<h1 style="font-size:24px;margin:0 0 18px 0;">{heading}</h1>
<p style="font-size:15px;color:#4B5563;margin:0 0 24px 0;">{intro}</p>
<div style="font-size:42px;font-weight:800;color:#2563EB;letter-spacing:12px;margin:0 0 32px 0;">{spaced}</div>
<div style="font-size:12.5px;color:#9CA3AF;margin-top:40px;border-top:1px solid #E5E7EB;padding-top:16px;">
Gamio Learning Platform &bull; If you did not request this code, you can safely ignore this email.</div>
</div></body></html>"""

    if not cfg["EMAIL_HOST_USER"] or not cfg["EMAIL_HOST_PASSWORD"]:
        print(f"[mailer] email not configured; {purpose} code for {recipient}: {code}")
        return False, "Email is not configured."

    sender = f"Gamio <{cfg['EMAIL_HOST_USER']}>"
    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = heading, sender, recipient
    msg.attach(MIMEText(text, "plain"))
    msg.attach(MIMEText(html, "html"))

    try:
        with smtplib.SMTP(cfg["EMAIL_HOST"], cfg["EMAIL_PORT"], timeout=15) as smtp:
            smtp.starttls()
            smtp.login(cfg["EMAIL_HOST_USER"], cfg["EMAIL_HOST_PASSWORD"])
            smtp.sendmail(cfg["EMAIL_HOST_USER"], [recipient], msg.as_string())
        return True, None
    except Exception as exc:  # network, auth, etc.
        print(f"[mailer] could not send email: {exc}")
        return False, str(exc)
