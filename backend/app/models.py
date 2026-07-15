from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.sql import func
from .database import Base

class HCP(Base):
    __tablename__ = "hcps"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), index=True, nullable=False)
    specialty = Column(String(100), nullable=True)
    clinic_name = Column(String(150), nullable=True)
    location = Column(String(150), nullable=True)
    email = Column(String(100), nullable=True)
    phone = Column(String(20), nullable=True)

class Interaction(Base):
    __tablename__ = "interactions"

    id = Column(Integer, primary_key=True, index=True)
    hcp_name = Column(String(100), index=True, nullable=False)
    date = Column(String(20), nullable=False)
    sentiment = Column(String(50), nullable=True)
    products_discussed = Column(String(200), nullable=True)  # Store as comma-separated strings
    summary = Column(Text, nullable=True)
    materials_shared = Column(String(200), nullable=True)     # Store as comma-separated strings
    follow_up_date = Column(String(20), nullable=True)
    next_action = Column(String(300), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
