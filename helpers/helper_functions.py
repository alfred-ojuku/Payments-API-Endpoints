import os
import base64
import datetime
import httpx
import logging
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from fastapi import HTTPException, status
import random
import string

from models.mpesa import StkCallback
from schemas.transaction import MpesaCallback

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

consumer_key = os.getenv("CONSUMER_KEY")
consumer_secret = os.getenv("CONSUMER_SECRET")
business_shortcode = os.getenv("BUSINESS_SHORTCODE")
online_passkey = os.getenv("ONLINE_PASSKEY")
auth_url = os.getenv("AUTH_URL")

def generate_password():
    """Generate LIPA Na M-Pesa password."""
    timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    data = f"{business_shortcode}{online_passkey}{timestamp}".encode("utf-8")
    return base64.b64encode(data).decode("utf-8"), timestamp

async def get_mpesa_token():
    """Fetch M-Pesa OAuth token asynchronously."""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(auth_url, auth=(consumer_key, consumer_secret))
            response.raise_for_status()
            token = response.json().get("access_token")
            if not token:
                logger.error("M-Pesa response did not include access_token.")
                raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Failed to retrieve access token from M-Pesa.")
            return token

    except httpx.HTTPStatusError as e:
        logger.error(f"HTTP error when fetching M-Pesa token: {e.response.status_code} - {e.response.text}")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Failed to authenticate with M-Pesa API")

    except httpx.RequestError as e:
        logger.error(f"Network error while connecting to M-Pesa API: {str(e)}")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Could not connect to M-Pesa API")

async def generate_receipt_number():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))

def store_callback_in_db(db: Session, stk_callback_data: dict, checkout_request_id: str):
    """Store M-Pesa callback data in the MySQL database."""
    try:
        stk_callback = StkCallback(**stk_callback_data)

        metadata = {}
        if stk_callback.CallbackMetadata:
            for item in stk_callback.CallbackMetadata.Item:
                metadata[item.Name] = item.Value

        db_callback = MpesaCallback(
            merchant_request_id=stk_callback.MerchantRequestID,
            checkout_request_id=stk_callback.CheckoutRequestID,
            result_code=stk_callback.ResultCode,
            result_desc=stk_callback.ResultDesc,
            amount=metadata.get("Amount"),
            mpesa_receipt_number=metadata.get("MpesaReceiptNumber"),
            balance=metadata.get("Balance"),
            transaction_date=metadata.get("TransactionDate"),
            phone_number=metadata.get("PhoneNumber")
        )

        db.add(db_callback)
        db.commit()
        db.refresh(db_callback)
        logger.info(f"Stored callback for CheckoutRequestID {checkout_request_id} in database")
    except ValueError as e:
        logger.error(f"Invalid callback data: {e}")
    except SQLAlchemyError as e:
        db.rollback()
        logger.error(f"MySQL database error storing callback: {e}")
    finally:
        db.close()