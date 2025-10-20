"""
Pydantic schemas for security-related entities.
"""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Union

from pydantic import BaseModel, Field


class SeverityLevel(str, Enum):
    """Severity levels for security issues."""
    
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class SecurityIssueBase(BaseModel):
    """Base schema for security issues."""
    
    type: str
    severity: SeverityLevel
    description: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    recommendation: Optional[str] = None
    cve_id: Optional[str] = None
    references: Optional[List[str]] = None


class SecurityIssueCreate(SecurityIssueBase):
    """Schema for creating security issues."""
    
    pass


class SecurityIssue(SecurityIssueBase):
    """Schema for security issues."""
    
    id: int
    scan_result_id: str
    
    class Config:
        orm_mode = True


class ScanResultBase(BaseModel):
    """Base schema for scan results."""
    
    package_id: str
    scan_timestamp: datetime
    summary: Dict[str, int]
    overall_risk_score: float
    passed: bool
    scan_duration_seconds: float


class ScanResultCreate(ScanResultBase):
    """Schema for creating scan results."""
    
    scan_id: str
    issues: List[SecurityIssueCreate]


class ScanResult(ScanResultBase):
    """Schema for scan results."""
    
    scan_id: str
    issues: List[SecurityIssue] = []
    
    class Config:
        orm_mode = True


class ScanResultResponse(ScanResultBase):
    """Schema for scan result responses."""
    
    scan_id: str
    package_name: str
    package_version: str
    issues_count: int
    issues: Optional[List[SecurityIssue]] = None
    
    class Config:
        orm_mode = True


class ScanRequest(BaseModel):
    """Schema for scan requests."""
    
    package_id: str
