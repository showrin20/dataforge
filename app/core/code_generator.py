"""Template-driven deterministic code generation for data cleaning."""

from jinja2 import Environment, FileSystemLoader, Template
from typing import Dict, List, Any, Optional
from pathlib import Path
import black
from loguru import logger


class CleaningCodeGenerator:
    """Generates deterministic, verifiable cleaning code from templates."""

    def __init__(self):
        """Initialize code generator with templates."""
        self.template_env = Environment(
            loader=FileSystemLoader(Path(__file__).parent / "templates"),
            trim_blocks=True,
            lstrip_blocks=True
        )

        # Inline templates for now (can be moved to files later)
        self._init_templates()

    def _init_templates(self):
        """Initialize code generation templates."""
        self.base_template = """
import polars as pl
import pandas as pd
from pathlib import Path
from typing import Optional
import warnings
warnings.filterwarnings('ignore')


class DataCleaner:
    \"\"\"Auto-generated data cleaning pipeline.\"\"\"

    def __init__(self, input_path: str, output_path: Optional[str] = None):
        self.input_path = Path(input_path)
        self.output_path = Path(output_path) if output_path else self.input_path.with_stem(f"{self.input_path.stem}_cleaned")
        self.df: Optional[pl.DataFrame] = None

    def load_data(self):
        \"\"\"Load CSV data using Polars.\"\"\"
        print(f"Loading data from {self.input_path}...")
        self.df = pl.read_csv(self.input_path)
        print(f"Loaded {len(self.df)} rows, {len(self.df.columns)} columns")
        return self

    {% for operation in operations %}
    {{ operation }}
    {% endfor %}

    def save_data(self):
        \"\"\"Save cleaned data to CSV.\"\"\"
        print(f"Saving cleaned data to {self.output_path}...")
        self.df.write_csv(self.output_path)
        print(f"Saved {len(self.df)} rows")
        return self

    def run(self):
        \"\"\"Execute complete cleaning pipeline.\"\"\"
        self.load_data()
        {% for step_name in pipeline_steps %}
        self.{{ step_name }}()
        {% endfor %}
        self.save_data()
        return self


if __name__ == "__main__":
    cleaner = DataCleaner("{{ input_file }}")
    cleaner.run()
    print("✓ Data cleaning completed successfully")
"""

    def generate_code(
        self,
        operations: List[str],
        schema: Dict[str, str],
        input_file: str,
        optimize_for: str = "speed"
    ) -> str:
        """Generate cleaning code from operations list."""

        operation_code = []
        pipeline_steps = []

        for op in operations:
            code, step_name = self._generate_operation(op, schema)
            if code:
                operation_code.append(code)
                pipeline_steps.append(step_name)

        # Render template
        template = Template(self.base_template)
        code = template.render(
            operations=operation_code,
            pipeline_steps=pipeline_steps,
            input_file=input_file
        )

        # Format with black
        try:
            code = black.format_str(code, mode=black.Mode())
        except Exception as e:
            logger.warning(f"Failed to format code with black: {e}")

        return code

    def _generate_operation(self, operation: str, schema: Dict[str, str]) -> tuple[str, str]:
        """Generate code for a specific operation."""

        if operation == "remove_duplicates":
            return self._gen_remove_duplicates()

        elif operation.startswith("handle_missing:"):
            strategy = operation.split(":")[1]
            return self._gen_handle_missing(strategy, schema)

        elif operation.startswith("remove_outliers:"):
            method = operation.split(":")[1]
            return self._gen_remove_outliers(method, schema)

        elif operation.startswith("convert_types:"):
            conversions = eval(operation.split(":", 1)[1])
            return self._gen_type_conversions(conversions)

        elif operation.startswith("standardize:"):
            column = operation.split(":")[1]
            return self._gen_standardize(column)

        return "", ""

    def _gen_remove_duplicates(self) -> tuple[str, str]:
        """Generate duplicate removal code."""
        code = '''
    def remove_duplicates(self):
        """Remove duplicate rows."""
        initial_count = len(self.df)
        self.df = self.df.unique()
        removed = initial_count - len(self.df)
        print(f"Removed {removed} duplicate rows")
        return self
'''
        return code, "remove_duplicates"

    def _gen_handle_missing(self, strategy: str, schema: Dict[str, str]) -> tuple[str, str]:
        """Generate missing value handling code."""

        if strategy == "drop":
            code = '''
    def handle_missing_values(self):
        """Drop rows with missing values."""
        initial_count = len(self.df)
        self.df = self.df.drop_nulls()
        removed = initial_count - len(self.df)
        print(f"Dropped {removed} rows with missing values")
        return self
'''

        elif strategy == "fill_mean":
            # Get numeric columns
            numeric_cols = [col for col, dtype in schema.items()
                          if dtype in ["Int64", "Float64", "Float32", "Int32"]]

            fills = "\n        ".join([
                f'self.df = self.df.with_columns(pl.col("{col}").fill_null(strategy="mean"))'
                for col in numeric_cols
            ])

            code = f'''
    def handle_missing_values(self):
        """Fill missing numeric values with mean."""
        {fills}
        print("Filled missing values with mean")
        return self
'''

        elif strategy == "forward_fill":
            code = '''
    def handle_missing_values(self):
        """Forward fill missing values."""
        self.df = self.df.fill_null(strategy="forward")
        print("Forward filled missing values")
        return self
'''

        else:  # fill_mode or custom
            code = '''
    def handle_missing_values(self):
        """Fill missing values with mode."""
        for col in self.df.columns:
            mode_val = self.df[col].mode().first()
            self.df = self.df.with_columns(pl.col(col).fill_null(mode_val))
        print("Filled missing values with mode")
        return self
'''

        return code, "handle_missing_values"

    def _gen_remove_outliers(self, method: str, schema: Dict[str, str]) -> tuple[str, str]:
        """Generate outlier removal code."""

        numeric_cols = [col for col, dtype in schema.items()
                       if dtype in ["Int64", "Float64", "Float32", "Int32"]]

        if method == "iqr":
            filters = []
            for col in numeric_cols:
                filters.append(f'''
        q1 = self.df["{col}"].quantile(0.25)
        q3 = self.df["{col}"].quantile(0.75)
        iqr = q3 - q1
        self.df = self.df.filter(
            (pl.col("{col}") >= q1 - 1.5 * iqr) &
            (pl.col("{col}") <= q3 + 1.5 * iqr)
        )''')

            filter_code = "\n".join(filters)
            code = f'''
    def remove_outliers(self):
        """Remove outliers using IQR method."""
        initial_count = len(self.df)
        {filter_code}
        removed = initial_count - len(self.df)
        print(f"Removed {{removed}} outlier rows")
        return self
'''

        elif method == "zscore":
            code = '''
    def remove_outliers(self):
        """Remove outliers using Z-score method."""
        initial_count = len(self.df)
        for col in self.df.select(pl.col(pl.Float64, pl.Int64)).columns:
            mean = self.df[col].mean()
            std = self.df[col].std()
            self.df = self.df.filter(
                ((pl.col(col) - mean) / std).abs() <= 3
            )
        removed = initial_count - len(self.df)
        print(f"Removed {removed} outlier rows")
        return self
'''

        else:
            code = '''
    def remove_outliers(self):
        """Outlier removal not configured."""
        print("No outlier removal applied")
        return self
'''

        return code, "remove_outliers"

    def _gen_type_conversions(self, conversions: Dict[str, str]) -> tuple[str, str]:
        """Generate type conversion code."""

        conversion_map = {
            "string": "pl.Utf8",
            "integer": "pl.Int64",
            "float": "pl.Float64",
            "date": "pl.Date",
            "datetime": "pl.Datetime",
            "boolean": "pl.Boolean"
        }

        casts = []
        for col, target_type in conversions.items():
            pl_type = conversion_map.get(target_type, "pl.Utf8")
            casts.append(f'pl.col("{col}").cast({pl_type})')

        cast_code = ",\n            ".join(casts)

        code = f'''
    def convert_types(self):
        """Convert column data types."""
        self.df = self.df.with_columns([
            {cast_code}
        ])
        print("Converted column types")
        return self
'''

        return code, "convert_types"

    def _gen_standardize(self, column: str) -> tuple[str, str]:
        """Generate standardization code for a column."""

        code = f'''
    def standardize_{column.replace(" ", "_").lower()}(self):
        """Standardize {column} column."""
        self.df = self.df.with_columns(
            pl.col("{column}").str.to_lowercase().str.strip_chars()
        )
        print("Standardized {column}")
        return self
'''

        return code, f'standardize_{column.replace(" ", "_").lower()}'
