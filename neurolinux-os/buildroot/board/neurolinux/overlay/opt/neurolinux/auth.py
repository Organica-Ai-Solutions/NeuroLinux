#!/usr/bin/env python3
"""
🔐 NeuroLinux Authentication Module

JWT-based authentication for NeuroLinux services.

Features:
- JWT token generation and validation
- API key authentication
- Role-based access control
- Rate limiting support
"""

import os
import secrets
import hashlib
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum

from fastapi import HTTPException, Security, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, APIKeyHeader

try:
    import jwt
    JWT_AVAILABLE = True
except ImportError:
    JWT_AVAILABLE = False
    jwt = None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("auth")


# ============================================================================
# CONFIGURATION
# ============================================================================

# Secret key for JWT (should be set via environment variable in production)
SECRET_KEY = os.environ.get("NEUROLINUX_SECRET_KEY", secrets.token_hex(32))
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("TOKEN_EXPIRE_MINUTES", "60"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.environ.get("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

# API Key header
API_KEY_HEADER = "X-API-Key"


class UserRole(str, Enum):
    """User roles for access control"""
    GUEST = "guest"           # Read-only access
    USER = "user"             # Standard access
    ADMIN = "admin"           # Full access
    DEVICE = "device"         # Device-to-device auth
    SERVICE = "service"       # Service-to-service auth


@dataclass
class TokenPayload:
    """JWT token payload"""
    sub: str                  # Subject (user_id or device_id)
    role: UserRole
    exp: datetime
    iat: datetime = field(default_factory=datetime.utcnow)
    jti: Optional[str] = None  # JWT ID for revocation
    device_id: Optional[str] = None
    scopes: List[str] = field(default_factory=list)


@dataclass
class User:
    """User model"""
    id: str
    username: str
    email: Optional[str] = None
    role: UserRole = UserRole.USER
    is_active: bool = True
    api_keys: List[str] = field(default_factory=list)
    devices: List[str] = field(default_factory=list)


# ============================================================================
# IN-MEMORY STORAGE (Replace with database in production)
# ============================================================================

# Simple in-memory user store
_users: Dict[str, User] = {
    "admin": User(
        id="admin",
        username="admin",
        email="admin@neurolinux.local",
        role=UserRole.ADMIN,
        api_keys=[]
    ),
    "demo": User(
        id="demo",
        username="demo",
        email="demo@neurolinux.local",
        role=UserRole.USER,
        api_keys=[]
    )
}

# API key to user mapping
_api_keys: Dict[str, str] = {}

# Revoked tokens (JTI)
_revoked_tokens: set = set()


# ============================================================================
# TOKEN FUNCTIONS
# ============================================================================

def create_access_token(
    subject: str,
    role: UserRole = UserRole.USER,
    expires_delta: Optional[timedelta] = None,
    device_id: Optional[str] = None,
    scopes: Optional[List[str]] = None
) -> str:
    """Create a JWT access token"""
    if not JWT_AVAILABLE:
        raise HTTPException(status_code=500, detail="JWT library not available")
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    jti = secrets.token_hex(16)
    
    payload = {
        "sub": subject,
        "role": role.value,
        "exp": expire,
        "iat": datetime.utcnow(),
        "jti": jti,
        "type": "access"
    }
    
    if device_id:
        payload["device_id"] = device_id
    
    if scopes:
        payload["scopes"] = scopes
    
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(subject: str) -> str:
    """Create a JWT refresh token"""
    if not JWT_AVAILABLE:
        raise HTTPException(status_code=500, detail="JWT library not available")
    
    expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    jti = secrets.token_hex(16)
    
    payload = {
        "sub": subject,
        "exp": expire,
        "iat": datetime.utcnow(),
        "jti": jti,
        "type": "refresh"
    }
    
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> Dict[str, Any]:
    """Decode and validate a JWT token"""
    if not JWT_AVAILABLE:
        raise HTTPException(status_code=500, detail="JWT library not available")
    
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        
        # Check if token is revoked
        if payload.get("jti") in _revoked_tokens:
            raise HTTPException(status_code=401, detail="Token has been revoked")
        
        return payload
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}")


def revoke_token(jti: str):
    """Revoke a token by its JTI"""
    _revoked_tokens.add(jti)


# ============================================================================
# API KEY FUNCTIONS
# ============================================================================

def generate_api_key(user_id: str, prefix: str = "nlx") -> str:
    """Generate a new API key for a user"""
    key = f"{prefix}_{secrets.token_hex(24)}"
    key_hash = hashlib.sha256(key.encode()).hexdigest()
    
    _api_keys[key_hash] = user_id
    
    if user_id in _users:
        _users[user_id].api_keys.append(key_hash)
    
    return key


def validate_api_key(api_key: str) -> Optional[str]:
    """Validate an API key and return the user_id"""
    key_hash = hashlib.sha256(api_key.encode()).hexdigest()
    return _api_keys.get(key_hash)


def revoke_api_key(api_key: str) -> bool:
    """Revoke an API key"""
    key_hash = hashlib.sha256(api_key.encode()).hexdigest()
    
    if key_hash in _api_keys:
        user_id = _api_keys.pop(key_hash)
        if user_id in _users:
            _users[user_id].api_keys.remove(key_hash)
        return True
    
    return False


# ============================================================================
# FASTAPI DEPENDENCIES
# ============================================================================

security = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name=API_KEY_HEADER, auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security),
    api_key: Optional[str] = Security(api_key_header)
) -> Optional[User]:
    """
    Get current user from JWT token or API key
    
    Returns None for unauthenticated requests (allows optional auth)
    """
    # Try JWT token first
    if credentials:
        try:
            payload = decode_token(credentials.credentials)
            user_id = payload.get("sub")
            
            if user_id in _users:
                return _users[user_id]
            
            # Create temporary user from token
            return User(
                id=user_id,
                username=user_id,
                role=UserRole(payload.get("role", "user"))
            )
        except HTTPException:
            pass
    
    # Try API key
    if api_key:
        user_id = validate_api_key(api_key)
        if user_id and user_id in _users:
            return _users[user_id]
    
    return None


async def require_auth(
    user: Optional[User] = Depends(get_current_user)
) -> User:
    """Require authentication - raises 401 if not authenticated"""
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"}
        )
    return user


async def require_admin(
    user: User = Depends(require_auth)
) -> User:
    """Require admin role"""
    if user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


def require_role(allowed_roles: List[UserRole]):
    """Create a dependency that requires specific roles"""
    async def role_checker(user: User = Depends(require_auth)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Required role: {[r.value for r in allowed_roles]}"
            )
        return user
    return role_checker


def require_scope(required_scopes: List[str]):
    """Create a dependency that requires specific scopes"""
    async def scope_checker(
        credentials: HTTPAuthorizationCredentials = Security(security)
    ) -> Dict[str, Any]:
        payload = decode_token(credentials.credentials)
        token_scopes = payload.get("scopes", [])
        
        for scope in required_scopes:
            if scope not in token_scopes:
                raise HTTPException(
                    status_code=403,
                    detail=f"Required scope: {scope}"
                )
        
        return payload
    return scope_checker


# ============================================================================
# RATE LIMITING
# ============================================================================

from collections import defaultdict
import time

# Rate limit storage: {key: [(timestamp, count)]}
_rate_limits: Dict[str, List[tuple]] = defaultdict(list)

# Rate limit configuration
RATE_LIMIT_REQUESTS = int(os.environ.get("RATE_LIMIT_REQUESTS", "100"))
RATE_LIMIT_WINDOW = int(os.environ.get("RATE_LIMIT_WINDOW", "60"))  # seconds


def check_rate_limit(key: str, limit: int = None, window: int = None) -> bool:
    """
    Check if request is within rate limit
    
    Returns True if allowed, False if rate limited
    """
    limit = limit or RATE_LIMIT_REQUESTS
    window = window or RATE_LIMIT_WINDOW
    
    now = time.time()
    cutoff = now - window
    
    # Clean old entries
    _rate_limits[key] = [(ts, c) for ts, c in _rate_limits[key] if ts > cutoff]
    
    # Count requests in window
    total = sum(c for _, c in _rate_limits[key])
    
    if total >= limit:
        return False
    
    # Add this request
    _rate_limits[key].append((now, 1))
    return True


async def rate_limit_dependency(request: Request):
    """FastAPI dependency for rate limiting"""
    # Use IP address as rate limit key
    client_ip = request.client.host if request.client else "unknown"
    
    if not check_rate_limit(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Please try again later.",
            headers={"Retry-After": str(RATE_LIMIT_WINDOW)}
        )


# ============================================================================
# USER MANAGEMENT
# ============================================================================

def create_user(
    username: str,
    email: Optional[str] = None,
    role: UserRole = UserRole.USER
) -> User:
    """Create a new user"""
    user_id = username.lower()
    
    if user_id in _users:
        raise ValueError(f"User {username} already exists")
    
    user = User(
        id=user_id,
        username=username,
        email=email,
        role=role
    )
    
    _users[user_id] = user
    return user


def get_user(user_id: str) -> Optional[User]:
    """Get a user by ID"""
    return _users.get(user_id)


def delete_user(user_id: str) -> bool:
    """Delete a user"""
    if user_id in _users:
        # Revoke all API keys
        user = _users[user_id]
        for key_hash in user.api_keys:
            if key_hash in _api_keys:
                del _api_keys[key_hash]
        
        del _users[user_id]
        return True
    return False


# ============================================================================
# DEVICE AUTHENTICATION
# ============================================================================

def create_device_token(device_id: str, user_id: str) -> str:
    """Create a token for device authentication"""
    return create_access_token(
        subject=user_id,
        role=UserRole.DEVICE,
        device_id=device_id,
        expires_delta=timedelta(days=30),  # Longer expiry for devices
        scopes=["device:read", "device:write", "llm:generate"]
    )


def validate_device_token(token: str) -> Optional[Dict[str, Any]]:
    """Validate a device token"""
    try:
        payload = decode_token(token)
        if payload.get("role") == UserRole.DEVICE.value:
            return payload
    except:
        pass
    return None


# ============================================================================
# SECURITY HEADERS MIDDLEWARE
# ============================================================================

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses"""
    
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        
        # Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'self'"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        
        return response


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def hash_password(password: str) -> str:
    """Hash a password (simple implementation - use bcrypt in production)"""
    return hashlib.sha256(password.encode()).hexdigest()


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against its hash"""
    return hash_password(password) == hashed
