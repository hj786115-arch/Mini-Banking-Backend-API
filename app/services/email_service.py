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
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASS = os.getenv("SMTP_PASS")

# Email mode
EMAIL_MODE = os.getenv("EMAIL_MODE", "console").lower()


# ==========================================================
# SEND OTP EMAIL
# ==========================================================
def send_otp_email(
    receiver_email: str,
    otp_code: str,
    purpose: str = "signup",  # CHANGED: Added purpose
) -> bool:
    """
    Sends an OTP email for signup or password reset.

    purpose:
        signup         = Account verification
        password_reset = Password reset
    """

    # Validate OTP purpose
    if purpose not in ("signup", "password_reset"):
        print("Email send failed: Invalid OTP purpose")
        return False

    # ==========================================================
    # 1. SELECT EMAIL CONTENT BASED ON PURPOSE
    # ==========================================================
    if purpose == "signup":
        subject = "Verify Your Banking Account"
        heading = "Account Verification"
        message = "Use the following OTP to verify your banking account."

    else:
        subject = "Reset Your Banking Account Password"
        heading = "Password Reset Request"
        message = "Use the following OTP to reset your banking account password."

    # ==========================================================
    # 2. CONSOLE MODE (DEVELOPMENT)
    # ==========================================================
    if EMAIL_MODE == "console":
        print("=" * 50)
        print(f"[DEV CONSOLE] Email To : {receiver_email}")
        print(f"[DEV CONSOLE] Purpose  : {purpose}")
        print(f"[DEV CONSOLE] OTP Code : {otp_code}")
        print("=" * 50)
        return True

    # ==========================================================
    # 3. SMTP MODE
    # ==========================================================
    sender = os.getenv("SMTP_FROM") or SMTP_USER

    if not sender:
        print("Email send failed: SMTP sender is not configured")
        return False

    if not SMTP_USER:
        print("Email send failed: SMTP_USER is not configured")
        return False

    if not SMTP_PASS:
        print("Email send failed: SMTP_PASS is not configured")
        return False

    # ==========================================================
    # 4. BUILD EMAIL
    # ==========================================================
    msg = MIMEMultipart()

    msg["From"] = sender
    msg["To"] = receiver_email
    msg["Subject"] = subject

    body = f"""
    <html>
        <body>
            <h2>{heading}</h2>

            <p>{message}</p>

            <h1 style="color: blue;">{otp_code}</h1>

            <p>This code is valid for 10 minutes.</p>

            <p>Do not share this code with anyone.</p>

            <p>If you did not request this action, you can ignore this email.</p>
        </body>
    </html>
    """

    msg.attach(MIMEText(body, "html"))

    # ==========================================================
    # 5. SEND EMAIL THROUGH GMAIL SMTP
    # ==========================================================
    try:
        with smtplib.SMTP(
            SMTP_HOST,
            SMTP_PORT,
            timeout=10,
        ) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)

        print(f"Email sent successfully to {receiver_email}")
        return True

    except Exception as e:
        # Do not print OTP or SMTP credentials.
        print(f"Email send failed: {type(e).__name__}")
        return False
