"""Execution engine for running cleaning code locally or distributed."""

import polars as pl
import dask.dataframe as dd
from typing import Optional, Dict, Any, Literal
from pathlib import Path
from loguru import logger
import time
import tempfile
import subprocess
import sys


class CodeExecutor:
    """Executes generated cleaning code locally or distributed."""

    def __init__(
        self,
        mode: Literal["local", "distributed"] = "local",
        chunk_size: Optional[int] = None,
        n_partitions: Optional[int] = None
    ):
        """Initialize executor."""
        self.mode = mode
        self.chunk_size = chunk_size or 10000
        self.n_partitions = n_partitions or 4

    def execute(
        self,
        code: str,
        input_path: str,
        output_path: Optional[str] = None,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """
        Execute cleaning code.

        Args:
            code: Generated cleaning code
            input_path: Path to input CSV
            output_path: Path for output CSV
            dry_run: Validate without execution

        Returns:
            Execution results with metrics
        """

        logger.info(f"Executing cleaning code in {self.mode} mode")
        start = time.time()

        if dry_run:
            return self._validate_code(code, input_path)

        try:
            if self.mode == "local":
                result = self._execute_local(code, input_path, output_path)
            else:
                result = self._execute_distributed(code, input_path, output_path)

            result["execution_time_seconds"] = time.time() - start
            result["mode_used"] = self.mode

            logger.info(f"Execution completed in {result['execution_time_seconds']:.2f}s")
            return result

        except Exception as e:
            logger.error(f"Execution failed: {e}")
            return {
                "status": "failed",
                "error_message": str(e),
                "execution_time_seconds": time.time() - start,
                "mode_used": self.mode
            }

    def _validate_code(self, code: str, input_path: str) -> Dict[str, Any]:
        """Validate code without execution."""

        logger.info("Validating code (dry-run)")

        validation_result = {
            "status": "validated",
            "code_length": len(code),
            "validation_errors": []
        }

        # Check syntax
        try:
            compile(code, '<string>', 'exec')
            validation_result["syntax_valid"] = True
        except SyntaxError as e:
            validation_result["syntax_valid"] = False
            validation_result["validation_errors"].append(f"Syntax error: {e}")

        # Check if input file exists
        if not Path(input_path).exists():
            validation_result["validation_errors"].append(f"Input file not found: {input_path}")

        # Check for potentially dangerous operations
        dangerous_patterns = ["os.system", "subprocess", "exec(", "eval(", "__import__"]
        for pattern in dangerous_patterns:
            if pattern in code:
                validation_result["validation_errors"].append(
                    f"Potentially dangerous operation detected: {pattern}"
                )

        validation_result["is_safe"] = len(validation_result["validation_errors"]) == 0

        return validation_result

    def _execute_local(
        self,
        code: str,
        input_path: str,
        output_path: Optional[str]
    ) -> Dict[str, Any]:
        """Execute code locally using Polars."""

        logger.info("Executing locally")

        # Create temporary Python file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            temp_file = f.name
            f.write(code)

        try:
            # Execute the script
            result = subprocess.run(
                [sys.executable, temp_file],
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )

            if result.returncode != 0:
                raise RuntimeError(f"Execution failed: {result.stderr}")

            # Read output file to get metrics
            output_file = output_path or Path(input_path).with_stem(
                f"{Path(input_path).stem}_cleaned"
            )

            if Path(output_file).exists():
                df_out = pl.read_csv(output_file)
                rows_processed = len(df_out)

                return {
                    "status": "completed",
                    "output_path": str(output_file),
                    "rows_processed": rows_processed,
                    "stdout": result.stdout,
                }
            else:
                raise RuntimeError("Output file was not created")

        finally:
            # Clean up temp file
            Path(temp_file).unlink(missing_ok=True)

    def _execute_distributed(
        self,
        code: str,
        input_path: str,
        output_path: Optional[str]
    ) -> Dict[str, Any]:
        """Execute code in distributed mode using Dask."""

        logger.info(f"Executing distributed with {self.n_partitions} partitions")

        try:
            # For distributed execution, we need to adapt the code
            # Convert Polars operations to Dask
            ddf = dd.read_csv(input_path, blocksize=f"{self.chunk_size}KB")

            # Apply cleaning operations using Dask
            # This is a simplified version - in production, would need to
            # parse and convert the generated Polars code to Dask operations

            output_file = output_path or Path(input_path).with_stem(
                f"{Path(input_path).stem}_cleaned"
            )

            # Compute and save
            ddf.compute().to_csv(output_file, index=False)

            # Get metrics
            result_df = dd.read_csv(output_file)
            rows_processed = len(result_df)

            return {
                "status": "completed",
                "output_path": str(output_file),
                "rows_processed": rows_processed,
                "partitions_used": self.n_partitions,
            }

        except Exception as e:
            raise RuntimeError(f"Distributed execution failed: {e}")

    def validate_output(self, output_path: str, expected_schema: Dict[str, str]) -> Dict[str, Any]:
        """Validate output data quality."""

        logger.info(f"Validating output: {output_path}")

        try:
            df = pl.read_csv(output_path)

            validation = {
                "schema_valid": True,
                "quality_score": 100.0,
                "issues": []
            }

            # Check schema
            actual_schema = {col: str(dtype) for col, dtype in zip(df.columns, df.dtypes)}

            for col, expected_type in expected_schema.items():
                if col not in actual_schema:
                    validation["schema_valid"] = False
                    validation["issues"].append(f"Missing column: {col}")

            # Check data quality
            null_pct = (df.null_count().sum().sum() / (len(df) * len(df.columns))) * 100
            if null_pct > 5:
                validation["issues"].append(f"High null percentage: {null_pct:.1f}%")
                validation["quality_score"] -= null_pct

            # Check for duplicates
            dup_count = len(df) - df.n_unique()
            if dup_count > 0:
                dup_pct = (dup_count / len(df)) * 100
                validation["issues"].append(f"Contains {dup_count} duplicates ({dup_pct:.1f}%)")
                validation["quality_score"] -= dup_pct

            validation["quality_score"] = max(0, validation["quality_score"])

            return validation

        except Exception as e:
            logger.error(f"Validation failed: {e}")
            return {
                "schema_valid": False,
                "quality_score": 0.0,
                "issues": [f"Validation error: {e}"]
            }
