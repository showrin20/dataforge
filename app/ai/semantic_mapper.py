"""Claude MCP-based semantic column mapping."""

from anthropic import Anthropic
from typing import Dict, List, Optional, Any
from loguru import logger
import json
from config import settings


class SemanticMapper:
    """Maps unknown columns to standardized schema using Claude AI."""

    def __init__(self):
        """Initialize semantic mapper with Claude client."""
        self.client = Anthropic(api_key=settings.anthropic_api_key)

    def map_schema(
        self,
        source_columns: List[str],
        sample_data: Dict[str, List[Any]],
        target_schema: Optional[Dict[str, str]] = None
    ) -> Dict[str, Dict[str, Any]]:
        """
        Map source columns to standardized schema using AI.

        Args:
            source_columns: List of column names from source CSV
            sample_data: Sample data for each column (first few values)
            target_schema: Optional target schema to map to

        Returns:
            Dictionary mapping source columns to semantic information
        """

        logger.info(f"Mapping {len(source_columns)} columns using Claude AI")

        # Build prompt for semantic mapping
        prompt = self._build_mapping_prompt(source_columns, sample_data, target_schema)

        try:
            # Call Claude API
            response = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=4000,
                temperature=0,  # Deterministic output
                messages=[{
                    "role": "user",
                    "content": prompt
                }]
            )

            # Parse response
            mapping = self._parse_mapping_response(response.content[0].text)

            logger.info(f"Successfully mapped {len(mapping)} columns")
            return mapping

        except Exception as e:
            logger.error(f"Failed to map schema: {e}")
            # Return basic mapping on failure
            return {col: {"semantic_type": "unknown", "confidence": 0.0} for col in source_columns}

    def _build_mapping_prompt(
        self,
        source_columns: List[str],
        sample_data: Dict[str, List[Any]],
        target_schema: Optional[Dict[str, str]]
    ) -> str:
        """Build prompt for Claude to map columns."""

        prompt = """You are a data schema expert. Analyze the following CSV columns and their sample data, then map them to semantic types.

For each column, identify:
1. semantic_type (e.g., email, phone, name, address, date, currency, id, category, description, etc.)
2. data_quality issues (missing values, inconsistent formats, outliers)
3. recommended_transformation (if any cleaning/standardization needed)
4. confidence (0.0 to 1.0)

SOURCE COLUMNS:
"""

        # Add column information
        for col in source_columns:
            samples = sample_data.get(col, [])[:5]  # First 5 samples
            prompt += f"\nColumn: {col}\n"
            prompt += f"Sample values: {samples}\n"

        if target_schema:
            prompt += f"\n\nTARGET SCHEMA:\n{json.dumps(target_schema, indent=2)}\n"
            prompt += "\nMap each source column to the most appropriate target schema field, or mark as 'unmapped' if no good match exists.\n"

        prompt += """

Respond ONLY with a JSON object mapping each column to its analysis:

{
  "column_name": {
    "semantic_type": "type",
    "target_field": "mapped_field_name",  // only if target_schema provided
    "data_quality_issues": ["issue1", "issue2"],
    "recommended_transformation": "description of transformation",
    "confidence": 0.95
  },
  ...
}

Be concise and deterministic. No explanations outside the JSON.
"""

        return prompt

    def _parse_mapping_response(self, response_text: str) -> Dict[str, Dict[str, Any]]:
        """Parse Claude's JSON response."""

        try:
            # Extract JSON from response (handle markdown code blocks)
            if "```json" in response_text:
                json_str = response_text.split("```json")[1].split("```")[0].strip()
            elif "```" in response_text:
                json_str = response_text.split("```")[1].split("```")[0].strip()
            else:
                json_str = response_text.strip()

            mapping = json.loads(json_str)
            return mapping

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse mapping response: {e}")
            logger.debug(f"Response text: {response_text}")
            return {}

    def infer_transformations(
        self,
        column: str,
        sample_data: List[Any],
        transformation_hint: str
    ) -> str:
        """
        Infer specific transformation code for ambiguous cases.

        Args:
            column: Column name
            sample_data: Sample values
            transformation_hint: Natural language hint

        Returns:
            Python code snippet for transformation
        """

        logger.info(f"Inferring transformation for {column}: {transformation_hint}")

        prompt = f"""Generate a concise Polars transformation for this column.

Column: {column}
Sample data: {sample_data[:10]}
Goal: {transformation_hint}

Respond with ONLY a single Python expression using Polars syntax, like:
pl.col("column_name").str.to_uppercase()

No explanations, just the code expression.
"""

        try:
            response = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=200,
                temperature=0,
                messages=[{"role": "user", "content": prompt}]
            )

            code = response.content[0].text.strip()
            # Remove markdown if present
            if "```" in code:
                code = code.split("```")[1].strip()
                if code.startswith("python"):
                    code = code[6:].strip()

            logger.info(f"Generated transformation: {code}")
            return code

        except Exception as e:
            logger.error(f"Failed to infer transformation: {e}")
            return f'pl.col("{column}")'  # Return identity transformation

    def suggest_merge_strategy(
        self,
        schema1: Dict[str, str],
        schema2: Dict[str, str],
        samples1: Dict[str, List[Any]],
        samples2: Dict[str, List[Any]]
    ) -> Dict[str, Any]:
        """
        Suggest how to merge two datasets with different schemas.

        Returns merge strategy including:
        - join_type: inner, left, outer, etc.
        - join_keys: columns to join on
        - column_mappings: how to align schemas
        - conflicts: columns with incompatible types
        """

        logger.info("Analyzing schemas for merge strategy")

        prompt = f"""Analyze these two CSV schemas and suggest a merge strategy.

DATASET 1 SCHEMA:
{json.dumps(schema1, indent=2)}
Sample data: {json.dumps({k: v[:3] for k, v in samples1.items()}, indent=2)}

DATASET 2 SCHEMA:
{json.dumps(schema2, indent=2)}
Sample data: {json.dumps({k: v[:3] for k, v in samples2.items()}, indent=2)}

Determine:
1. Which columns can serve as join keys (IDs, names, dates, etc.)
2. Which columns represent the same data but have different names
3. Recommended join type (inner, left, right, outer)
4. Any type conflicts that need resolution

Respond ONLY with JSON:
{{
  "join_type": "inner|left|right|outer",
  "join_keys": [["col1_in_dataset1", "col1_in_dataset2"]],
  "column_mappings": {{"dataset2_col": "dataset1_col"}},
  "type_conflicts": [{{"column": "name", "issue": "description"}}],
  "confidence": 0.85
}}
"""

        try:
            response = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=1000,
                temperature=0,
                messages=[{"role": "user", "content": prompt}]
            )

            result = self._parse_mapping_response(response.content[0].text)
            logger.info(f"Generated merge strategy: {result.get('join_type')}")
            return result

        except Exception as e:
            logger.error(f"Failed to generate merge strategy: {e}")
            return {
                "join_type": "inner",
                "join_keys": [],
                "column_mappings": {},
                "type_conflicts": [],
                "confidence": 0.0,
                "error": str(e)
            }
