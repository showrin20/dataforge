"""DataForge FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
import sys

from app.api.routes import router
from config import settings

# Configure logging
logger.remove()
logger.add(
    sys.stderr,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
    level=settings.log_level
)
logger.add(
    settings.log_file,
    rotation="500 MB",
    retention="10 days",
    level=settings.log_level
)

# Initialize FastAPI app
app = FastAPI(
    title="DataForge",
    description="AI-powered CSV data cleaning and profiling API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router, prefix="/api/v1", tags=["DataForge"])


@app.on_event("startup")
async def startup_event():
    """Application startup tasks."""
    logger.info("Starting DataForge API")
    logger.info(f"Debug mode: {settings.debug}")
    logger.info(f"API host: {settings.api_host}:{settings.api_port}")

    # Create necessary directories
    import os
    os.makedirs("data/uploads", exist_ok=True)
    os.makedirs("data/outputs", exist_ok=True)
    os.makedirs("data/jobs", exist_ok=True)
    os.makedirs("data/generated_code", exist_ok=True)
    os.makedirs("logs", exist_ok=True)


@app.on_event("shutdown")
async def shutdown_event():
    """Application shutdown tasks."""
    logger.info("Shutting down DataForge API")


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "service": "DataForge",
        "version": "0.1.0",
        "description": "AI-powered CSV data cleaning and profiling API",
        "docs": "/docs",
        "health": "/api/v1/health",
        "endpoints": {
            "upload": "POST /api/v1/upload - Upload CSV file",
            "inspect": "POST /api/v1/inspect - Profile dataset",
            "map": "POST /api/v1/map - AI schema mapping",
            "generate_code": "POST /api/v1/generate-code - Generate cleaning code",
            "run": "POST /api/v1/run - Execute cleaning code",
            "merge": "POST /api/v1/merge - Merge datasets",
            "report": "POST /api/v1/report - Generate EDA report"
        }
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        workers=1 if settings.debug else settings.api_workers
    )
