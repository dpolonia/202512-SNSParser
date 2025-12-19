#!/usr/bin/env python3
"""
SNS Parser - Validation Script
Performs comprehensive validation of the parser installation and functionality.
"""

import sys
from pathlib import Path

def print_header(text):
    print(f"\n{'=' * 70}")
    print(f"  {text}")
    print('=' * 70)

def print_section(text):
    print(f"\n{text}")
    print('-' * 70)

def main():
    print_header("SNS Healthcare Data Parser - Validation")

    # 1. Test imports
    print_section("1. Testing Module Imports")
    try:
        from config.settings import ParserConfig, DatasetRegistry
        print("  ✓ config.settings imported")
        from extractors.file_extractors import MultiFormatExtractor
        print("  ✓ extractors.file_extractors imported")
        from parsers.web_scraper import TransparencyAPIClient
        print("  ✓ parsers.web_scraper imported")
        from orchestrator import SNSDataOrchestrator
        print("  ✓ orchestrator imported")
    except ImportError as e:
        print(f"  ✗ Import failed: {e}")
        return False

    # 2. Test configuration
    print_section("2. Testing Configuration")
    try:
        config = ParserConfig()
        print(f"  ✓ Configuration loaded")
        print(f"    Base dir: {config.base_dir}")
        print(f"    Data dir: {config.data_dir}")
        print(f"    Output dir: {config.output_dir}")
    except Exception as e:
        print(f"  ✗ Configuration failed: {e}")
        return False

    # 3. Test orchestrator
    print_section("3. Testing Orchestrator")
    try:
        orchestrator = SNSDataOrchestrator()
        print(f"  ✓ Orchestrator initialized")

        stats = orchestrator.get_dashboard_data()
        print(f"  ✓ Database statistics:")
        print(f"    - Total institutions: {stats['total_institutions']}")
        print(f"    - ULS: {stats['uls_count']}")
        print(f"    - IPO: {stats['ipo_count']}")
    except Exception as e:
        print(f"  ✗ Orchestrator failed: {e}")
        import traceback
        traceback.print_exc()
        return False

    # 4. Test institutions
    print_section("4. Testing Institution Data")
    try:
        institutions = orchestrator.db.list_institutions()
        print(f"  ✓ Loaded {len(institutions)} institutions")

        # Sample institutions
        print(f"\n  Sample institutions:")
        for inst in institutions[:3]:
            print(f"    - {inst['name']} (NIF: {inst['nif']})")
    except Exception as e:
        print(f"  ✗ Institution data failed: {e}")
        return False

    # 5. Test datasets
    print_section("5. Testing Dataset Registry")
    try:
        datasets = DatasetRegistry.list_datasets()
        print(f"  ✓ Found {len(datasets)} datasets:")
        for ds_id in datasets:
            ds = DatasetRegistry.get_dataset(ds_id)
            print(f"    - {ds.description} ({ds.frequency})")
    except Exception as e:
        print(f"  ✗ Dataset registry failed: {e}")
        return False

    # 6. Test extractors
    print_section("6. Testing File Extractors")
    try:
        extractor = MultiFormatExtractor()
        supported = ['.pdf', '.docx', '.xlsx', '.json', '.parquet', '.xml', '.html']
        print(f"  ✓ MultiFormatExtractor initialized")
        print(f"    Supports: {', '.join(supported)}")
    except Exception as e:
        print(f"  ✗ Extractors failed: {e}")
        return False

    # 7. Test API client
    print_section("7. Testing API Client")
    try:
        api_client = TransparencyAPIClient()
        print(f"  ✓ API client initialized")
        print(f"    API v1: {api_client.API_V1_BASE}")
        print(f"    API v2: {api_client.API_V2_BASE}")
    except Exception as e:
        print(f"  ✗ API client failed: {e}")
        return False

    # Summary
    print_header("Validation Summary")
    print("\n  ✓ All tests passed successfully!")
    print("\n  The SNS Parser is ready for use.")
    print("\n  Next steps:")
    print("    - Run tests: python3 tests/test_parser.py")
    print("    - Start collection: python3 orchestrator.py collect --years 2023 2024")
    print("    - View stats: python3 orchestrator.py stats")
    print()

    return True

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
