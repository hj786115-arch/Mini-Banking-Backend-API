import os
import time
import hmac
import hashlib
import urllib.request
import urllib.error

from dotenv import load_dotenv

load_dotenv()

secret = os.getenv("PAYMENT_WEBHOOK_SECRET")

if not secret:
    raise RuntimeError("PAYMENT_WEBHOOK_SECRET missing from .env")

url = "http://localhost:8000/webhooks/deposit"

body = (
    b'{"account_id":2,"amount":"1.00",'
    b'"event":"deposit.success",'
    b'"provider_event_id":"ORVIAN-TEST-001"}'
)

timestamp = str(int(time.time()))

expected_digest = hmac.new(
    secret.encode("utf-8"),
    timestamp.encode("utf-8") + b"." + body,
    hashlib.sha256,
).hexdigest()

valid_signature = "sha256=" + expected_digest


def send_request(signature):
    headers = {
        "Content-Type": "application/json",
        "X-Provider-Timestamp": timestamp,
        "X-Provider-Signature": signature,
    }

    request = urllib.request.Request(
        url,
        data=body,
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(request) as response:
            print("HTTP Status:", response.status)
            print("Response:", response.read().decode())
            return response.status

    except urllib.error.HTTPError as error:
        print("HTTP Status:", error.code)
        print("Response:", error.read().decode())
        return error.code


print("\nTEST 1: Invalid signature")
invalid_status = send_request("sha256=" + ("0" * 64))

print("\nTEST 2: Valid signature")
valid_status = send_request(valid_signature)

print("\nTEST 3: Duplicate event")
duplicate_status = send_request(valid_signature)

print("\n========== TEST SUMMARY ==========")
print("Invalid signature:", invalid_status == 401)
print("Valid deposit:", valid_status == 201)
print("Duplicate prevented:", duplicate_status == 200)
