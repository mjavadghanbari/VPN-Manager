"""
Authentication Router

مدیریت authentication، login، و token generation
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from datetime import datetime, timedelta
from typing import Optional
import jwt
import logging
from passlib.context import CryptContext

from app.config import settings
from app.db import get_db

logger = logging.getLogger(__name__)

router = APIRouter()

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# OAuth2 scheme برای token authentication
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


# ============================================================================
# Pydantic Models
# ============================================================================

class LoginRequest(BaseModel):
    """درخواست login"""
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=8)


class LoginResponse(BaseModel):
    """پاسخ موفق login"""
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class ChangePasswordRequest(BaseModel):
    """درخواست تغییر رمز عبور"""
    old_password: str = Field(..., min_length=8)
    new_password: str = Field(..., min_length=8, max_length=64)


class TokenData(BaseModel):
    """اطلاعات داخل token"""
    username: str
    exp: datetime


# ============================================================================
# Helper Functions
# ============================================================================

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    تایید صحت رمز عبور
    """
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """
    Hash کردن رمز عبور
    """
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    ایجاد JWT token
    
    Args:
        data: اطلاعاتی که باید در token باشد
        expires_delta: مدت زمان اعتبار token
    
    Returns:
        JWT token string
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(seconds=settings.token_expire_seconds)
    
    to_encode.update({"exp": expire})
    
    encoded_jwt = jwt.encode(
        to_encode,
        settings.secret_key,
        algorithm="HS256"
    )
    
    return encoded_jwt


def verify_admin_credentials(username: str, password: str) -> bool:
    """
    تایید اعتبار admin credentials
    
    این تابع رمز admin را از فایل می‌خواند و تایید می‌کند
    """
    from pathlib import Path
    
    creds_file = Path(settings.install_path) / ".admin_credentials"
    
    if not creds_file.exists():
        logger.error("Admin credentials file not found")
        return False
    
    try:
        content = creds_file.read_text().strip()
        stored_username, stored_password_hash = content.split(":", 1)
        
        if username != stored_username:
            return False
        
        return verify_password(password, stored_password_hash)
        
    except Exception as e:
        logger.error(f"Error reading admin credentials: {e}")
        return False


async def get_current_user(token: str = Depends(oauth2_scheme)) -> str:
    """
    دریافت کاربر فعلی از token
    
    این dependency را می‌توان در endpoint های محافظت شده استفاده کرد
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="اعتبار سنجی ناموفق بود",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=["HS256"]
        )
        username: str = payload.get("sub")
        
        if username is None:
            raise credentials_exception
        
        # Check expiration
        exp = payload.get("exp")
        if exp is None or datetime.utcnow() > datetime.fromtimestamp(exp):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token منقضی شده است",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        return username
        
    except jwt.PyJWTError as e:
        logger.warning(f"JWT decode error: {e}")
        raise credentials_exception


# ============================================================================
# API Endpoints
# ============================================================================

@router.post("/login", response_model=LoginResponse)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """
    ورود به سیستم و دریافت access token
    
    **نمونه درخواست:**
    ```json
    {
        "username": "admin",
        "password": "your_password"
    }
    ```
    
    **پاسخ موفق:**
    ```json
    {
        "access_token": "eyJhbGc...",
        "token_type": "bearer",
        "expires_in": 86400
    }
    ```
    """
    # Verify credentials
    if not verify_admin_credentials(form_data.username, form_data.password):
        logger.warning(f"Failed login attempt for username: {form_data.username}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="نام کاربری یا رمز عبور اشتباه است",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Create access token
    access_token = create_access_token(
        data={"sub": form_data.username}
    )
    
    logger.info(f"Successful login for user: {form_data.username}")
    
    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.token_expire_seconds
    )


@router.post("/login-json", response_model=LoginResponse)
async def login_json(login_data: LoginRequest):
    """
    ورود به سیستم با JSON (alternative endpoint)
    
    این endpoint مشابه /login است اما JSON می‌پذیرد
    """
    if not verify_admin_credentials(login_data.username, login_data.password):
        logger.warning(f"Failed login attempt for username: {login_data.username}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="نام کاربری یا رمز عبور اشتباه است"
        )
    
    access_token = create_access_token(
        data={"sub": login_data.username}
    )
    
    logger.info(f"Successful login for user: {login_data.username}")
    
    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.token_expire_seconds
    )


@router.get("/verify")
async def verify_token(current_user: str = Depends(get_current_user)):
    """
    تایید اعتبار token فعلی
    
    این endpoint برای بررسی معتبر بودن token استفاده می‌شود
    """
    return {
        "valid": True,
        "username": current_user
    }


@router.put("/change-password")
async def change_password(
    request: ChangePasswordRequest,
    current_user: str = Depends(get_current_user)
):
    """
    تغییر رمز عبور admin
    
    **نمونه درخواست:**
    ```json
    {
        "old_password": "current_password",
        "new_password": "new_secure_password"
    }
    ```
    """
    from pathlib import Path
    
    # Verify old password
    if not verify_admin_credentials(current_user, request.old_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="رمز عبور فعلی اشتباه است"
        )
    
    # Validate new password strength
    if len(request.new_password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="رمز عبور جدید باید حداقل 8 کاراکتر باشد"
        )
    
    if request.old_password == request.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="رمز عبور جدید نباید با رمز فعلی یکسان باشد"
        )
    
    # Hash new password
    new_password_hash = get_password_hash(request.new_password)
    
    # Save to file
    creds_file = Path(settings.install_path) / ".admin_credentials"
    
    try:
        # Backup old credentials
        backup_file = creds_file.with_suffix('.bak')
        if creds_file.exists():
            backup_file.write_text(creds_file.read_text())
        
        # Write new credentials
        creds_file.write_text(f"{current_user}:{new_password_hash}")
        creds_file.chmod(0o600)  # Secure permissions
        
        logger.info(f"Password changed successfully for user: {current_user}")
        
        return {
            "message": "رمز عبور با موفقیت تغییر کرد",
            "changed_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to change password: {e}")
        
        # Restore backup if write failed
        if backup_file.exists() and not creds_file.exists():
            backup_file.rename(creds_file)
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="خطا در تغییر رمز عبور"
        )


@router.post("/logout")
async def logout(current_user: str = Depends(get_current_user)):
    """
    خروج از سیستم
    
    در حال حاضر JWT stateless است، پس logout سمت client انجام می‌شود
    این endpoint فقط برای logging است
    """
    logger.info(f"User logged out: {current_user}")
    
    return {
        "message": "با موفقیت خارج شدید",
        "note": "لطفاً token را از client حذف کنید"
    }


@router.get("/me")
async def get_current_user_info(current_user: str = Depends(get_current_user)):
    """
    اطلاعات کاربر فعلی
    """
    return {
        "username": current_user,
        "role": "admin",
        "permissions": ["all"]
    }
