"""
CRUD operations for security-related entities.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from ..models.security import ScanResult, SecurityIssue
from ..security.scanner import ScanResult as ScanResultModel


async def create_scan_result(db: AsyncSession, scan_result: ScanResultModel, package_id: str) -> ScanResult:
    """
    Create a new scan result in the database.
    
    Args:
        db: Database session
        scan_result: Scan result from the scanner
        package_id: ID of the package that was scanned
        
    Returns:
        The created scan result
    """
    # Create scan result
    db_scan_result = ScanResult(
        scan_id=scan_result.scan_id,
        package_id=package_id,
        scan_timestamp=scan_result.scan_timestamp,
        summary=scan_result.summary,
        overall_risk_score=scan_result.overall_risk_score,
        passed=scan_result.passed,
        scan_duration_seconds=scan_result.scan_duration_seconds
    )
    db.add(db_scan_result)
    await db.flush()
    
    # Create security issues
    for issue in scan_result.issues:
        db_issue = SecurityIssue(
            scan_result_id=db_scan_result.scan_id,
            type=issue.type,
            severity=issue.severity,
            description=issue.description,
            file_path=issue.file_path,
            line_number=issue.line_number,
            recommendation=issue.recommendation,
            cve_id=issue.cve_id,
            references=issue.references
        )
        db.add(db_issue)
    
    await db.commit()
    await db.refresh(db_scan_result)
    return db_scan_result


async def get_scan_result_by_id(db: AsyncSession, scan_id: str) -> Optional[ScanResult]:
    """
    Get a scan result by ID.
    
    Args:
        db: Database session
        scan_id: ID of the scan result
        
    Returns:
        The scan result, or None if not found
    """
    result = await db.execute(select(ScanResult).where(ScanResult.scan_id == scan_id))
    return result.scalars().first()


async def get_scan_results_by_package_id(db: AsyncSession, package_id: str) -> List[ScanResult]:
    """
    Get all scan results for a package.
    
    Args:
        db: Database session
        package_id: ID of the package
        
    Returns:
        List of scan results
    """
    result = await db.execute(
        select(ScanResult)
        .where(ScanResult.package_id == package_id)
        .order_by(ScanResult.scan_timestamp.desc())
    )
    return result.scalars().all()


async def delete_scan_result(db: AsyncSession, scan_id: str) -> bool:
    """
    Delete a scan result.
    
    Args:
        db: Database session
        scan_id: ID of the scan result
        
    Returns:
        True if the scan result was deleted, False if not found
    """
    scan_result = await get_scan_result_by_id(db, scan_id)
    if not scan_result:
        return False
    
    await db.delete(scan_result)
    await db.commit()
    return True
