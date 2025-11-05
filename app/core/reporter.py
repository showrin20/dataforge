"""EDA and reporting module for pre/post-clean analysis."""

import polars as pl
import plotly.express as px
import plotly.graph_objects as go
from typing import Dict, Any, Optional, List
from pathlib import Path
from loguru import logger
import json


class DataReporter:
    """Generate comprehensive EDA reports with visualizations."""

    def __init__(self, data_path: str):
        """Initialize reporter with dataset path."""
        self.data_path = Path(data_path)
        self.df = None

    def load_data(self, sample_size: Optional[int] = None):
        """Load data for reporting."""
        if sample_size:
            self.df = pl.read_csv(self.data_path, n_rows=sample_size)
        else:
            self.df = pl.read_csv(self.data_path)
        return self

    def generate_report(
        self,
        include_plots: bool = True,
        output_format: str = "json"
    ) -> Dict[str, Any]:
        """
        Generate comprehensive EDA report.

        Args:
            include_plots: Whether to generate visualization data
            output_format: 'json' or 'html'

        Returns:
            Report dictionary with stats and visualizations
        """

        if self.df is None:
            self.load_data()

        logger.info("Generating EDA report")

        report = {
            "overview": self._generate_overview(),
            "columns": self._analyze_columns(),
            "data_quality": self._assess_data_quality(),
        }

        if include_plots:
            report["visualizations"] = self._generate_visualizations()

        return report

    def _generate_overview(self) -> Dict[str, Any]:
        """Generate dataset overview."""
        return {
            "file_name": self.data_path.name,
            "rows": len(self.df),
            "columns": len(self.df.columns),
            "memory_usage_mb": self.df.estimated_size("mb"),
            "column_names": self.df.columns,
            "dtypes": {col: str(dtype) for col, dtype in zip(self.df.columns, self.df.dtypes)}
        }

    def _analyze_columns(self) -> List[Dict[str, Any]]:
        """Detailed column-level analysis."""
        columns_analysis = []

        for col in self.df.columns:
            col_data = self.df[col]
            analysis = {
                "name": col,
                "type": str(col_data.dtype),
                "null_count": col_data.null_count(),
                "null_percentage": (col_data.null_count() / len(col_data)) * 100,
                "unique_count": col_data.n_unique(),
                "unique_percentage": (col_data.n_unique() / len(col_data)) * 100,
            }

            # Numeric column stats
            if col_data.dtype in [pl.Int8, pl.Int16, pl.Int32, pl.Int64, pl.Float32, pl.Float64]:
                clean_data = col_data.drop_nulls()
                if len(clean_data) > 0:
                    analysis["statistics"] = {
                        "mean": float(clean_data.mean()),
                        "median": float(clean_data.median()),
                        "std": float(clean_data.std()),
                        "min": float(clean_data.min()),
                        "max": float(clean_data.max()),
                        "q25": float(clean_data.quantile(0.25)),
                        "q50": float(clean_data.quantile(0.50)),
                        "q75": float(clean_data.quantile(0.75)),
                        "skewness": self._calculate_skewness(clean_data),
                    }

            # Categorical stats
            else:
                value_counts = col_data.value_counts(sort=True).head(10)
                analysis["top_values"] = [
                    {"value": str(row[0]), "count": int(row[1])}
                    for row in value_counts.iter_rows()
                ]

            columns_analysis.append(analysis)

        return columns_analysis

    def _assess_data_quality(self) -> Dict[str, Any]:
        """Assess overall data quality."""
        total_cells = len(self.df) * len(self.df.columns)
        null_cells = self.df.null_count().sum().sum()

        quality = {
            "completeness_score": ((total_cells - null_cells) / total_cells) * 100,
            "total_nulls": null_cells,
            "null_percentage": (null_cells / total_cells) * 100,
            "duplicate_rows": len(self.df) - self.df.n_unique(),
            "duplicate_percentage": ((len(self.df) - self.df.n_unique()) / len(self.df)) * 100,
        }

        # Column-level quality issues
        quality["columns_with_high_nulls"] = [
            col for col in self.df.columns
            if (self.df[col].null_count() / len(self.df)) > 0.3
        ]

        quality["columns_with_single_value"] = [
            col for col in self.df.columns
            if self.df[col].n_unique() == 1
        ]

        # Overall quality score (0-100)
        score = 100.0
        score -= quality["null_percentage"]  # Penalize nulls
        score -= quality["duplicate_percentage"]  # Penalize duplicates
        score -= len(quality["columns_with_single_value"]) * 5  # Penalize useless columns

        quality["overall_score"] = max(0, min(100, score))

        return quality

    def _generate_visualizations(self) -> Dict[str, Any]:
        """Generate visualization data for key insights."""
        visualizations = {}

        # 1. Missing values heatmap data
        null_counts = {col: self.df[col].null_count() for col in self.df.columns}
        visualizations["missing_values"] = {
            "type": "bar",
            "data": null_counts
        }

        # 2. Distribution plots for numeric columns (sample)
        numeric_cols = [
            col for col in self.df.columns
            if self.df[col].dtype in [pl.Int8, pl.Int16, pl.Int32, pl.Int64, pl.Float32, pl.Float64]
        ][:5]  # Limit to 5 columns

        visualizations["distributions"] = {}
        for col in numeric_cols:
            data = self.df[col].drop_nulls().to_list()
            visualizations["distributions"][col] = {
                "type": "histogram",
                "data": data[:1000]  # Sample for performance
            }

        # 3. Correlation matrix (for numeric columns)
        if len(numeric_cols) > 1:
            try:
                corr_matrix = self.df.select(numeric_cols).to_pandas().corr()
                visualizations["correlation"] = {
                    "type": "heatmap",
                    "data": corr_matrix.to_dict()
                }
            except Exception as e:
                logger.warning(f"Failed to generate correlation: {e}")

        return visualizations

    def _calculate_skewness(self, series: pl.Series) -> float:
        """Calculate skewness of a series."""
        try:
            data = series.to_numpy()
            mean = data.mean()
            std = data.std()
            n = len(data)

            if std == 0:
                return 0.0

            skew = (n / ((n - 1) * (n - 2))) * sum(((data - mean) / std) ** 3)
            return float(skew)
        except:
            return 0.0

    def compare_datasets(
        self,
        before_path: str,
        after_path: str
    ) -> Dict[str, Any]:
        """
        Compare datasets before and after cleaning.

        Args:
            before_path: Path to original dataset
            after_path: Path to cleaned dataset

        Returns:
            Comparison report
        """

        logger.info("Comparing before/after datasets")

        # Load both datasets
        df_before = pl.read_csv(before_path)
        df_after = pl.read_csv(after_path)

        comparison = {
            "rows": {
                "before": len(df_before),
                "after": len(df_after),
                "change": len(df_after) - len(df_before),
                "percentage_change": ((len(df_after) - len(df_before)) / len(df_before)) * 100
            },
            "columns": {
                "before": len(df_before.columns),
                "after": len(df_after.columns),
                "removed": list(set(df_before.columns) - set(df_after.columns)),
                "added": list(set(df_after.columns) - set(df_before.columns))
            },
            "data_quality": {}
        }

        # Quality metrics comparison
        before_nulls = df_before.null_count().sum().sum()
        after_nulls = df_after.null_count().sum().sum()

        before_dups = len(df_before) - df_before.n_unique()
        after_dups = len(df_after) - df_after.n_unique()

        comparison["data_quality"] = {
            "nulls": {
                "before": before_nulls,
                "after": after_nulls,
                "improvement": before_nulls - after_nulls
            },
            "duplicates": {
                "before": before_dups,
                "after": after_dups,
                "improvement": before_dups - after_dups
            }
        }

        # Calculate improvement score
        null_improvement = (before_nulls - after_nulls) / before_nulls * 100 if before_nulls > 0 else 0
        dup_improvement = (before_dups - after_dups) / before_dups * 100 if before_dups > 0 else 0

        comparison["improvement_score"] = (null_improvement + dup_improvement) / 2

        return comparison

    def export_report(
        self,
        report: Dict[str, Any],
        output_path: str,
        format: str = "json"
    ):
        """Export report to file."""

        output_file = Path(output_path)

        if format == "json":
            with open(output_file, 'w') as f:
                json.dump(report, f, indent=2, default=str)
            logger.info(f"Report exported to {output_file}")

        elif format == "html":
            # Generate HTML report
            html = self._generate_html_report(report)
            with open(output_file, 'w') as f:
                f.write(html)
            logger.info(f"HTML report exported to {output_file}")

    def _generate_html_report(self, report: Dict[str, Any]) -> str:
        """Generate HTML report (basic template)."""

        html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>DataForge EDA Report</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; }}
        h1 {{ color: #333; }}
        .metric {{ display: inline-block; margin: 20px; padding: 20px; background: #f5f5f5; border-radius: 8px; }}
        .metric-value {{ font-size: 32px; font-weight: bold; color: #2196F3; }}
        .metric-label {{ font-size: 14px; color: #666; }}
        table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
        th {{ background-color: #2196F3; color: white; }}
    </style>
</head>
<body>
    <h1>DataForge EDA Report</h1>

    <h2>Overview</h2>
    <div class="metric">
        <div class="metric-value">{report['overview']['rows']:,}</div>
        <div class="metric-label">Rows</div>
    </div>
    <div class="metric">
        <div class="metric-value">{report['overview']['columns']}</div>
        <div class="metric-label">Columns</div>
    </div>
    <div class="metric">
        <div class="metric-value">{report['data_quality']['overall_score']:.1f}</div>
        <div class="metric-label">Quality Score</div>
    </div>

    <h2>Data Quality</h2>
    <p>Completeness: {report['data_quality']['completeness_score']:.2f}%</p>
    <p>Null Values: {report['data_quality']['total_nulls']:,} ({report['data_quality']['null_percentage']:.2f}%)</p>
    <p>Duplicates: {report['data_quality']['duplicate_rows']:,} ({report['data_quality']['duplicate_percentage']:.2f}%)</p>

    <h2>Column Summary</h2>
    <table>
        <tr>
            <th>Column</th>
            <th>Type</th>
            <th>Nulls</th>
            <th>Unique</th>
        </tr>
        {''.join([f"<tr><td>{col['name']}</td><td>{col['type']}</td><td>{col['null_percentage']:.1f}%</td><td>{col['unique_count']}</td></tr>" for col in report['columns']])}
    </table>

</body>
</html>
"""
        return html
