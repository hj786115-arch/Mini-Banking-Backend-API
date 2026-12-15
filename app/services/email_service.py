import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

# .env file se variables load karo
load_dotenv()

# SMTP server ki settings (Gmail ke liye)
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_USER = os.getenv("SMTP_USER")  # Bhejne wali Gmail (Sender)
SMTP_PASS = os.getenv("SMTP_PASS")  # Gmail App Password

# Email mode: agar .env mein EMAIL_MODE nahi likha, to default "console" (safe for dev)
# "console" = OTP sirf terminal par print hoga, Gmail par nahi jayega
# "smtp"    = Real email Gmail SMTP se jayegi (Production ke liye)
EMAIL_MODE = os.getenv("EMAIL_MODE", "console").lower()


def send_otp_email(receiver_email: str, otp_code: str) -> bool:
    """
    OTP email bhejne ka main function.
    - receiver_email: Jis user ko OTP bhejna hai (dynamic)
    - otp_code: 6-digit OTP
    """

    # ==========================================================
    # 1) CONSOLE MODE (Development / Testing)
    #    Yahan SMTP hit hi nahi hota, isliye Gmail par koi
    #    bounce ya OTP nahi aayega. OTP sirf terminal mein dikhega.
    # ==========================================================
    if EMAIL_MODE == "console":
        print("=" * 50)
        print(f"📧 [DEV CONSOLE] Email To : {receiver_email}")
        print(f"🔑 [DEV CONSOLE] OTP Code : {otp_code}")
        print("=" * 50)
        return True

    # ==========================================================
    # 2) SMTP MODE (Production)
    #    Pehle check karo ke credentials mojood hain ya nahi
    # ==========================================================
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

    # Email ka structure banao
    msg = MIMEMultipart()
    msg["From"] = sender  # Sender = aap ki system Gmail
    msg["To"] = receiver_email  # Receiver = user ka email (dynamic)
    msg["Subject"] = "Your OTP Code - Mini Banking API"

    # Email ka HTML body (OTP ke sath)
    body = f"""
    <html>
        <body>
            <h2>Your OTP Code</h2>
            <p>Here is your one-time password:</p>
            <h1 style="color: blue;">{otp_code}</h1>
            <p>This code is valid for 5 minutes.</p>
            <p>Do not share this code with anyone.</p>
        </body>
    </html>
    """
    msg.attach(MIMEText(body, "html"))

    # SMTP server se connect karke email bhejo
    try:
        # timeout=10 lagaya taake connection hang na ho
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
            server.starttls()  # Secure connection (TLS)
            server.login(SMTP_USER, SMTP_PASS)  # Gmail login
            server.send_message(msg)  # Email bhej do
        print(f"✅ Email sent successfully to {receiver_email}")
        return True
    except Exception as e:
        print(f"❌ Email send failed: {e}")
        return False
