from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class Package(Base):
    __tablename__ = "packages"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, nullable=False)
    description = Column(Text, nullable=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    is_public = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    owner = relationship("User", back_populates="packages")
    versions = relationship("PackageVersion", back_populates="package", cascade="all, delete-orphan")


class PackageVersion(Base):
    __tablename__ = "package_versions"

    id = Column(Integer, primary_key=True, index=True)
    package_id = Column(Integer, ForeignKey("packages.id"), nullable=False)
    version = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    file_path = Column(String, nullable=False)
    file_size = Column(Integer, nullable=False)  # Size in bytes
    sha256_hash = Column(String, nullable=False)
    downloads = Column(Integer, default=0)
    created_at = Column(DateTime, default=func.now(), nullable=False)

    # Relationships
    package = relationship("Package", back_populates="versions")
    dependencies = relationship("PackageDependency", back_populates="version", cascade="all, delete-orphan")


class PackageDependency(Base):
    __tablename__ = "package_dependencies"

    id = Column(Integer, primary_key=True, index=True)
    version_id = Column(Integer, ForeignKey("package_versions.id"), nullable=False)
    package_name = Column(String, nullable=False)
    version_constraint = Column(String, nullable=False)  # e.g., ">=1.0.0,<2.0.0"

    # Relationships
    version = relationship("PackageVersion", back_populates="dependencies")
