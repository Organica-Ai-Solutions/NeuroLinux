"""
Security scanning API endpoints for NeuroStore.
"""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from ....db.session import get_db
from ....models.user import User
from ....models.package import Package
from ....models.security import ScanResult
from ....schemas.security import ScanResultResponse, ScanRequest
from ....security.scanner import scan_package_file
from ....core.auth import get_current_active_user
from ....crud.package import get_package_by_id
from ....crud.security import create_scan_result, get_scan_results_by_package_id

router = APIRouter()


@router.post("/scan", response_model=ScanResultResponse)
async def scan_package(
    package_id: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Scan a package file for security issues.
    
    This endpoint allows users to upload a package file and have it scanned for security issues.
    The scan results are stored in the database and returned to the user.
    """
    # Check if package exists
    package = await get_package_by_id(db, package_id)
    if not package:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Package not found"
        )
    
    # Check if user has permission to scan this package
    if package.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to scan this package"
        )
    
    try:
        # Scan the package
        scan_result = await scan_package_file(
            file,
            package_id,
            package.name,
            package.version
        )
        
        # Store scan result in database
        db_scan_result = await create_scan_result(db, scan_result, package_id)
        
        # Return scan result
        return ScanResultResponse(
            scan_id=db_scan_result.scan_id,
            package_id=db_scan_result.package_id,
            package_name=package.name,
            package_version=package.version,
            scan_timestamp=db_scan_result.scan_timestamp,
            summary=db_scan_result.summary,
            overall_risk_score=db_scan_result.overall_risk_score,
            passed=db_scan_result.passed,
            scan_duration_seconds=db_scan_result.scan_duration_seconds,
            issues_count=len(db_scan_result.issues)
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error scanning package: {str(e)}"
        )


@router.get("/results/{package_id}", response_model=List[ScanResultResponse])
async def get_scan_results(
    package_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get scan results for a package.
    
    This endpoint returns all scan results for a specific package.
    """
    # Check if package exists
    package = await get_package_by_id(db, package_id)
    if not package:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Package not found"
        )
    
    # Check if user has permission to view scan results
    if package.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view scan results for this package"
        )
    
    # Get scan results
    scan_results = await get_scan_results_by_package_id(db, package_id)
    
    # Convert to response model
    return [
        ScanResultResponse(
            scan_id=result.scan_id,
            package_id=result.package_id,
            package_name=package.name,
            package_version=package.version,
            scan_timestamp=result.scan_timestamp,
            summary=result.summary,
            overall_risk_score=result.overall_risk_score,
            passed=result.passed,
            scan_duration_seconds=result.scan_duration_seconds,
            issues_count=len(result.issues)
        )
        for result in scan_results
    ]


@router.get("/results/{package_id}/{scan_id}", response_model=ScanResultResponse)
async def get_scan_result_details(
    package_id: str,
    scan_id: str,
    include_issues: bool = False,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get details for a specific scan result.
    
    This endpoint returns details for a specific scan result, including all issues found if requested.
    """
    # Check if package exists
    package = await get_package_by_id(db, package_id)
    if not package:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Package not found"
        )
    
    # Check if user has permission to view scan results
    if package.owner_id != current_user.id and not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view scan results for this package"
        )
    
    # Get scan results
    scan_results = await get_scan_results_by_package_id(db, package_id)
    
    # Find the specific scan result
    scan_result = next((result for result in scan_results if result.scan_id == scan_id), None)
    
    if not scan_result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan result not found"
        )
    
    # Convert to response model
    response = ScanResultResponse(
        scan_id=scan_result.scan_id,
        package_id=scan_result.package_id,
        package_name=package.name,
        package_version=package.version,
        scan_timestamp=scan_result.scan_timestamp,
        summary=scan_result.summary,
        overall_risk_score=scan_result.overall_risk_score,
        passed=scan_result.passed,
        scan_duration_seconds=scan_result.scan_duration_seconds,
        issues_count=len(scan_result.issues)
    )
    
    # Include issues if requested
    if include_issues:
        response.issues = scan_result.issues
    
    return response
