"""Multi-dataset fusion and intelligent merging."""

import polars as pl
from typing import List, Dict, Any, Optional
from pathlib import Path
from loguru import logger
from app.ai.semantic_mapper import SemanticMapper


class DatasetFusion:
    """Intelligently merge multiple datasets with compatible schemas."""

    def __init__(self):
        """Initialize fusion engine."""
        self.semantic_mapper = SemanticMapper()

    def analyze_compatibility(
        self,
        datasets: List[str]
    ) -> Dict[str, Any]:
        """
        Analyze multiple datasets for merge compatibility.

        Args:
            datasets: List of CSV file paths

        Returns:
            Compatibility analysis with merge recommendations
        """

        logger.info(f"Analyzing compatibility of {len(datasets)} datasets")

        if len(datasets) < 2:
            raise ValueError("Need at least 2 datasets to merge")

        # Load schemas and samples
        schemas = []
        samples = []

        for path in datasets:
            df = pl.read_csv(path, n_rows=100)  # Sample first 100 rows
            schemas.append({col: str(dtype) for col, dtype in zip(df.columns, df.dtypes)})
            samples.append({col: df[col].to_list()[:5] for col in df.columns})

        # Pairwise compatibility analysis
        compatibility = {
            "datasets": datasets,
            "pairwise_analysis": [],
            "recommended_strategy": None
        }

        # Analyze first two datasets as baseline
        if len(datasets) >= 2:
            strategy = self.semantic_mapper.suggest_merge_strategy(
                schemas[0], schemas[1],
                samples[0], samples[1]
            )
            compatibility["recommended_strategy"] = strategy

        # Check all pairs
        for i in range(len(datasets)):
            for j in range(i + 1, len(datasets)):
                pair_analysis = {
                    "dataset1": datasets[i],
                    "dataset2": datasets[j],
                    "common_columns": self._find_common_columns(schemas[i], schemas[j]),
                    "compatible": False
                }

                # Check if merge is possible
                if len(pair_analysis["common_columns"]) > 0:
                    pair_analysis["compatible"] = True

                compatibility["pairwise_analysis"].append(pair_analysis)

        return compatibility

    def _find_common_columns(self, schema1: Dict[str, str], schema2: Dict[str, str]) -> List[str]:
        """Find columns that exist in both schemas."""
        return list(set(schema1.keys()) & set(schema2.keys()))

    def merge_datasets(
        self,
        datasets: List[str],
        merge_strategy: Dict[str, Any],
        output_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Merge datasets according to strategy.

        Args:
            datasets: List of CSV paths
            merge_strategy: Strategy from analyze_compatibility or custom
            output_path: Path for merged output

        Returns:
            Merge results with metrics
        """

        logger.info(f"Merging {len(datasets)} datasets")

        try:
            # Load datasets
            dfs = [pl.read_csv(path) for path in datasets]

            # Apply column mappings if specified
            if "column_mappings" in merge_strategy:
                for i, df in enumerate(dfs[1:], 1):  # Skip first dataset
                    for src_col, tgt_col in merge_strategy["column_mappings"].items():
                        if src_col in df.columns:
                            dfs[i] = df.rename({src_col: tgt_col})

            # Perform merge based on strategy
            join_type = merge_strategy.get("join_type", "inner")
            join_keys = merge_strategy.get("join_keys", [])

            if not join_keys:
                # No join keys - perform concatenation (union)
                logger.info("No join keys found, performing vertical concatenation")
                result_df = pl.concat(dfs, how="vertical")
            else:
                # Perform joins
                result_df = dfs[0]

                for i, df in enumerate(dfs[1:], 1):
                    # Get join keys for this pair
                    left_key = join_keys[0][0] if i == 1 else join_keys[i-1][0]
                    right_key = join_keys[0][1] if i == 1 else join_keys[i-1][1]

                    logger.info(f"Joining on {left_key} = {right_key} ({join_type})")

                    result_df = result_df.join(
                        df,
                        left_on=left_key,
                        right_on=right_key,
                        how=join_type
                    )

            # Save result
            if output_path is None:
                output_path = "merged_dataset.csv"

            result_df.write_csv(output_path)

            return {
                "status": "success",
                "output_path": output_path,
                "rows": len(result_df),
                "columns": len(result_df.columns),
                "join_type": join_type,
                "datasets_merged": len(datasets)
            }

        except Exception as e:
            logger.error(f"Merge failed: {e}")
            return {
                "status": "failed",
                "error": str(e)
            }

    def auto_merge(
        self,
        datasets: List[str],
        output_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Automatically analyze and merge datasets.

        Args:
            datasets: List of CSV paths
            output_path: Output path for merged data

        Returns:
            Merge results
        """

        logger.info("Auto-merging datasets")

        # Analyze compatibility
        compatibility = self.analyze_compatibility(datasets)

        if not compatibility["recommended_strategy"]:
            return {
                "status": "failed",
                "error": "No compatible merge strategy found"
            }

        # Execute merge
        return self.merge_datasets(
            datasets,
            compatibility["recommended_strategy"],
            output_path
        )
