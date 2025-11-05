"""API route definitions for DataForge."""

from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from typing import List, Optional
import uuid
from datetime import datetime
from loguru import logger

from app.models.requests import (
    ProfileRequest,
    CleaningRequest,
    ExecutionRequest,
    SchemaMapping
)
from app.models.responses import (
    ProfileResponse,
    CleaningCodeResponse,
    ExecutionResponse,
    JobStatus,
    ColumnProfile
)
from app.core import (
    PolarsProfiler,
    CleaningCodeGenerator,
    CodeExecutor,
    DatasetFusion,
    DataReporter
)
from app.ai import SemanticMapper
from app.utils.storage import storage

router = APIRouter()


@router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """
    Upload a CSV file for processing.

    Returns file_id for use in subsequent operations.
    """
    try:
        content = await file.read()

        if not file.filename.endswith('.csv'):
            raise HTTPException(status_code=400, detail="Only CSV files are supported")

        result = await storage.save_upload(content, file.filename)

        return {
            "status": "success",
            "file_id": result["file_id"],
            "file_path": result["file_path"],
            "filename": result["original_filename"],
            "size_mb": len(content) / (1024 * 1024)
        }

    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/inspect", response_model=ProfileResponse)
async def inspect_dataset(request: ProfileRequest):
    """
    Fast intelligent inspection of CSV dataset.

    Performs Polars-based profiling with:
    - Column type detection
    - Missing value analysis
    - Statistical summaries
    - Data quality assessment
    """
    try:
        if not request.file_path:
            raise HTTPException(status_code=400, detail="file_path is required")

        logger.info(f"Inspecting dataset: {request.file_path}")

        profiler = PolarsProfiler(
            request.file_path,
            sample_size=request.sample_size
        )

        profile_data = profiler.profile()

        # Generate profile ID
        profile_id = storage.generate_id("profile_")

        # Convert to response model
        response = ProfileResponse(
            profile_id=profile_id,
            file_name=profile_data["file_name"],
            row_count=profile_data["row_count"],
            column_count=profile_data["column_count"],
            file_size_mb=profile_data["file_size_mb"],
            columns=[ColumnProfile(**col) for col in profile_data["columns"]],
            overall_missing_percentage=profile_data["overall_missing_percentage"],
            duplicate_rows=profile_data["duplicate_rows"],
            correlations=profile_data.get("correlations") if request.include_correlations else None,
            profiled_at=datetime.now(),
            processing_time_seconds=profile_data["processing_time_seconds"]
        )

        return response

    except Exception as e:
        logger.error(f"Inspection failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/map")
async def map_schema(file_path: str, target_schema: Optional[dict] = None):
    """
    AI-powered semantic schema mapping.

    Uses Claude to map unknown columns to standardized schema.
    """
    try:
        logger.info(f"Mapping schema for: {file_path}")

        # Load sample data
        profiler = PolarsProfiler(file_path, sample_size=100)
        profiler.load_data()

        columns = profiler.df.columns
        sample_data = {col: profiler.df[col].to_list()[:10] for col in columns}

        # Use AI to map schema
        mapper = SemanticMapper()
        mapping = mapper.map_schema(columns, sample_data, target_schema)

        return {
            "status": "success",
            "source_file": file_path,
            "column_count": len(columns),
            "mappings": mapping,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Schema mapping failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate-code", response_model=CleaningCodeResponse)
async def generate_cleaning_code(request: CleaningRequest):
    """
    Generate deterministic cleaning code from operations.

    Template-driven code generation (no hallucination).
    """
    try:
        if not request.file_path:
            raise HTTPException(status_code=400, detail="file_path is required")

        logger.info(f"Generating cleaning code for: {request.file_path}")

        # Get schema
        profiler = PolarsProfiler(request.file_path, sample_size=100)
        schema = profiler.get_schema()

        # Build operations list
        operations = []

        if request.remove_duplicates:
            operations.append("remove_duplicates")

        if request.handle_missing != "custom":
            operations.append(f"handle_missing:{request.handle_missing}")

        if request.outlier_detection != "none":
            operations.append(f"remove_outliers:{request.outlier_detection}")

        # Handle AI-based transformations
        ai_transformations = []
        if request.schema_mappings:
            mapper = SemanticMapper()
            for mapping in request.schema_mappings:
                if mapping.transform_hint:
                    sample_data = profiler.df[mapping.source_column].to_list()[:10]
                    transform_code = mapper.infer_transformations(
                        mapping.source_column,
                        sample_data,
                        mapping.transform_hint
                    )
                    ai_transformations.append({
                        "column": mapping.source_column,
                        "hint": mapping.transform_hint,
                        "code": transform_code
                    })

        # Generate code
        generator = CleaningCodeGenerator()
        code = generator.generate_code(operations, schema, request.file_path, request.optimize_for)

        # Save code
        code_id = storage.save_code(code)

        # Determine recommended execution mode
        row_count = profiler.load_data()
        recommended_mode = "distributed" if len(profiler.df) > 100000 else "local"

        response = CleaningCodeResponse(
            code_id=code_id,
            generated_code=code,
            operations=operations,
            estimated_runtime="< 1 min" if recommended_mode == "local" else "1-5 min",
            ai_transformations=ai_transformations if ai_transformations else None,
            tokens_used=len(str(ai_transformations)) if ai_transformations else 0,
            recommended_mode=recommended_mode,
            recommended_chunk_size=10000 if recommended_mode == "distributed" else None,
            generated_at=datetime.now(),
            generation_time_seconds=0.5
        )

        return response

    except Exception as e:
        logger.error(f"Code generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/run", response_model=ExecutionResponse)
async def run_cleaning_code(request: ExecutionRequest, background_tasks: BackgroundTasks):
    """
    Execute cleaning code locally or distributed.

    Supports dry-run validation and async execution.
    """
    try:
        logger.info(f"Executing code {request.code_id} in {request.mode} mode")

        # Load code
        code = storage.load_code(request.code_id)

        # Create job
        job_id = storage.generate_id("job_")

        # Determine output path
        output_path = request.output_path or storage.get_output_path(job_id)

        # Initialize executor
        executor = CodeExecutor(
            mode=request.mode,
            chunk_size=request.chunk_size,
            n_partitions=request.n_partitions
        )

        if request.dry_run:
            # Validate only
            result = executor.execute(code, request.file_path, output_path, dry_run=True)

            return ExecutionResponse(
                job_id=job_id,
                status=JobStatus.PENDING,
                validation_errors=result.get("validation_errors"),
                mode_used=request.mode
            )

        # Execute synchronously for now (can be made async with background tasks)
        result = executor.execute(code, request.file_path, output_path, dry_run=False)

        # Validate output if requested
        validation = None
        if request.validate_output and result.get("status") == "completed":
            profiler = PolarsProfiler(request.file_path, sample_size=100)
            expected_schema = profiler.get_schema()
            validation = executor.validate_output(result["output_path"], expected_schema)

        response = ExecutionResponse(
            job_id=job_id,
            status=JobStatus.COMPLETED if result.get("status") == "completed" else JobStatus.FAILED,
            output_path=result.get("output_path"),
            rows_processed=result.get("rows_processed"),
            rows_cleaned=result.get("rows_processed"),  # TODO: Calculate actual cleaned rows
            quality_score=validation["quality_score"] if validation else None,
            validation_errors=validation["issues"] if validation else None,
            execution_time_seconds=result.get("execution_time_seconds"),
            mode_used=result.get("mode_used", request.mode),
            started_at=datetime.now(),
            completed_at=datetime.now(),
            error_message=result.get("error_message")
        )

        # Save job state
        await storage.save_job_state(job_id, response.dict())

        return response

    except Exception as e:
        logger.error(f"Execution failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/merge")
async def merge_datasets(dataset_paths: List[str], output_path: Optional[str] = None):
    """
    Intelligently merge multiple CSV datasets.

    Auto-detects compatible schemas and generates merge strategy.
    """
    try:
        if len(dataset_paths) < 2:
            raise HTTPException(status_code=400, detail="Need at least 2 datasets to merge")

        logger.info(f"Merging {len(dataset_paths)} datasets")

        fusion = DatasetFusion()

        # Auto-merge
        result = fusion.auto_merge(dataset_paths, output_path)

        return {
            "status": "success" if result["status"] == "success" else "failed",
            "output_path": result.get("output_path"),
            "rows": result.get("rows"),
            "columns": result.get("columns"),
            "datasets_merged": result.get("datasets_merged"),
            "merge_strategy": result.get("join_type"),
            "error": result.get("error")
        }

    except Exception as e:
        logger.error(f"Merge failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/report")
async def generate_report(
    file_path: str,
    include_plots: bool = True,
    compare_with: Optional[str] = None
):
    """
    Generate comprehensive EDA report with pre/post-clean comparison.
    """
    try:
        logger.info(f"Generating report for: {file_path}")

        reporter = DataReporter(file_path)
        report = reporter.generate_report(include_plots=include_plots)

        # Add comparison if requested
        if compare_with:
            comparison = reporter.compare_datasets(compare_with, file_path)
            report["comparison"] = comparison

        return {
            "status": "success",
            "report": report,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Report generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/jobs/{job_id}")
async def get_job_status(job_id: str):
    """Get status of a running or completed job."""
    try:
        state = await storage.load_job_state(job_id)
        return state
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "DataForge",
        "version": "0.1.0",
        "timestamp": datetime.now().isoformat()
    }
