from fastapi import FastAPI, HTTPException, status, Depends, APIRouter, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
import httpx
import asyncio
import logging
import base64
import os
import datetime
from dotenv import load_dotenv

from models.mpesa import STKPushRequest
from database import SessionLocal
from security.api_key import get_api_key
from schemas.transaction import Transaction

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

origins = [
    "http://localhost:3002",
    "http://localhost:3000",
    "http://localhost:3001",
    "https://uat-volt.roam-electric.com",
    "https://volt.roam-electric.com",
    "https://volt-dev.roam-electric.com",
    "https://volt-staging.roam-electric.com",
]

# FastAPI app and router
app = FastAPI(title="M-Pesa API", version="1.0.0")
api_router = APIRouter(prefix="/api/v1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Variables
CONSUMER_KEY = os.getenv("CONSUMER_KEY")
CONSUMER_SECRET = os.getenv("CONSUMER_SECRET")
BUSINESS_SHORTCODE = os.getenv("BUSINESS_SHORTCODE")
ONLINE_PASSKEY = os.getenv("ONLINE_PASSKEY")
AUTH_URL = os.getenv("AUTH_URL")
STK_PUSH_URL = os.getenv("STK_URL")
TRANSACTION_TYPE = "CustomerBuyGoodsOnline"
TRANSACTION_TYPE_SANDBOX = "CustomerPayBillOnline"

# In-Memory Store for Transactions
transaction_store = {}

async def store_transaction(checkout_request_id, status_data, expiry=120):
    """Store transaction temporarily and remove after expiry time."""
    transaction_store[checkout_request_id] = status_data
    await asyncio.sleep(expiry)
    transaction_store.pop(checkout_request_id, None)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

async def get_mpesa_token():
    """Fetch M-Pesa OAuth token asynchronously."""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(AUTH_URL, auth=(CONSUMER_KEY, CONSUMER_SECRET))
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

def generate_password():
    """Generate LIPA Na M-Pesa password."""
    timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    data = f"{BUSINESS_SHORTCODE}{ONLINE_PASSKEY}{timestamp}".encode("utf-8")
    return base64.b64encode(data).decode("utf-8"), timestamp

@api_router.post("/stkpush", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(get_api_key)])
async def initiate_stk_push(request: Request, data: STKPushRequest, token: str = Depends(get_mpesa_token)):
    """Initiate an STK push transaction."""
    try:
        password, timestamp = generate_password()

        payload = {
            "BusinessShortCode": BUSINESS_SHORTCODE,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": TRANSACTION_TYPE,
            "Amount": data.amount,
            "PartyA": int(data.phone),
            "PartyB": data.till_number,
            "PhoneNumber": int(data.phone),
            "CallBackURL": "https://hermes-473684349817.us-central1.run.app/api/v1/callback",
            "AccountReference": "Roam Electric Limited",
            "TransactionDesc": "Roam STK Push"
        }

        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

        async with httpx.AsyncClient() as client:
            response = await client.post(STK_PUSH_URL, json=payload, headers=headers)
            response.raise_for_status()

        response_data = response.json()
        checkout_request_id = response_data.get("CheckoutRequestID")
        logger.info(f"CheckoutRequestID: {checkout_request_id}")

        if not checkout_request_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Failed to retrieve transaction ID from M-Pesa")

        # Store transaction in memory
        asyncio.create_task(store_transaction(checkout_request_id, {"status": "pending", "response": response_data}))

        wait_time = 50
        check_interval = 2

        for _ in range(wait_time // check_interval):
            await asyncio.sleep(check_interval)
            if checkout_request_id in transaction_store:
                status_data = transaction_store[checkout_request_id]
                if status_data["status"] in ["success", "failed"]:
                    return {"status": status_data["status"], "data": status_data["response"]}

        return {"status": "pending", "message": "Transaction processing..."}

    except httpx.HTTPError as e:
        logger.error(f"STK Push Failed: {str(e)}")
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="M-Pesa API request failed")
    except Exception as e:
        logger.error(f"Unexpected Error: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An unexpected error occurred")

@api_router.post("/callback", status_code=status.HTTP_200_OK)
async def mpesa_callback(request: Request):
    """Handle M-Pesa callback and update transaction status."""
    try:
        callback_data = await request.json()
        logger.info(f"Received M-Pesa callback: {callback_data}")

        checkout_request_id = callback_data.get("Body", {}).get("stkCallback", {}).get("CheckoutRequestID")
        result_code = callback_data.get("Body", {}).get("stkCallback", {}).get("ResultCode")

        if not checkout_request_id:
            raise HTTPException(status_code=400, detail="Missing CheckoutRequestID in callback")

        if checkout_request_id in transaction_store:
            transaction_store[checkout_request_id]['status'] = "success" if result_code == 0 else "failed"
            transaction_store[checkout_request_id]['response'] = callback_data
        else:
            logger.warning(f"Transaction with CheckoutRequestID {checkout_request_id} not found")

        return {"ResultCode": 0}

    except Exception as e:
        logger.error(f"Callback Error: {e}")
        return {"ResultCode": 1, "ResultDesc": "Failed to process callback"}

@api_router.post("/confirmation", status_code=status.HTTP_201_CREATED)
async def confirmation(request: Request, db: Session = Depends(get_db)):
    """Handle M-Pesa payment confirmation."""
    try:
        payment_data = await request.json()

        if not payment_data:
            raise HTTPException(status_code=400, detail="Invalid JSON payload received")

        transaction = Transaction(
            transaction_type=payment_data.get("TransactionType"),
            transaction_id=payment_data.get("TransID"),
            transaction_time=payment_data.get("TransTime"),
            amount=payment_data.get("TransAmount"),
            till_number=payment_data.get("BusinessShortCode"),
            msisdn=payment_data.get("MSISDN"),
            balance=payment_data.get("OrgAccountBalance"),
            first_name=payment_data.get("FirstName"),
        )

        db.add(transaction)
        db.commit()
        db.refresh(transaction)

        logger.info(f"Transaction {transaction.transaction_id} logged successfully.")
        return {"ResultCode": 0, "ResultDesc": "Confirmation received successfully"}

    except SQLAlchemyError as db_err:
        db.rollback()
        logger.error(f"Database error: {db_err}")
        return {"ResultCode": 1, "ResultDesc": "Database error occurred"}
    except Exception as e:
        db.rollback()
        logger.error(f"Unexpected error: {e}")
        return {"ResultCode": 1, "ResultDesc": "An unexpected error occurred"}

@api_router.post("/validation")
async def validation():
    """Nothing implemented yet"""
    return {}

app.include_router(api_router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8080)