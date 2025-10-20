from pydantic import BaseModel, Field, EmailStr, validator
from typing import List, Dict, Optional, Any, Union
from datetime import datetime
import uuid

# Token schemas
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    username: Optional[str] = None

# User schemas
class UserBase(BaseModel):
    username: str
    email: EmailStr

class UserCreate(UserBase):
    password: str

class User(UserBase):
    id: str
    is_active: bool
    is_admin: bool
    created_at: datetime
    
    class Config:
        orm_mode = True

# API Key schemas
class ApiKeyBase(BaseModel):
    name: str

class ApiKeyCreate(ApiKeyBase):
    pass

class ApiKey(ApiKeyBase):
    id: str
    key: str
    user_id: str
    is_active: bool
    created_at: datetime
    expires_at: Optional[datetime] = None
    
    class Config:
        orm_mode = True

# Device schemas
class DeviceBase(BaseModel):
    name: str
    device_id: str
    status: Optional[str] = "offline"
    version: Optional[str] = None
    capabilities: Optional[Dict[str, Any]] = Field(default_factory=dict)
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)

class DeviceCreate(DeviceBase):
    pass

class DeviceUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = None
    version: Optional[str] = None
    capabilities: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None

class Device(DeviceBase):
    id: str
    owner_id: str
    last_seen: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        orm_mode = True

# Tag schemas
class TagBase(BaseModel):
    name: str
    description: Optional[str] = None

class TagCreate(TagBase):
    pass

class Tag(TagBase):
    id: str
    created_at: datetime
    
    class Config:
        orm_mode = True

# Model schemas
class ModelBase(BaseModel):
    name: str
    version: str
    description: Optional[str] = None
    framework: str
    is_public: bool = False
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)

class ModelCreate(ModelBase):
    pass

class Model(ModelBase):
    id: str
    owner_id: str
    size: int
    hash: str
    path: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        orm_mode = True

# Update schemas
class UpdateBase(BaseModel):
    device_id: str
    model_id: Optional[str] = None
    update_type: str
    version: str
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)

class UpdateCreate(UpdateBase):
    pass

class UpdateStatus(BaseModel):
    status: str
    progress: float = 0.0

class Update(UpdateBase):
    id: str
    status: str
    progress: float
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
    
    class Config:
        orm_mode = True

# Metric schemas
class MetricBase(BaseModel):
    device_id: str
    name: str
    value: float
    unit: Optional[str] = None

class MetricCreate(MetricBase):
    pass

class Metric(MetricBase):
    id: str
    timestamp: datetime
    
    class Config:
        orm_mode = True

# Federation schemas
class FederationJobBase(BaseModel):
    name: str
    model_id: str
    rounds: int = 1
    aggregation_method: str = "fedavg"
    min_devices: int = 1
    max_devices: int = 100
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)

class FederationJobCreate(FederationJobBase):
    pass

class FederationJob(FederationJobBase):
    id: str
    status: str
    current_round: int
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
    
    class Config:
        orm_mode = True

class FederationParticipantBase(BaseModel):
    job_id: str
    device_id: str

class FederationParticipantCreate(FederationParticipantBase):
    pass

class FederationParticipant(FederationParticipantBase):
    id: str
    status: str
    rounds_completed: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        orm_mode = True

# Device with relationships
class DeviceWithRelationships(Device):
    tags: List[Tag] = []
    updates: List[Update] = []
    metrics: List[Metric] = []
    
    class Config:
        orm_mode = True

# Model with relationships
class ModelWithRelationships(Model):
    updates: List[Update] = []
    
    class Config:
        orm_mode = True

# Federation job with relationships
class FederationJobWithRelationships(FederationJob):
    participants: List[FederationParticipant] = []
    model: Model
    
    class Config:
        orm_mode = True
