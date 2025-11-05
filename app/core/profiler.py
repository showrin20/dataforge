"""Fast CSV profiling using Polars."""

import polars as pl
from typing import Dict, List, Any, Optional
from pathlib import Path
import time
from loguru import logger


class PolarsProfiler:
    """High-performance CSV profiler using Polars."""

    def __init__(self, file_path: str, sample_size: Optional[int] = None):
        """Initialize profiler with CSV file path."""
        self.file_path = Path(file_path)
        self.sample_size = sample_size
        self.df: Optional[pl.DataFrame] = None

    def load_data(self) -> pl.DataFrame:
        """Load CSV data using Polars for maximum speed."""
        logger.info(f"Loading CSV from {self.file_path}")
        start = time.time()

        try:
            if self.sample_size:
                # Sample first N rows for faster profiling
                self.df = pl.read_csv(self.file_path, n_rows=self.sample_size)
            else:
                # Use lazy loading for large files
                self.df = pl.scan_csv(self.file_path).collect()

            logger.info(f"Loaded {len(self.df)} rows in {time.time() - start:.2f}s")
            return self.df

        except Exception as e:
            logger.error(f"Failed to load CSV: {e}")
            raise

    def profile_column(self, col_name: str) -> Dict[str, Any]:
        """Profile a single column with comprehensive statistics."""
        col = self.df[col_name]
        col_type = str(col.dtype)

        profile = {
            "name": col_name,
            "dtype": col_type,
            "missing_count": col.null_count(),
            "missing_percentage": (col.null_count() / len(col)) * 100,
            "unique_count": col.n_unique(),
        }

        # Numeric statistics
        if col.dtype in [pl.Int8, pl.Int16, pl.Int32, pl.Int64, pl.Float32, pl.Float64]:
            stats = col.drop_nulls()
            if len(stats) > 0:
                profile.update({
                    "mean": float(stats.mean()),
                    "median": float(stats.median()),
                    "std": float(stats.std()),
                    "min_value": float(stats.min()),
                    "max_value": float(stats.max()),
                    "q25": float(stats.quantile(0.25)),
                    "q75": float(stats.quantile(0.75)),
                })

                # Outlier detection using IQR
                q1, q3 = profile["q25"], profile["q75"]
                iqr = q3 - q1
                lower_bound = q1 - 1.5 * iqr
                upper_bound = q3 + 1.5 * iqr
                outliers = ((stats < lower_bound) | (stats > upper_bound)).sum()
                profile["has_outliers"] = outliers > 0
                profile["outlier_count"] = outliers

        # Categorical/String statistics
        else:
            # Top values
            value_counts = col.value_counts(sort=True).head(10)
            profile["top_values"] = [
                {"value": row[0], "count": row[1]}
                for row in value_counts.iter_rows()
            ]

        # Infer semantic type
        profile["inferred_semantic_type"] = self._infer_semantic_type(col_name, col)

        # PII detection
        profile["potential_pii"] = self._detect_pii(col_name, col)

        return profile

    def _infer_semantic_type(self, col_name: str, col: pl.Series) -> Optional[str]:
        """Infer semantic type from column name and data patterns."""
        col_lower = col_name.lower()

        # Common semantic types
        if any(kw in col_lower for kw in ["email", "mail"]):
            return "email"
        elif any(kw in col_lower for kw in ["phone", "tel", "mobile"]):
            return "phone"
        elif any(kw in col_lower for kw in ["date", "time", "timestamp"]):
            return "datetime"
        elif any(kw in col_lower for kw in ["price", "cost", "amount", "salary"]):
            return "currency"
        elif any(kw in col_lower for kw in ["zip", "postal", "postcode"]):
            return "postal_code"
        elif any(kw in col_lower for kw in ["country", "nation"]):
            return "country"
        elif any(kw in col_lower for kw in ["state", "province", "region"]):
            return "state"
        elif any(kw in col_lower for kw in ["url", "link", "website"]):
            return "url"

        return None

    def _detect_pii(self, col_name: str, col: pl.Series) -> bool:
        """Detect potential personally identifiable information."""
        pii_keywords = [
            "name", "email", "phone", "ssn", "social", "passport",
            "license", "address", "dob", "birth", "credit", "card"
        ]
        return any(kw in col_name.lower() for kw in pii_keywords)

    def profile(self) -> Dict[str, Any]:
        """Generate comprehensive dataset profile."""
        start = time.time()

        if self.df is None:
            self.load_data()

        logger.info("Starting profiling...")

        # Overall statistics
        row_count, col_count = self.df.shape
        file_size_mb = self.file_path.stat().st_size / (1024 * 1024)

        # Profile each column
        column_profiles = [
            self.profile_column(col) for col in self.df.columns
        ]

        # Overall data quality metrics
        total_cells = row_count * col_count
        missing_cells = sum(prof["missing_count"] for prof in column_profiles)
        overall_missing_pct = (missing_cells / total_cells) * 100 if total_cells > 0 else 0

        # Duplicate detection
        duplicate_rows = len(self.df) - self.df.n_unique()

        # Correlations for numeric columns
        numeric_cols = [
            col for col in self.df.columns
            if self.df[col].dtype in [pl.Int8, pl.Int16, pl.Int32, pl.Int64, pl.Float32, pl.Float64]
        ]

        correlations = None
        if len(numeric_cols) > 1:
            try:
                # Convert to pandas for correlation calculation (Polars doesn't have built-in correlation matrix)
                corr_df = self.df.select(numeric_cols).to_pandas().corr()
                correlations = corr_df.to_dict()
            except Exception as e:
                logger.warning(f"Failed to calculate correlations: {e}")

        processing_time = time.time() - start

        profile_result = {
            "file_name": self.file_path.name,
            "row_count": row_count,
            "column_count": col_count,
            "file_size_mb": round(file_size_mb, 2),
            "columns": column_profiles,
            "overall_missing_percentage": round(overall_missing_pct, 2),
            "duplicate_rows": duplicate_rows,
            "correlations": correlations,
            "processing_time_seconds": round(processing_time, 2),
        }

        logger.info(f"Profiling completed in {processing_time:.2f}s")
        return profile_result

    def get_schema(self) -> Dict[str, str]:
        """Extract schema (column names and types)."""
        if self.df is None:
            self.load_data()

        return {col: str(dtype) for col, dtype in zip(self.df.columns, self.df.dtypes)}
