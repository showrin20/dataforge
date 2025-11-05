"""Response models for API endpoints."""

from pydantic import BaseModel, Field
from typing import Optional, Dict, List, Any
from datetime import datetime
from enum import Enum


class JobStatus(str, Enum):
    """Job execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ColumnProfile(BaseModel):
    """Profile information for a single column."""

    name: str
    dtype: str
    missing_count: int
    missing_percentage: float
    unique_count: int

    # Statistics (for numeric columns)
    mean: Optional[float] = None
    median: Optional[float] = None
    std: Optional[float] = None
    min_value: Optional[Any] = None
    max_value: Optional[Any] = None

    # Distribution info
    top_values: Optional[List[Dict[str, Any]]] = None

    # Data quality flags
    has_outliers: bool = False
    potential_pii: bool = False
    inferred_semantic_type: Optional[str] = None


class ProfileResponse(BaseModel):
    """Response model for CSV profiling."""

    profile_id: str
    file_name: str
    row_count: int
    column_count: int
    file_size_mb: float

    columns: List[ColumnProfile]

    # Overall data quality
    overall_missing_percentage: float
    duplicate_rows: int

    # Correlations (if requested)
    correlations: Optional[Dict[str, Dict[str, float]]] = None

    # Metadata
    profiled_at: datetime
    processing_time_seconds: float


class CleaningCodeResponse(BaseModel):
    """Response model for generated cleaning code."""

    code_id: str
    generated_code: str

    # Code metadata
    operations: List[str] = Field(..., description="List of cleaning operations applied")
    estimated_runtime: Optional[str] = None

    # AI inference usage
    ai_transformations: Optional[List[Dict[str, str]]] = Field(
        None,
        description="AI-inferred semantic transformations"
    )
    tokens_used: Optional[int] = None

    # Execution recommendations
    recommended_mode: str = Field(..., description="'local' or 'distributed'")
    recommended_chunk_size: Optional[int] = None

    # Metadata
    generated_at: datetime
    generation_time_seconds: float


class ExecutionResponse(BaseModel):
    """Response model for code execution."""

    job_id: str
    status: JobStatus

    # Results (when completed)
    output_path: Optional[str] = None
    rows_processed: Optional[int] = None
    rows_cleaned: Optional[int] = None

    # Quality metrics
    quality_score: Optional[float] = Field(
        None,
        description="Data quality score (0-100)"
    )
    validation_errors: Optional[List[str]] = None

    # Performance
    execution_time_seconds: Optional[float] = None
    mode_used: str

    # Metadata
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
