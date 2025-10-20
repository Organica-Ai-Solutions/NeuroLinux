from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta

from . import models, schemas
from services.auth import get_password_hash, verify_password

# User CRUD operations
def get_user(db: Session, user_id: str):
    return db.query(models.User).filter(models.User.id == user_id).first()

def get_user_by_username(db: Session, username: str):
    return db.query(models.User).filter(models.User.username == username).first()

def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()

def get_users(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.User).offset(skip).limit(limit).all()

def create_user(db: Session, user: schemas.UserCreate):
    hashed_password = get_password_hash(user.password)
    db_user = models.User(
        username=user.username,
        email=user.email,
        hashed_password=hashed_password
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def update_user(db: Session, user_id: str, user_data: Dict[str, Any]):
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if db_user:
        for key, value in user_data.items():
            if key == "password":
                setattr(db_user, "hashed_password", get_password_hash(value))
            else:
                setattr(db_user, key, value)
        db.commit()
        db.refresh(db_user)
    return db_user

def delete_user(db: Session, user_id: str):
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if db_user:
        db.delete(db_user)
        db.commit()
    return db_user

# API Key CRUD operations
def get_api_key(db: Session, api_key_id: str):
    return db.query(models.ApiKey).filter(models.ApiKey.id == api_key_id).first()

def get_api_key_by_key(db: Session, key: str):
    return db.query(models.ApiKey).filter(models.ApiKey.key == key).first()

def get_api_keys_by_user(db: Session, user_id: str, skip: int = 0, limit: int = 100):
    return db.query(models.ApiKey).filter(models.ApiKey.user_id == user_id).offset(skip).limit(limit).all()

def create_api_key(db: Session, api_key: schemas.ApiKeyCreate, user_id: str):
    import secrets
    key = secrets.token_urlsafe(32)
    db_api_key = models.ApiKey(
        key=key,
        name=api_key.name,
        user_id=user_id,
        expires_at=datetime.utcnow() + timedelta(days=365)  # 1 year expiry by default
    )
    db.add(db_api_key)
    db.commit()
    db.refresh(db_api_key)
    return db_api_key

def delete_api_key(db: Session, api_key_id: str):
    db_api_key = db.query(models.ApiKey).filter(models.ApiKey.id == api_key_id).first()
    if db_api_key:
        db.delete(db_api_key)
        db.commit()
    return db_api_key

# Device CRUD operations
def get_device(db: Session, device_id: str):
    return db.query(models.Device).filter(models.Device.id == device_id).first()

def get_device_by_device_id(db: Session, device_id: str):
    return db.query(models.Device).filter(models.Device.device_id == device_id).first()

def get_devices(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Device).offset(skip).limit(limit).all()

def get_devices_by_owner(db: Session, owner_id: str, skip: int = 0, limit: int = 100):
    return db.query(models.Device).filter(models.Device.owner_id == owner_id).offset(skip).limit(limit).all()

def create_device(db: Session, device: schemas.DeviceCreate, owner_id: str):
    db_device = models.Device(
        name=device.name,
        device_id=device.device_id,
        owner_id=owner_id,
        status=device.status,
        version=device.version,
        capabilities=device.capabilities,
        metadata=device.metadata
    )
    db.add(db_device)
    db.commit()
    db.refresh(db_device)
    return db_device

def update_device(db: Session, device_id: str, device_data: schemas.DeviceUpdate):
    db_device = db.query(models.Device).filter(models.Device.id == device_id).first()
    if db_device:
        update_data = device_data.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_device, key, value)
        db_device.updated_at = func.now()
        db.commit()
        db.refresh(db_device)
    return db_device

def delete_device(db: Session, device_id: str):
    db_device = db.query(models.Device).filter(models.Device.id == device_id).first()
    if db_device:
        db.delete(db_device)
        db.commit()
    return db_device

# Tag CRUD operations
def get_tag(db: Session, tag_id: str):
    return db.query(models.Tag).filter(models.Tag.id == tag_id).first()

def get_tag_by_name(db: Session, name: str):
    return db.query(models.Tag).filter(models.Tag.name == name).first()

def get_tags(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Tag).offset(skip).limit(limit).all()

def create_tag(db: Session, tag: schemas.TagCreate):
    db_tag = models.Tag(
        name=tag.name,
        description=tag.description
    )
    db.add(db_tag)
    db.commit()
    db.refresh(db_tag)
    return db_tag

def delete_tag(db: Session, tag_id: str):
    db_tag = db.query(models.Tag).filter(models.Tag.id == tag_id).first()
    if db_tag:
        db.delete(db_tag)
        db.commit()
    return db_tag

def add_tag_to_device(db: Session, device_id: str, tag_id: str):
    db_device = db.query(models.Device).filter(models.Device.id == device_id).first()
    db_tag = db.query(models.Tag).filter(models.Tag.id == tag_id).first()
    if db_device and db_tag:
        db_device.tags.append(db_tag)
        db.commit()
        db.refresh(db_device)
    return db_device

def remove_tag_from_device(db: Session, device_id: str, tag_id: str):
    db_device = db.query(models.Device).filter(models.Device.id == device_id).first()
    db_tag = db.query(models.Tag).filter(models.Tag.id == tag_id).first()
    if db_device and db_tag and db_tag in db_device.tags:
        db_device.tags.remove(db_tag)
        db.commit()
        db.refresh(db_device)
    return db_device

# Model CRUD operations
def get_model(db: Session, model_id: str):
    return db.query(models.Model).filter(models.Model.id == model_id).first()

def get_models(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Model).offset(skip).limit(limit).all()

def get_models_by_owner(db: Session, owner_id: str, skip: int = 0, limit: int = 100):
    return db.query(models.Model).filter(models.Model.owner_id == owner_id).offset(skip).limit(limit).all()

def create_model(db: Session, model: schemas.ModelCreate, owner_id: str, size: int, hash: str, path: str):
    db_model = models.Model(
        name=model.name,
        version=model.version,
        description=model.description,
        owner_id=owner_id,
        framework=model.framework,
        size=size,
        hash=hash,
        path=path,
        metadata=model.metadata,
        is_public=model.is_public
    )
    db.add(db_model)
    db.commit()
    db.refresh(db_model)
    return db_model

def update_model(db: Session, model_id: str, model_data: Dict[str, Any]):
    db_model = db.query(models.Model).filter(models.Model.id == model_id).first()
    if db_model:
        for key, value in model_data.items():
            setattr(db_model, key, value)
        db_model.updated_at = func.now()
        db.commit()
        db.refresh(db_model)
    return db_model

def delete_model(db: Session, model_id: str):
    db_model = db.query(models.Model).filter(models.Model.id == model_id).first()
    if db_model:
        db.delete(db_model)
        db.commit()
    return db_model

# Update CRUD operations
def get_update(db: Session, update_id: str):
    return db.query(models.Update).filter(models.Update.id == update_id).first()

def get_updates(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Update).offset(skip).limit(limit).all()

def get_updates_by_device(db: Session, device_id: str, skip: int = 0, limit: int = 100):
    return db.query(models.Update).filter(models.Update.device_id == device_id).offset(skip).limit(limit).all()

def create_update(db: Session, update: schemas.UpdateCreate):
    db_update = models.Update(
        device_id=update.device_id,
        model_id=update.model_id,
        update_type=update.update_type,
        version=update.version,
        metadata=update.metadata
    )
    db.add(db_update)
    db.commit()
    db.refresh(db_update)
    return db_update

def update_update_status(db: Session, update_id: str, status: str, progress: float):
    db_update = db.query(models.Update).filter(models.Update.id == update_id).first()
    if db_update:
        db_update.status = status
        db_update.progress = progress
        db_update.updated_at = func.now()
        if status == "completed":
            db_update.completed_at = func.now()
        db.commit()
        db.refresh(db_update)
    return db_update

# Metric CRUD operations
def get_metric(db: Session, metric_id: str):
    return db.query(models.Metric).filter(models.Metric.id == metric_id).first()

def get_metrics(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Metric).offset(skip).limit(limit).all()

def get_metrics_by_device(db: Session, device_id: str, skip: int = 0, limit: int = 100):
    return db.query(models.Metric).filter(models.Metric.device_id == device_id).offset(skip).limit(limit).all()

def create_metric(db: Session, metric: schemas.MetricCreate):
    db_metric = models.Metric(
        device_id=metric.device_id,
        name=metric.name,
        value=metric.value,
        unit=metric.unit
    )
    db.add(db_metric)
    db.commit()
    db.refresh(db_metric)
    return db_metric

# Federation CRUD operations
def get_federation_job(db: Session, job_id: str):
    return db.query(models.FederationJob).filter(models.FederationJob.id == job_id).first()

def get_federation_jobs(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.FederationJob).offset(skip).limit(limit).all()

def create_federation_job(db: Session, job: schemas.FederationJobCreate):
    db_job = models.FederationJob(
        name=job.name,
        model_id=job.model_id,
        rounds=job.rounds,
        aggregation_method=job.aggregation_method,
        min_devices=job.min_devices,
        max_devices=job.max_devices,
        metadata=job.metadata
    )
    db.add(db_job)
    db.commit()
    db.refresh(db_job)
    return db_job

def update_federation_job_status(db: Session, job_id: str, status: str, current_round: int = None):
    db_job = db.query(models.FederationJob).filter(models.FederationJob.id == job_id).first()
    if db_job:
        db_job.status = status
        if current_round is not None:
            db_job.current_round = current_round
        db_job.updated_at = func.now()
        if status == "completed":
            db_job.completed_at = func.now()
        db.commit()
        db.refresh(db_job)
    return db_job

def get_federation_participants(db: Session, job_id: str, skip: int = 0, limit: int = 100):
    return db.query(models.FederationParticipant).filter(
        models.FederationParticipant.job_id == job_id
    ).offset(skip).limit(limit).all()

def create_federation_participant(db: Session, participant: schemas.FederationParticipantCreate):
    db_participant = models.FederationParticipant(
        job_id=participant.job_id,
        device_id=participant.device_id
    )
    db.add(db_participant)
    db.commit()
    db.refresh(db_participant)
    return db_participant

def update_federation_participant_status(db: Session, participant_id: str, status: str, rounds_completed: int = None):
    db_participant = db.query(models.FederationParticipant).filter(
        models.FederationParticipant.id == participant_id
    ).first()
    if db_participant:
        db_participant.status = status
        if rounds_completed is not None:
            db_participant.rounds_completed = rounds_completed
        db_participant.updated_at = func.now()
        db.commit()
        db.refresh(db_participant)
    return db_participant
