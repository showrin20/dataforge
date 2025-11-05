"""Example usage of DataForge API."""

import requests
import json
from pathlib import Path

# Base URL
BASE_URL = "http://localhost:8000/api/v1"


def main():
    """Demonstrate DataForge workflow."""

    print("=" * 60)
    print("DataForge API Usage Example")
    print("=" * 60)

    # Check health
    print("\n1. Checking API health...")
    response = requests.get(f"{BASE_URL}/health")
    print(f"   Status: {response.json()['status']}")

    # Example: Create a sample CSV
    print("\n2. Creating sample CSV...")
    sample_data = """name,age,salary,department,email
John Doe,25,50000,Engineering,john@example.com
Jane Smith,30,,Marketing,jane@example.com
Bob Wilson,25,60000,Engineering,
Alice Brown,35,70000,Sales,alice@example.com
John Doe,25,50000,Engineering,john@example.com
Mike Davis,,55000,Marketing,mike@example.com
Sarah Miller,28,65000,Engineering,sarah@example.com"""

    sample_file = "data/uploads/sample_data.csv"
    Path("data/uploads").mkdir(parents=True, exist_ok=True)

    with open(sample_file, 'w') as f:
        f.write(sample_data)
    print(f"   Sample file created: {sample_file}")

    # Inspect dataset
    print("\n3. Inspecting dataset (profiling)...")
    inspect_response = requests.post(f"{BASE_URL}/inspect", json={
        "file_path": sample_file,
        "include_correlations": True
    })

    if inspect_response.status_code == 200:
        profile = inspect_response.json()
        print(f"   Rows: {profile['row_count']}")
        print(f"   Columns: {profile['column_count']}")
        print(f"   Missing data: {profile['overall_missing_percentage']:.2f}%")
        print(f"   Duplicates: {profile['duplicate_rows']}")
        print(f"\n   Column Details:")
        for col in profile['columns']:
            print(f"     - {col['name']}: {col['dtype']} "
                  f"(missing: {col['missing_percentage']:.1f}%, "
                  f"unique: {col['unique_count']})")
    else:
        print(f"   Error: {inspect_response.text}")
        return

    # AI Schema Mapping (optional - requires API key)
    print("\n4. AI Schema Mapping (optional)...")
    try:
        map_response = requests.post(
            f"{BASE_URL}/map",
            params={"file_path": sample_file}
        )
        if map_response.status_code == 200:
            mappings = map_response.json()
            print(f"   Mapped {mappings['column_count']} columns")
            print("   Semantic types detected:")
            for col, info in mappings['mappings'].items():
                print(f"     - {col}: {info.get('semantic_type', 'unknown')}")
        else:
            print(f"   Skipping (API key required or error occurred)")
    except Exception as e:
        print(f"   Skipping AI mapping: {e}")

    # Generate cleaning code
    print("\n5. Generating cleaning code...")
    codegen_response = requests.post(f"{BASE_URL}/generate-code", json={
        "file_path": sample_file,
        "handle_missing": "drop",
        "remove_duplicates": True,
        "outlier_detection": "none",
        "optimize_for": "speed"
    })

    if codegen_response.status_code == 200:
        code_result = codegen_response.json()
        code_id = code_result['code_id']
        print(f"   Code ID: {code_id}")
        print(f"   Operations: {', '.join(code_result['operations'])}")
        print(f"   Recommended mode: {code_result['recommended_mode']}")
        print(f"\n   Generated code preview:")
        print("   " + "-" * 56)
        code_lines = code_result['generated_code'].split('\n')[:15]
        for line in code_lines:
            print(f"   {line}")
        print("   ...")
    else:
        print(f"   Error: {codegen_response.text}")
        return

    # Dry run validation
    print("\n6. Validating code (dry run)...")
    dryrun_response = requests.post(f"{BASE_URL}/run", json={
        "code_id": code_id,
        "file_path": sample_file,
        "mode": "local",
        "dry_run": True
    })

    if dryrun_response.status_code == 200:
        validation = dryrun_response.json()
        print(f"   Status: {validation['status']}")
        if validation.get('validation_errors'):
            print(f"   Errors: {validation['validation_errors']}")
        else:
            print("   ✓ Code is valid")
    else:
        print(f"   Error: {dryrun_response.text}")

    # Execute cleaning
    print("\n7. Executing cleaning code...")
    execute_response = requests.post(f"{BASE_URL}/run", json={
        "code_id": code_id,
        "file_path": sample_file,
        "mode": "local",
        "dry_run": False,
        "validate_output": True
    })

    if execute_response.status_code == 200:
        result = execute_response.json()
        print(f"   Job ID: {result['job_id']}")
        print(f"   Status: {result['status']}")
        print(f"   Rows processed: {result.get('rows_processed', 'N/A')}")
        print(f"   Output: {result.get('output_path', 'N/A')}")
        print(f"   Quality score: {result.get('quality_score', 'N/A')}")

        output_path = result.get('output_path')
    else:
        print(f"   Error: {execute_response.text}")
        return

    # Generate report
    if output_path:
        print("\n8. Generating EDA report...")
        report_response = requests.post(
            f"{BASE_URL}/report",
            params={
                "file_path": output_path,
                "include_plots": True,
                "compare_with": sample_file
            }
        )

        if report_response.status_code == 200:
            report = report_response.json()['report']
            print(f"   Overview:")
            print(f"     - Rows: {report['overview']['rows']}")
            print(f"     - Columns: {report['overview']['columns']}")
            print(f"     - Quality score: {report['data_quality']['overall_score']:.1f}")

            if 'comparison' in report:
                comp = report['comparison']
                print(f"\n   Before vs After:")
                print(f"     - Rows: {comp['rows']['before']} → {comp['rows']['after']}")
                print(f"     - Null improvement: {comp['data_quality']['nulls']['improvement']}")
                print(f"     - Duplicates removed: {comp['data_quality']['duplicates']['improvement']}")
        else:
            print(f"   Error: {report_response.text}")

    print("\n" + "=" * 60)
    print("✓ Workflow completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    print("\nMake sure the DataForge API is running:")
    print("  python main.py\n")

    try:
        main()
    except requests.exceptions.ConnectionError:
        print("\n❌ Error: Cannot connect to API. Is it running?")
        print("   Start it with: python main.py")
    except Exception as e:
        print(f"\n❌ Error: {e}")
