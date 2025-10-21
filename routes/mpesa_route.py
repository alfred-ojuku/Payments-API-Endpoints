from fastapi import HTTPException, status, Depends, APIRouter, Request, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
import httpx
import asyncio
import logging
import os
import json
import random
from datetime import datetime
import redis.asyncio as redis
from dotenv import load_dotenv

from models.mpesa import STKPushRequest
from models.mpesa import StkCallback
from database import get_db
from security.api_key import get_api_key
from schemas.transaction import Transaction
from schemas.transaction import MpesaCallback
from helpers.helper_functions import generate_password, get_mpesa_token, generate_receipt_number

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

load_dotenv()

mpesa_router = APIRouter(prefix="/api/v1")

consumer_key = os.getenv("CONSUMER_KEY")
consumer_secret = os.getenv("CONSUMER_SECRET")
business_shortcode = os.getenv("BUSINESS_SHORTCODE")
auth_url = os.getenv("AUTH_URL")
stk_push_url = os.getenv("STK_URL")
transaction_type = "CustomerBuyGoodsOnline"
transaction_type_sandbox = "CustomerPayBillOnline"
redis_host = os.getenv("REDIS_HOST", "localhost")

redis_client = redis.Redis(host=redis_host, port=6379, decode_responses=True)

async def store_transaction(checkout_request_id: str, status_data: dict, expiry: int = 360):
    await redis_client.setex(checkout_request_id, expiry, json.dumps(status_data))

@mpesa_router.post("/stkpush", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(get_api_key)])
async def initiate_stk_push(request: Request, data: STKPushRequest, token: str = Depends(get_mpesa_token)):
    """Initiate an STK push transaction."""
    try:
        password, timestamp = generate_password()

        payload = {
            "BusinessShortCode": business_shortcode,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": transaction_type,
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
            response = await client.post(stk_push_url, json=payload, headers=headers)
            response.raise_for_status()

        response_data = response.json()
        checkout_request_id = response_data.get("CheckoutRequestID")
        logger.info(f"CheckoutRequestID: {checkout_request_id}")

        if not checkout_request_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Failed to retrieve transaction ID from M-Pesa")

        await store_transaction(checkout_request_id, {"status": "pending", "response": response_data})

        wait_time = 50
        check_interval = 2

        for _ in range(wait_time // check_interval):
            await asyncio.sleep(check_interval)
            data = await redis_client.get(checkout_request_id)
            if data:
                status_data = json.loads(data)
                if status_data["status"] in ["success", "failed"]:
                    return {"status": status_data["status"], "data": status_data["response"]}

        return {"checkout_request_id":checkout_request_id, "status": "pending", "message": "Transaction processing..."}

    except httpx.HTTPError as e:
        logger.error(f"STK Push Failed: {str(e)}")
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="M-Pesa API request failed")
    except Exception as e:
        logger.error(f"Unexpected Error: {str(e)}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An unexpected error occurred")

@mpesa_router.post("/callback", status_code=status.HTTP_200_OK)
async def mpesa_callback(request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Handle M-Pesa callback and update transaction status."""
    try:
        callback_data = await request.json()
        logger.info(f"Received M-Pesa callback: {callback_data}")

        checkout_request_id = callback_data.get("Body", {}).get("stkCallback", {}).get("CheckoutRequestID")
        result_code = callback_data.get("Body", {}).get("stkCallback", {}).get("ResultCode")

        if not checkout_request_id:
            raise HTTPException(status_code=400, detail="Missing CheckoutRequestID in callback")
        
        existing = await redis_client.get(checkout_request_id)

        if existing:
            existing_data = json.loads(existing)
            status_str = "success" if result_code == 0 else "failed"
            existing_data["status"] = status_str
            existing_data["response"] = callback_data

            await redis_client.setex(checkout_request_id, 360, json.dumps(existing_data))

        if result_code == 0:
            stk_callback_data = callback_data.get("Body", {}).get("stkCallback", {})
            background_tasks.add_task(store_callback_in_db, db, stk_callback_data, checkout_request_id)

        return {"ResultCode": 0}

    except Exception as e:
        logger.error(f"Callback Error: {e}")
        return {"ResultCode": 1, "ResultDesc": "Failed to process callback"}

@mpesa_router.post("/confirmation", status_code=status.HTTP_201_CREATED)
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

@mpesa_router.post("/validation")
async def validation():
    """Nothing implemented yet"""
    return {}

@mpesa_router.post("/transactions/{id}", status_code=status.HTTP_201_CREATED, dependencies=[Depends(get_api_key)])
async def transactions(id: str, db: Session = Depends(get_db)):
    """Check transaction id with partial matching"""
    try:
        search_pattern = f"%{id}"
        transaction = db.query(Transaction).filter(Transaction.transaction_id.ilike(search_pattern)).first()
        
        if not transaction:
            return {"ResultCode": 1, "ResultDesc": "transaction id not found"}

        return {"ResultCode": 0, "ResultDesc": "transaction id found", "data": transaction}
    
    except SQLAlchemyError as db_err:
        logger.error(f"Database error: {db_err}")
        raise HTTPException(status_code=500, detail="Database error occurred")
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        raise HTTPException(status_code=500, detail="An unexpected error occurred")

@mpesa_router.post("/callbacks/{checkout_request_id}", status_code=status.HTTP_201_CREATED, dependencies=[Depends(get_api_key)])
async def get_callbacks(checkout_request_id: str, db: Session = Depends(get_db)):
    """Return callback data"""
    try:
        transaction = db.query(MpesaCallback).filter(MpesaCallback.checkout_request_id == checkout_request_id).first()
        
        if not transaction:
            return {"ResultCode": 1, "ResultDesc": "checkout request id not found"}

        return {"ResultCode": 0, "ResultDesc": "checkout request found", "callback": transaction}
    
    except SQLAlchemyError as db_err:
        logger.error(f"Database error: {db_err}")
        raise HTTPException(status_code=500, detail="Database error occurred")
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        raise HTTPException(status_code=500, detail="An unexpected error occurred")

@mpesa_router.post("/dummy_stkpush", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(get_api_key)])
async def dummy_stk_push(data: STKPushRequest):
    """Dummy endpoint that simulates a successful STK Push callback."""
    try:
        merchant_request_id = f"{random.randint(1000, 9999)}-403d-a5d2-a24870bbdd5911600475"
        checkout_request_id = f"ws_CO_{datetime.now().strftime('%d%m%Y%H%M%S')}{random.randint(10000000, 99999999)}"
        mpesa_receipt_number = await generate_receipt_number()

        payload = {
            "Body": {
                "stkCallback": {
                    "MerchantRequestID": merchant_request_id,
                    "CheckoutRequestID": checkout_request_id,
                    "ResultCode": 0,
                    "ResultDesc": "The service request is processed successfully.",
                    "CallbackMetadata": {
                        "Item": [
                            {"Name": "Amount", "Value": data.amount},
                            {"Name": "MpesaReceiptNumber", "Value": mpesa_receipt_number},
                            {"Name": "Balance"},
                            {"Name": "TransactionDate", "Value": int(datetime.now().strftime("%Y%m%d%H%M%S"))},
                            {"Name": "PhoneNumber", "Value": int(data.phone)}
                        ]
                    }
                }
            }
        }

        return payload

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")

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