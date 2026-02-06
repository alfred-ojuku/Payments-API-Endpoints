from fastapi import HTTPException, status, APIRouter, Request, Depends
from sqlalchemy.ext.asyncio import AsyncSession
import logging
import random
import os
import json
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import serialization
import base64

from db_schemas.kcb.database.connection import get_kcb_db, KCBTillPayment

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
public_key_pem = os.getenv("KCB_PUBLIC_KEY").encode("utf-8")

kcb_router = APIRouter(prefix="/api/kcb/v1")

@kcb_router.post("/ipn")
async def receive_payment_notifications(request: Request, session: AsyncSession = Depends(get_kcb_db)):
    headers = dict(request.headers)
    payload = await request.body()
    body = json.loads(payload)

    header = body["header"]
    primary = body["requestPayload"]["primaryData"]
    notif = body["requestPayload"]["additionalData"]["notificationData"]

    logger.info(f"Received KCB payment notification: {payload}")

    signature_b64 = headers.get("signature")
    should_verify = signature_b64 is not None

    if should_verify:
        if not signature_b64:
            raise HTTPException(status_code=400, detail="Missing KCB-Signature header")

        if not public_key_pem:
            raise HTTPException(status_code=500, detail="KCB_PUBLIC_KEY not configured")

        try:
            public_key = serialization.load_pem_public_key(public_key_pem)
            signature = base64.b64decode(signature_b64)
            public_key.verify(signature, payload, padding.PKCS1v15(), hashes.SHA256())
        except Exception as e:
            logger.error(f"Signature verification failed: {e}")
            raise HTTPException(status_code=400, detail="Invalid signature")
        
        payment = KCBTillPayment(
        message_id=header["messageID"],
        originator_conversation_id=header["originatorConversationID"],
        channel_code=header["channelCode"],
        timestamp_str=header["timeStamp"],
        business_key=primary["businessKey"],
        business_key_type=primary["businessKeyType"],
        debit_msisdn=notif["debitMSISDN"],
        transaction_amt=float(notif["transactionAmt"]),
        transaction_date_str=notif["transactionDate"],
        transaction_id=notif["transactionID"],
        first_name=(notif.get("firstName") or "").strip(),
        middle_name=(notif.get("middleName") or "").strip(),
        last_name=(notif.get("lastName") or "").strip(),
        currency=notif["currency"],
        narration=notif.get("narration", "") or "",
        transaction_type=notif["transactionType"],
        verified=1,
        balance=float(notif["balance"]),
        )

        session.add(payment)
        await session.commit()
        await session.refresh(payment)
        
        logger.info(f"Saved KCB payment: {payment.transaction_id}")
    else:
        logger.warning("DEBUG MODE: Signature verification skipped")

        try:
            payment = KCBTillPayment(
                message_id=header["messageID"],
                originator_conversation_id=header["originatorConversationID"],
                channel_code=header["channelCode"],
                timestamp_str=header["timeStamp"],
                business_key=primary["businessKey"],
                business_key_type=primary["businessKeyType"],
                debit_msisdn=notif["debitMSISDN"],
                transaction_amt=float(notif["transactionAmt"]),
                transaction_date_str=notif["transactionDate"],
                transaction_id=notif["transactionID"],
                first_name=(notif.get("firstName") or "").strip(),
                middle_name=(notif.get("middleName") or "").strip(),
                last_name=(notif.get("lastName") or "").strip(),
                currency=notif["currency"],
                narration=notif.get("narration", "") or "",
                transaction_type=notif["transactionType"],
                verified=0,
                balance=float(notif["balance"]),
            )

            session.add(payment)
            await session.commit()
            await session.refresh(payment)

            logger.info(f"Saved KCB payment: {payment.transaction_id}")

        except KeyError as e:
            logger.error(f"Missing field in payload: {e}")
            raise HTTPException(status_code=400, detail=f"Invalid payload structure: {e}")
        except Exception as e:
            logger.error(f"Failed to save to DB: {e}")
            await session.rollback()
            raise HTTPException(status_code=500, detail="Failed to store payment")
        
    response = {"header": { "messageID": header["messageID"],
                        "originatorConversationID": "",
                        "statusCode": "0",
                        "statusMessage": "Notification received"
                        },
            "responsePayload": {"transactionInfo": {"transactionId": str(payment.id)}}
            }

    return response

@kcb_router.post("/account/ipn")
async def receive_account_payment_notifications(request: Request):
    """ Endpoint to receive KCB account payment notifications."""
    random_integer = random.randint(1, 1000000000)

    try:
        headers = dict(request.headers)
        logger.info(f"KCB Notification Headers: {headers}")

        body = await request.json()
        logger.info(f"Received KCB payment notification: {body}")
        return {"transactionID": random_integer,  "statusCode": 0, "statusMessage": "Notification received"}
    except Exception as e:
        logger.error(f"Error processing KCB payment notification: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal Server Error")
