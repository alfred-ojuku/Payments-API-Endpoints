from sqlalchemy import Column, Text, Integer, Float, String, JSON, DateTime
from database import Base
import datetime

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

class TransactionStatus(Base):
    __tablename__ = "transaction_statuses"

    checkout_request_id = Column(String, primary_key=True)
    status = Column(String, default="pending")
    response = Column(JSON)
    created_at = Column(DateTime, default=datetime.datetime.now)
