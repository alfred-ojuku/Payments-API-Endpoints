import os
import base64
import datetime
import httpx
import logging
from fastapi import HTTPException, status
import random
import string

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