"""
NeuroHub - Storage Service
Handles file storage and retrieval
"""

import os
import shutil
from pathlib import Path
from typing import Optional, BinaryIO
import logging
import hashlib

logger = logging.getLogger(__name__)

STORAGE_PATH = Path("/var/lib/neurohub/storage")


class StorageService:
    """File storage service"""
    
    def __init__(self, base_path: Optional[Path] = None):
        self.base_path = base_path or STORAGE_PATH
        self.base_path.mkdir(parents=True, exist_ok=True)
    
    def save_file(self, file_data: BinaryIO, filename: str, category: str = "general") -> dict:
        """Save a file to storage"""
        try:
            # Create category directory
            category_path = self.base_path / category
            category_path.mkdir(parents=True, exist_ok=True)
            
            # Generate unique filename
            file_hash = hashlib.sha256(file_data.read()).hexdigest()[:16]
            file_data.seek(0)
            
            safe_filename = f"{file_hash}_{filename}"
            file_path = category_path / safe_filename
            
            # Save file
            with open(file_path, "wb") as f:
                shutil.copyfileobj(file_data, f)
            
            logger.info(f"Saved file: {safe_filename}")
            
            return {
                "filename": safe_filename,
                "path": str(file_path),
                "category": category,
                "size": file_path.stat().st_size
            }
        except Exception as e:
            logger.error(f"Error saving file: {e}")
            raise
    
    def get_file(self, filename: str, category: str = "general") -> Optional[Path]:
        """Get a file from storage"""
        try:
            file_path = self.base_path / category / filename
            if file_path.exists():
                return file_path
            return None
        except Exception as e:
            logger.error(f"Error getting file: {e}")
            return None
    
    def delete_file(self, filename: str, category: str = "general") -> bool:
        """Delete a file from storage"""
        try:
            file_path = self.base_path / category / filename
            if file_path.exists():
                file_path.unlink()
                logger.info(f"Deleted file: {filename}")
                return True
            return False
        except Exception as e:
            logger.error(f"Error deleting file: {e}")
            return False
    
    def list_files(self, category: str = "general") -> list:
        """List files in a category"""
        try:
            category_path = self.base_path / category
            if not category_path.exists():
                return []
            
            files = []
            for file_path in category_path.iterdir():
                if file_path.is_file():
                    files.append({
                        "filename": file_path.name,
                        "size": file_path.stat().st_size,
                        "modified": file_path.stat().st_mtime
                    })
            return files
        except Exception as e:
            logger.error(f"Error listing files: {e}")
            return []
