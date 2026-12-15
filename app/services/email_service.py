import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

load_dotenv()

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASS = os.getenv("SMTP_PASS")


def send_otp_email(receiver_email: str, otp_code: str) -> bool:
    msg = MIMEMultipart()
    sender = os.getenv("SMTP_FROM") or SMTP_USER
    if not sender:
        print("❌ Email send failed: SMTP sender is not configured")
        return False
    if not SMTP_USER:
        print("❌ Email send failed: SMTP_USER is not configured")
        return False
    if not SMTP_PASS:
        print("❌ Email send failed: SMTP_PASS is not configured")
        return False
    msg["From"] = sender
    msg["To"] = receiver_email
    msg["Subject"] = "Your OTP Code - Mini Banking API"

    body = f"""
    <html>
        <body>
            <h2>Your OTP Code</h2>
            <p>Here is your one-time password:</p>
            <h1 style="color: blue;">{otp_code}</h1>
            <p>This code is valid for 1 minutes.</p>
        </body>
    </html>
    """
    msg.attach(MIMEText(body, "html"))

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)
        print(f"✅ Email sent successfully to {receiver_email}")
        return True
    except Exception as e:
        print(f"❌ Email send failed: {e}")
        return False
