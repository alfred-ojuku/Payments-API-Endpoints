from sqlalchemy import Column, Text, Integer, Float, BigInteger, DateTime, func
from database import Base

class Transaction(Base):
    __tablename__ = "transactions_dev"

    id = Column(Integer, primary_key=True, index=True)
    transaction_type = Column(Text, nullable=False)
    transaction_id = Column(Text, unique=True, nullable=False)
    transaction_time = Column(Text, nullable=False)
    amount = Column(Float, nullable=False)
    till_number = Column(Text, nullable=False)
    msisdn = Column(Text, nullable=False)
    balance = Column(Float, nullable=True)
    first_name = Column(Text, nullable=True)

class MpesaCallback(Base):
    __tablename__ = "stk_callback"

    id = Column(Integer, primary_key=True, index=True)
    merchant_request_id = Column(Text, index=True)
    checkout_request_id = Column(Text, unique=True, index=True)
    result_code = Column(Integer)
    result_desc = Column(Text)
    amount = Column(Float, nullable=True)
    mpesa_receipt_number = Column(Text, nullable=True)
    balance = Column(Text, nullable=True)
    transaction_date = Column(BigInteger, nullable=True)
    phone_number = Column(BigInteger, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())