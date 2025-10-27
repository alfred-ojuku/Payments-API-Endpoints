from fastapi import HTTPException, status, APIRouter, Request
import logging
import random

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

kcb_router = APIRouter(prefix="/api/kcb/v1")

@kcb_router.post("/ipn")
async def receive_payment_notifications(request: Request):
    """ Endpoint to receive KCB till payment notifications."""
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
