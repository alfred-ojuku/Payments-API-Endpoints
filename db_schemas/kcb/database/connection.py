from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.ext.declarative import declarative_base
import os
from sqlalchemy import Column, Integer, String, DateTime, Date, text, Numeric
from datetime import datetime

DATABASE_URL = os.getenv("KCB_DATABASE_URL_PROD")

async_engine = create_async_engine(DATABASE_URL, echo=True)

AsyncSessionLocal = async_sessionmaker(bind=async_engine, class_=AsyncSession, expire_on_commit=False)

Base = declarative_base()

class KCBTillPayment(Base):
    __tablename__ = "kcb_till_payment_notifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    message_id = Column(String(50), nullable=False, index=True)
    originator_conversation_id = Column(String(50), index=True)
    channel_code = Column(String(30))
    timestamp_str = Column(String(30))
    business_key = Column(String(50))
    business_key_type = Column(String(50))
    debit_msisdn = Column(String(20), nullable=False, index=True)
    transaction_amt = Column(Numeric(15, 2), nullable=False)
    transaction_date_str = Column(String(50), nullable=False)
    transaction_id = Column(String(50))
    first_name = Column(String(100), default="")
    middle_name = Column(String(100), default="")
    last_name = Column(String(100), default="")
    currency = Column(String(10), nullable=False)
    narration = Column(String(255), default="")
    transaction_type = Column(String(20), nullable=False)
    balance = Column(Numeric(15, 2), nullable=False, default=0)
    verified = Column(Integer, nullable=False, default=0)
    received_at = Column(DateTime, server_default=text('CURRENT_TIMESTAMP'), nullable=False)

    @staticmethod
    def example():
        return {
            "message_id": "309fcaa9-537d-4bf3-b6b5-990c0556aeaf",
            "originator_conversation_id": "TJSJK8IB21",
            "channel_code": "202",
            "timestamp_str": "20251028093820",
            "business_key": "79487",
            "business_key_type": "notifyBiller",
            "debit_msisdn": "254718568941",
            "transaction_amt": 1.00,
            "transaction_date_str": "Oct 28, 2025 9:38:19 AM",
            "transaction_id": "FT25301CD9BV",
            "first_name": "JOHN DOE",
            "middle_name": "",
            "last_name": "",
            "currency": "KES",
            "narration": "",
            "transaction_type": "MPESA",
            "balance": 0.00,
            "verified": 1
        }

async def initialize_kcb_db():
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

async def get_kcb_db():
    async with AsyncSessionLocal() as db:
        yield db