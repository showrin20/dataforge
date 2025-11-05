"""Request models for API endpoints."""

from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, List, Literal
from datetime import datetime


class ProfileRequest(BaseModel):
    """Request model for CSV profiling."""

    file_path: Optional[str] = Field(None, description="Path to CSV file on server")
    sample_size: Optional[int] = Field(None, description="Number of rows to sample for profiling")
    include_correlations: bool = Field(True, description="Include correlation analysis")
    include_distributions: bool = Field(True, description="Include distribution plots")

    @validator('sample_size')
    def validate_sample_size(cls, v):
        if v is not None and v <= 0:
            raise ValueError("sample_size must be positive")
        return v


class SchemaMapping(BaseModel):
    """Schema mapping for semantic column understanding."""

    source_column: str
    target_name: Optional[str] = None
    semantic_type: Optional[str] = Field(
        None,
        description="Semantic type (email, phone, address, currency, etc.)"
    )
    transform_hint: Optional[str] = Field(
        None,
        description="Natural language hint for transformation"
    )


class CleaningRequest(BaseModel):
    """Request model for generating cleaning code."""

    file_path: Optional[str] = Field(None, description="Path to CSV file")
    profile_id: Optional[str] = Field(None, description="Previously generated profile ID")

    # Cleaning operations
    handle_missing: Literal["drop", "fill_mean", "fill_median", "fill_mode", "forward_fill", "custom"] = "drop"
    remove_duplicates: bool = True
    outlier_detection: Literal["none", "iqr", "zscore", "isolation_forest"] = "iqr"

    # Schema mapping (for AI semantic inference)
    schema_mappings: Optional[List[SchemaMapping]] = Field(
        None,
        description="Column mappings for semantic transformations"
    )

    # Custom transformations (natural language)
    custom_transformations: Optional[List[str]] = Field(
        None,
        description="Natural language descriptions of custom transformations"
    )

    # Code generation preferences
    optimize_for: Literal["speed", "memory", "readability"] = "speed"
    include_validation: bool = True


class ExecutionRequest(BaseModel):
    """Request model for executing cleaning code."""

    code_id: str = Field(..., description="Generated cleaning code ID")
    file_path: str = Field(..., description="Input CSV file path")
    output_path: Optional[str] = Field(None, description="Output CSV file path")

    # Execution mode
    mode: Literal["local", "distributed"] = "local"

    # Distributed execution settings
    chunk_size: Optional[int] = Field(None, description="Chunk size for distributed processing")
    n_partitions: Optional[int] = Field(None, description="Number of Dask partitions")

    # Validation
    dry_run: bool = Field(False, description="Validate code without execution")
    validate_output: bool = Field(True, description="Validate output data quality")
