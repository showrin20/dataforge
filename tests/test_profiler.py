"""Tests for Polars profiler."""

import pytest
import polars as pl
from pathlib import Path
import tempfile

from app.core.profiler import PolarsProfiler


@pytest.fixture
def sample_csv():
    """Create a sample CSV for testing."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
        f.write("name,age,salary,email\n")
        f.write("John,25,50000,john@example.com\n")
        f.write("Jane,30,,jane@example.com\n")
        f.write("Bob,25,60000,\n")
        f.write("Alice,35,70000,alice@example.com\n")
        f.write("John,25,50000,john@example.com\n")  # Duplicate
        return f.name


def test_profiler_loads_data(sample_csv):
    """Test profiler can load CSV data."""
    profiler = PolarsProfiler(sample_csv)
    profiler.load_data()

    assert profiler.df is not None
    assert len(profiler.df) == 5


def test_profiler_generates_profile(sample_csv):
    """Test profile generation."""
    profiler = PolarsProfiler(sample_csv)
    profile = profiler.profile()

    assert profile["row_count"] == 5
    assert profile["column_count"] == 4
    assert "columns" in profile
    assert len(profile["columns"]) == 4


def test_profiler_detects_missing_values(sample_csv):
    """Test missing value detection."""
    profiler = PolarsProfiler(sample_csv)
    profile = profiler.profile()

    # Check that missing values are detected
    assert profile["overall_missing_percentage"] > 0


def test_profiler_detects_duplicates(sample_csv):
    """Test duplicate detection."""
    profiler = PolarsProfiler(sample_csv)
    profile = profiler.profile()

    # We have 1 duplicate row
    assert profile["duplicate_rows"] == 1


def test_profiler_infers_semantic_types(sample_csv):
    """Test semantic type inference."""
    profiler = PolarsProfiler(sample_csv)
    profiler.load_data()

    email_profile = profiler.profile_column("email")
    assert email_profile["inferred_semantic_type"] == "email"


def test_profiler_detects_pii(sample_csv):
    """Test PII detection."""
    profiler = PolarsProfiler(sample_csv)
    profiler.load_data()

    email_profile = profiler.profile_column("email")
    assert email_profile["potential_pii"] is True
