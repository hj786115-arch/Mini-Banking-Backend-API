import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

# Load variables from the .env file
load_dotenv()

# SMTP server settings (for Gmail)
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_USER = os.getenv("SMTP_USER")  # Gmail sender address
SMTP_PASS = os.getenv("SMTP_PASS")  # Gmail app password

# Email mode: defaults to "console" if EMAIL_MODE is absent (safe for development)
# "console" = Print the OTP only to the terminal instead of sending Gmail
# "smtp"    = Send the real email through Gmail SMTP (for production)
EMAIL_MODE = os.getenv("EMAIL_MODE", "console").lower()


def send_otp_email(receiver_email: str, otp_code: str) -> bool:
    """
    Main function for sending an OTP email.
    - receiver_email: The recipient's dynamic email address
    - otp_code: The 6-digit OTP
    """

    # ==========================================================
    # 1) CONSOLE MODE (Development / Testing)
    #    No SMTP connection is made, so no email is sent or bounced.
    #    The OTP is printed only to the terminal.
    # ==========================================================
    if EMAIL_MODE == "console":
        print("=" * 50)
        print(f"📧 [DEV CONSOLE] Email To : {receiver_email}")
        print(f"🔑 [DEV CONSOLE] OTP Code : {otp_code}")
        print("=" * 50)
        return True

    # ==========================================================
    # 2) SMTP MODE (Production)
    #    Check that the required credentials are configured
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

    # Build the email structure
    msg = MIMEMultipart()
    msg["From"] = sender  # Sender: the application's Gmail account
    msg["To"] = receiver_email  # Receiver: the user's dynamic email address
    msg["Subject"] = "Your OTP Code - Mini Banking API"

    # Build the HTML email body with the OTP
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

    # Connect to the SMTP server and send the email
    try:
        # Use a 10-second timeout to prevent an indefinite connection
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
            server.starttls()  # Secure the connection with TLS
            server.login(SMTP_USER, SMTP_PASS)  # Log in to Gmail
            server.send_message(msg)  # Send the email
        print(f"✅ Email sent successfully to {receiver_email}")
        return True
    except Exception as e:
        print(f"❌ Email send failed: {e}")
        return False
