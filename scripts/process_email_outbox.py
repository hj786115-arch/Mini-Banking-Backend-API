"""Process retryable OTP email messages from the durable outbox."""

from app.db.session import SessionLocal
from app.services.email_service import process_pending_email_retries


def main() -> int:
    db = SessionLocal()
    try:
        sent = process_pending_email_retries(db, limit=20)
        print(f"Processed email outbox: {sent} sent")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
