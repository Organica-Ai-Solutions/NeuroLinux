"""
SQLAlchemy models for security-related entities.
"""

import enum
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy import Column, DateTime, Enum, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import relationship

from ..db.base_class import Base


class SeverityLevel(str, enum.Enum):
    """Severity levels for security issues."""
    
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class SecurityIssue(Base):
    """Security issue found in a package scan."""
    
    __tablename__ = "security_issues"
    
    id = Column(Integer, primary_key=True, index=True)
    scan_result_id = Column(String, ForeignKey("scan_results.scan_id"), nullable=False)
    type = Column(String, nullable=False)
    severity = Column(Enum(SeverityLevel), nullable=False)
    description = Column(Text, nullable=False)
    file_path = Column(String)
    line_number = Column(Integer)
    recommendation = Column(Text)
    cve_id = Column(String)
    references = Column(JSON)  # List of reference URLs
    
    # Relationship
    scan_result = relationship("ScanResult", back_populates="issues")


class ScanResult(Base):
    """Result of a security scan on a package."""
    
    __tablename__ = "scan_results"
    
    scan_id = Column(String, primary_key=True, index=True)
    package_id = Column(String, ForeignKey("packages.id"), nullable=False)
    scan_timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    summary = Column(JSON, nullable=False)  # Count of issues by severity
    overall_risk_score = Column(Float, nullable=False)
    passed = Column(Integer, nullable=False)  # 0 = failed, 1 = passed
    scan_duration_seconds = Column(Float, nullable=False)
    
    # Relationships
    package = relationship("Package", back_populates="scan_results")
    issues = relationship("SecurityIssue", back_populates="scan_result", cascade="all, delete-orphan")
