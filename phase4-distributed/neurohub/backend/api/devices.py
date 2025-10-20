from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from models import crud, schemas, database
from services.auth import get_current_user

router = APIRouter()

# Dependency to get database session
def get_db():
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/", response_model=List[schemas.Device])
async def read_devices(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: schemas.User = Depends(get_current_user)
):
    """
    Get all devices for the current user.
    """
    if current_user.is_admin:
        devices = crud.get_devices(db, skip=skip, limit=limit)
    else:
        devices = crud.get_devices_by_owner(db, owner_id=current_user.id, skip=skip, limit=limit)
    return devices

@router.post("/", response_model=schemas.Device)
async def create_device(
    device: schemas.DeviceCreate,
    db: Session = Depends(get_db),
    current_user: schemas.User = Depends(get_current_user)
):
    """
    Create a new device.
    """
    # Check if device already exists
    db_device = crud.get_device_by_device_id(db, device_id=device.device_id)
    if db_device:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Device already registered"
        )
    
    return crud.create_device(db=db, device=device, owner_id=current_user.id)

@router.get("/{device_id}", response_model=schemas.DeviceWithRelationships)
async def read_device(
    device_id: str,
    db: Session = Depends(get_db),
    current_user: schemas.User = Depends(get_current_user)
):
    """
    Get a specific device by ID.
    """
    db_device = crud.get_device(db, device_id=device_id)
    if db_device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found"
        )
    
    # Check if the user is the owner or an admin
    if db_device.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this device"
        )
    
    return db_device

@router.put("/{device_id}", response_model=schemas.Device)
async def update_device(
    device_id: str,
    device: schemas.DeviceUpdate,
    db: Session = Depends(get_db),
    current_user: schemas.User = Depends(get_current_user)
):
    """
    Update a device.
    """
    db_device = crud.get_device(db, device_id=device_id)
    if db_device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found"
        )
    
    # Check if the user is the owner or an admin
    if db_device.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this device"
        )
    
    return crud.update_device(db=db, device_id=device_id, device_data=device)

@router.delete("/{device_id}", response_model=schemas.Device)
async def delete_device(
    device_id: str,
    db: Session = Depends(get_db),
    current_user: schemas.User = Depends(get_current_user)
):
    """
    Delete a device.
    """
    db_device = crud.get_device(db, device_id=device_id)
    if db_device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found"
        )
    
    # Check if the user is the owner or an admin
    if db_device.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this device"
        )
    
    return crud.delete_device(db=db, device_id=device_id)

@router.post("/{device_id}/tags/{tag_id}")
async def add_tag_to_device(
    device_id: str,
    tag_id: str,
    db: Session = Depends(get_db),
    current_user: schemas.User = Depends(get_current_user)
):
    """
    Add a tag to a device.
    """
    db_device = crud.get_device(db, device_id=device_id)
    if db_device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found"
        )
    
    # Check if the user is the owner or an admin
    if db_device.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this device"
        )
    
    db_tag = crud.get_tag(db, tag_id=tag_id)
    if db_tag is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found"
        )
    
    db_device = crud.add_tag_to_device(db=db, device_id=device_id, tag_id=tag_id)
    return {"status": "success", "message": "Tag added to device"}

@router.delete("/{device_id}/tags/{tag_id}")
async def remove_tag_from_device(
    device_id: str,
    tag_id: str,
    db: Session = Depends(get_db),
    current_user: schemas.User = Depends(get_current_user)
):
    """
    Remove a tag from a device.
    """
    db_device = crud.get_device(db, device_id=device_id)
    if db_device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found"
        )
    
    # Check if the user is the owner or an admin
    if db_device.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this device"
        )
    
    db_tag = crud.get_tag(db, tag_id=tag_id)
    if db_tag is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found"
        )
    
    db_device = crud.remove_tag_from_device(db=db, device_id=device_id, tag_id=tag_id)
    return {"status": "success", "message": "Tag removed from device"}

@router.get("/{device_id}/metrics", response_model=List[schemas.Metric])
async def read_device_metrics(
    device_id: str,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: schemas.User = Depends(get_current_user)
):
    """
    Get metrics for a specific device.
    """
    db_device = crud.get_device(db, device_id=device_id)
    if db_device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found"
        )
    
    # Check if the user is the owner or an admin
    if db_device.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this device's metrics"
        )
    
    metrics = crud.get_metrics_by_device(db, device_id=device_id, skip=skip, limit=limit)
    return metrics

@router.post("/{device_id}/metrics", response_model=schemas.Metric)
async def create_device_metric(
    device_id: str,
    metric: schemas.MetricCreate,
    db: Session = Depends(get_db),
    current_user: schemas.User = Depends(get_current_user)
):
    """
    Create a metric for a device.
    """
    db_device = crud.get_device(db, device_id=device_id)
    if db_device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found"
        )
    
    # Check if the user is the owner or an admin
    if db_device.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to add metrics to this device"
        )
    
    # Ensure the device_id in the path matches the one in the request body
    if metric.device_id != device_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Device ID in path must match device ID in request body"
        )
    
    return crud.create_metric(db=db, metric=metric)
