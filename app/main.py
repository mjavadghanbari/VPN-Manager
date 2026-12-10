"""
VPN Manager - FastAPI Main Application

این ماژول اصلی application است که FastAPI را راه‌اندازی می‌کند
و تمام routers را register می‌کند.
"""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from contextlib import asynccontextmanager
import logging
import time
from pathlib import Path

from app.config import settings
from app.db import init_db, close_db
from app.routers import auth, users, inbounds, outbounds, system

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(settings.log_file),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifecycle manager برای startup و shutdown events
    """
    # Startup
    logger.info("Starting VPN Manager application...")
    
    try:
        # Initialize database
        init_db()
        logger.info("Database initialized successfully")
        
        # Log configuration
        logger.info(f"Server will run on {settings.host}:{settings.port}")
        logger.info(f"Database path: {settings.database_path}")
        logger.info(f"Installation path: {settings.install_path}")
        
        yield
        
    finally:
        # Shutdown
        logger.info("Shutting down VPN Manager application...")
        close_db()
        logger.info("Database connections closed")


# Create FastAPI application
app = FastAPI(
    title="VPN Manager",
    description="پنل مدیریت VPN با پشتیبانی از L2TP، OpenVPN، و WireGuard",
    version=settings.version,
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,  # Swagger UI
    redoc_url="/redoc" if settings.debug else None,  # ReDoc
)


# ============================================================================
# Middleware Configuration
# ============================================================================

# CORS middleware (برای API calls از frontend)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_hosts if settings.allowed_hosts != ["*"] else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Trusted Host middleware (امنیت در production)
if settings.allowed_hosts != ["*"]:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.allowed_hosts
    )


# Request timing middleware (برای monitoring)
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """
    اضافه کردن زمان پردازش به response headers
    و logging تمام requests
    """
    start_time = time.time()
    
    # Log incoming request
    logger.debug(f"{request.method} {request.url.path} - Start")
    
    # Process request
    response = await call_next(request)
    
    # Calculate process time
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = f"{process_time:.4f}"
    
    # Log completed request
    logger.info(
        f"{request.method} {request.url.path} - "
        f"Status: {response.status_code} - "
        f"Time: {process_time:.4f}s"
    )
    
    return response


# Rate limiting middleware (ساده - برای production باید از Redis استفاده شود)
from collections import defaultdict
from datetime import datetime, timedelta

# In-memory rate limit storage (در production باید Redis باشد)
rate_limit_storage = defaultdict(list)
RATE_LIMIT_REQUESTS = 100  # تعداد درخواست
RATE_LIMIT_WINDOW = 60  # در چند ثانیه


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """
    محدود کردن تعداد درخواست‌ها در بازه زمانی مشخص
    """
    # Skip rate limiting for health check
    if request.url.path == "/health":
        return await call_next(request)
    
    # Get client IP
    client_ip = request.client.host
    
    # Clean old requests
    now = datetime.now()
    cutoff = now - timedelta(seconds=RATE_LIMIT_WINDOW)
    rate_limit_storage[client_ip] = [
        req_time for req_time in rate_limit_storage[client_ip]
        if req_time > cutoff
    ]
    
    # Check rate limit
    if len(rate_limit_storage[client_ip]) >= RATE_LIMIT_REQUESTS:
        logger.warning(f"Rate limit exceeded for IP: {client_ip}")
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={
                "error": {
                    "code": "RATE_LIMIT_EXCEEDED",
                    "message": "تعداد درخواست‌های شما بیش از حد مجاز است",
                    "details": {
                        "limit": RATE_LIMIT_REQUESTS,
                        "window_seconds": RATE_LIMIT_WINDOW
                    }
                }
            }
        )
    
    # Add current request
    rate_limit_storage[client_ip].append(now)
    
    return await call_next(request)


# ============================================================================
# Exception Handlers
# ============================================================================

@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    """
    Handler برای 404 errors
    """
    return JSONResponse(
        status_code=404,
        content={
            "error": {
                "code": "NOT_FOUND",
                "message": f"مسیر {request.url.path} پیدا نشد",
                "details": {}
            }
        }
    )


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc):
    """
    Handler برای 500 errors
    """
    logger.error(f"Internal server error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "خطای داخلی سرور رخ داده است",
                "details": {"message": str(exc)} if settings.debug else {}
            }
        }
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc):
    """
    Handler کلی برای همه exceptions
    """
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "UNEXPECTED_ERROR",
                "message": "خطای غیرمنتظره‌ای رخ داد",
                "details": {"message": str(exc)} if settings.debug else {}
            }
        }
    )


# ============================================================================
# API Routers
# ============================================================================

# Register API routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(users.router, prefix="/api/users", tags=["Users"])
app.include_router(inbounds.router, prefix="/api/inbounds", tags=["Inbounds"])
app.include_router(outbounds.router, prefix="/api/outbounds", tags=["Outbounds"])
app.include_router(system.router, prefix="/api/system", tags=["System"])


# ============================================================================
# Static Files & UI
# ============================================================================

# Mount static files directory
static_path = Path(settings.install_path) / "static"
if static_path.exists():
    app.mount("/static", StaticFiles(directory=str(static_path)), name="static")


@app.get("/", response_class=HTMLResponse)
async def root():
    """
    صفحه اصلی - Web UI
    """
    template_path = Path(settings.install_path) / "templates" / "panel.html"
    
    if template_path.exists():
        return template_path.read_text(encoding='utf-8')
    else:
        return """
        <!DOCTYPE html>
        <html dir="rtl" lang="fa">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>VPN Manager</title>
        </head>
        <body style="font-family: Tahoma, Arial; text-align: center; padding: 50px;">
            <h1>🚀 VPN Manager</h1>
            <p>Web UI هنوز آماده نیست. لطفاً از API استفاده کنید.</p>
            <p><a href="/docs">📖 مستندات API (Swagger)</a></p>
        </body>
        </html>
        """


# ============================================================================
# Health Check
# ============================================================================

@app.get("/health")
async def health_check():
    """
    Health check endpoint برای monitoring
    
    این endpoint برای بررسی وضعیت سرویس استفاده می‌شود
    و rate limiting روی آن اعمال نمی‌شود.
    """
    from app.db import get_db
    
    # Check database connection
    db_status = "ok"
    try:
        with get_db() as conn:
            conn.execute("SELECT 1").fetchone()
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        db_status = "error"
    
    # Check vpn-ctl availability
    vpn_ctl_status = "ok"
    try:
        import subprocess
        result = subprocess.run(
            ["sudo", settings.vpn_ctl_path, "check"],
            capture_output=True,
            timeout=5
        )
        if result.returncode != 0:
            vpn_ctl_status = "error"
    except Exception as e:
        logger.error(f"vpn-ctl health check failed: {e}")
        vpn_ctl_status = "error"
    
    # Overall status
    overall_status = "ok" if db_status == "ok" and vpn_ctl_status == "ok" else "degraded"
    
    return {
        "status": overall_status,
        "version": settings.version,
        "components": {
            "database": db_status,
            "vpn_ctl": vpn_ctl_status
        }
    }


@app.get("/api/info")
async def api_info():
    """
    اطلاعات عمومی API
    """
    return {
        "name": "VPN Manager API",
        "version": settings.version,
        "description": "API برای مدیریت VPN users, inbounds, و outbounds",
        "docs_url": "/docs" if settings.debug else None,
        "endpoints": {
            "auth": "/api/auth",
            "users": "/api/users",
            "inbounds": "/api/inbounds",
            "outbounds": "/api/outbounds",
            "system": "/api/system"
        }
    }


# ============================================================================
# Run Application
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    logger.info(f"Starting server on {settings.host}:{settings.port}")
    
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
        access_log=True
    )
