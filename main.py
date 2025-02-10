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
from schemas.transaction import Transaction, TransactionStatus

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

# Environment Variables
CONSUMER_KEY = os.getenv("CONSUMER_KEY")
CONSUMER_SECRET = os.getenv("CONSUMER_SECRET")
BUSINESS_SHORTCODE = os.getenv("BUSINESS_SHORTCODE")
ONLINE_PASSKEY = os.getenv("ONLINE_PASSKEY")
AUTH_URL = os.getenv("AUTH_URL")
STK_PUSH_URL = os.getenv("STK_URL")
TRANSACTION_TYPE = "CustomerBuyGoodsOnline"

# Dependency for database session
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
            return response.json().get("access_token")
    except httpx.HTTPStatusError as e:
        logger.error(f"M-Pesa Token Fetch Failed: {e.response.text}")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Failed to authenticate with M-Pesa API")

def generate_password():
    """Generate LIPA Na M-Pesa password."""
    timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    data = f"{BUSINESS_SHORTCODE}{ONLINE_PASSKEY}{timestamp}".encode("utf-8")
    return base64.b64encode(data).decode("utf-8"), timestamp

@api_router.post("/stkpush", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(get_api_key)])
async def initiate_stk_push(request: Request, data: STKPushRequest, db: Session = Depends(get_db), token: str = Depends(get_mpesa_token)):
    """Initiate an STK push transaction."""
    try:
        password, timestamp = generate_password()

        payload = {
            "BusinessShortCode": BUSINESS_SHORTCODE,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": TRANSACTION_TYPE,
            "Amount": data.amount,
            "PartyA": data.phone,
            "PartyB": data.till_number,
            "PhoneNumber": data.phone,
            "CallBackURL": "https://hermes-473684349817.us-central1.run.app/api/v1/callback",
            "AccountReference": "Roam Electric Limited",
            "TransactionDesc": "Roamhub STK Push"
        }

        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

        async with httpx.AsyncClient() as client:
            response = await client.post(STK_PUSH_URL, json=payload, headers=headers)
            response.raise_for_status()

        response_data = response.json()
        checkout_request_id = response_data.get("CheckoutRequestID")

        if not checkout_request_id:
            raise HTTPException(status_code=400, detail="Failed to retrieve transaction ID from M-Pesa")

        db_transaction = TransactionStatus(checkout_request_id=checkout_request_id, status="pending")
        db.add(db_transaction)
        db.commit()

        wait_time = 30
        check_interval = 2

        for _ in range(wait_time // check_interval):
            await asyncio.sleep(check_interval)
            db.refresh(db_transaction)
            if db_transaction.status in ["success", "failed"]:
                return {"status": db_transaction.status, "data": db_transaction.response}

        return {"status": "pending", "message": "Transaction processing..."}

    except httpx.HTTPError as e:
        logger.error(f"STK Push Failed: {str(e)}")
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="M-Pesa API request failed")
    except Exception as e:
        logger.error(f"Unexpected Error: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An unexpected error occurred")

@api_router.post("/callback", status_code=status.HTTP_200_OK)
async def mpesa_callback(request: Request, db: Session = Depends(get_db)):
    """Handle M-Pesa callback and update transaction status."""
    try:
        callback_data = await request.json()
        logger.info(f"Received M-Pesa callback: {callback_data}")

        checkout_request_id = callback_data.get("Body", {}).get("stkCallback", {}).get("CheckoutRequestID")
        result_code = callback_data.get("Body", {}).get("stkCallback", {}).get("ResultCode")

        if not checkout_request_id:
            raise HTTPException(status_code=400, detail="Missing CheckoutRequestID in callback")

        db_transaction = db.query(TransactionStatus).filter(TransactionStatus.checkout_request_id == checkout_request_id).first()

        if db_transaction:
            db_transaction.status = "success" if result_code == 0 else "failed"
            db_transaction.response = callback_data
            db.commit()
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