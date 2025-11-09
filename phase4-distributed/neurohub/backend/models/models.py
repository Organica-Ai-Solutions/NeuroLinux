from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, DateTime, Float, JSON, Table
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
from datetime import datetime

from .database import Base

# Helper function to generate UUID
def generate_uuid():
    return str(uuid.uuid4())

# Association table for many-to-many relationships
device_tag_association = Table(
    "device_tag",
    Base.metadata,
    Column("device_id", String, ForeignKey("devices.id")),
    Column("tag_id", String, ForeignKey("tags.id")),
)

# User model
class User(Base):
    __tablename__ = "users"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    username = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    devices = relationship("Device", back_populates="owner")
    models = relationship("Model", back_populates="owner")
    api_keys = relationship("ApiKey", back_populates="user")

# API Key model
class ApiKey(Base):
    __tablename__ = "api_keys"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    key = Column(String, unique=True, index=True)
    name = Column(String)
    user_id = Column(String, ForeignKey("users.id"))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now())
    expires_at = Column(DateTime, nullable=True)
    
    # Relationships
    user = relationship("User", back_populates="api_keys")

# Device model
class Device(Base):
    __tablename__ = "devices"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, index=True)
    device_id = Column(String, unique=True, index=True)
    owner_id = Column(String, ForeignKey("users.id"))
    status = Column(String, default="offline")
    last_seen = Column(DateTime, nullable=True)
    version = Column(String, nullable=True)
    capabilities = Column(JSON, default=dict)
    device_metadata = Column(JSON, default=dict)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    owner = relationship("User", back_populates="devices")
    updates = relationship("Update", back_populates="device")
    metrics = relationship("Metric", back_populates="device")
    tags = relationship("Tag", secondary=device_tag_association, back_populates="devices")

# Tag model
class Tag(Base):
    __tablename__ = "tags"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, unique=True, index=True)
    description = Column(String, nullable=True)
    created_at = Column(DateTime, default=func.now())
    
    # Relationships
    devices = relationship("Device", secondary=device_tag_association, back_populates="tags")

# Model model
class Model(Base):
    __tablename__ = "models"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, index=True)
    version = Column(String)
    description = Column(String, nullable=True)
    owner_id = Column(String, ForeignKey("users.id"))
    framework = Column(String)
    size = Column(Integer)
    hash = Column(String)
    path = Column(String)
    model_metadata = Column(JSON, default=dict)
    is_public = Column(Boolean, default=False)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    owner = relationship("User", back_populates="models")
    updates = relationship("Update", back_populates="model")

# Update model
class Update(Base):
    __tablename__ = "updates"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    device_id = Column(String, ForeignKey("devices.id"))
    model_id = Column(String, ForeignKey("models.id"), nullable=True)
    update_type = Column(String)  # firmware, model, config
    version = Column(String)
    status = Column(String, default="pending")  # pending, in_progress, completed, failed
    progress = Column(Float, default=0.0)
    update_metadata = Column(JSON, default=dict)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    completed_at = Column(DateTime, nullable=True)
    
    # Relationships
    device = relationship("Device", back_populates="updates")
    model = relationship("Model", back_populates="updates")

# Metric model
class Metric(Base):
    __tablename__ = "metrics"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    device_id = Column(String, ForeignKey("devices.id"))
    name = Column(String, index=True)
    value = Column(Float)
    unit = Column(String, nullable=True)
    timestamp = Column(DateTime, default=func.now())
    
    # Relationships
    device = relationship("Device", back_populates="metrics")

# Federation model
class FederationJob(Base):
    __tablename__ = "federation_jobs"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, index=True)
    model_id = Column(String, ForeignKey("models.id"))
    status = Column(String, default="pending")  # pending, in_progress, completed, failed
    rounds = Column(Integer, default=1)
    current_round = Column(Integer, default=0)
    aggregation_method = Column(String, default="fedavg")
    min_devices = Column(Integer, default=1)
    max_devices = Column(Integer, default=100)
    training_metadata = Column(JSON, default=dict)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    completed_at = Column(DateTime, nullable=True)
    
    # Relationships
    model = relationship("Model")
    participants = relationship("FederationParticipant", back_populates="job")

# Federation participant model
class FederationParticipant(Base):
    __tablename__ = "federation_participants"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    job_id = Column(String, ForeignKey("federation_jobs.id"))
    device_id = Column(String, ForeignKey("devices.id"))
    status = Column(String, default="pending")  # pending, training, uploading, completed, failed
    rounds_completed = Column(Integer, default=0)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    job = relationship("FederationJob", back_populates="participants")
    device = relationship("Device")
