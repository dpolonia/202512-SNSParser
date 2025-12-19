#!/usr/bin/env python3
"""
SNS Parser - Test Suite
Verifies the parser installation and basic functionality.
"""

import sys
import json
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))


def test_imports():
    """Test that all modules can be imported."""
    print("Testing imports...")
    
    try:
        from config.settings import ParserConfig, DatasetRegistry
        print("  ✓ config.settings imported")
    except ImportError as e:
        print(f"  ✗ config.settings failed: {e}")
        return False
    
    try:
        from extractors.file_extractors import MultiFormatExtractor
        print("  ✓ extractors.file_extractors imported")
    except ImportError as e:
        print(f"  ✗ extractors.file_extractors failed: {e}")
        return False
    
    try:
        from parsers.web_scraper import TransparencyAPIClient
        print("  ✓ parsers.web_scraper imported")
    except ImportError as e:
        print(f"  ✗ parsers.web_scraper failed: {e}")
        return False
    
    return True


def test_configuration():
    """Test configuration loading."""
    print("\nTesting configuration...")
    
    try:
        from config.settings import ParserConfig
        config = ParserConfig()
        print(f"  ✓ ParserConfig created")
        print(f"    Base dir: {config.base_dir}")
        print(f"    Data dir: {config.data_dir}")
    except Exception as e:
        print(f"  ✗ ParserConfig failed: {e}")
        return False
    
    return True


def test_institutions_config():
    """Test institutions configuration file."""
    print("\nTesting institutions configuration...")
    
    config_path = Path(__file__).parent.parent / "config" / "institutions.json"
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        uls_count = len(data.get('institutions', {}).get('ULS', []))
        ipo_count = len(data.get('institutions', {}).get('IPO', []))
        
        print(f"  ✓ Institutions loaded")
        print(f"    ULS: {uls_count}")
        print(f"    IPO: {ipo_count}")
        print(f"    Total: {uls_count + ipo_count}")
        
        # Verify expected count
        if uls_count + ipo_count == 42:
            print(f"  ✓ All 42 institutions present")
        else:
            print(f"  ✗ Expected 42 institutions, got {uls_count + ipo_count}")
            return False
            
    except Exception as e:
        print(f"  ✗ Failed to load institutions: {e}")
        return False
    
    return True


def test_dataset_registry():
    """Test dataset registry."""
    print("\nTesting dataset registry...")
    
    try:
        from config.settings import DatasetRegistry
        
        datasets = DatasetRegistry.list_datasets()
        print(f"  ✓ {len(datasets)} datasets registered:")
        for ds_id in datasets:
            ds = DatasetRegistry.get_dataset(ds_id)
            print(f"    - {ds_id}: {ds.description}")
    except Exception as e:
        print(f"  ✗ Dataset registry failed: {e}")
        return False
    
    return True


def test_extractors():
    """Test file extractors initialization."""
    print("\nTesting file extractors...")
    
    try:
        from extractors.file_extractors import MultiFormatExtractor
        
        extractor = MultiFormatExtractor()
        extensions = extractor.supported_extensions()
        
        print(f"  ✓ MultiFormatExtractor created")
        print(f"    Supported extensions: {', '.join(extensions)}")
    except Exception as e:
        print(f"  ✗ Extractor failed: {e}")
        return False
    
    return True


def test_api_client():
    """Test API client initialization."""
    print("\nTesting API client...")
    
    try:
        from parsers.web_scraper import TransparencyAPIClient
        
        client = TransparencyAPIClient()
        print(f"  ✓ TransparencyAPIClient created")
        print(f"    API v1: {client.API_V1_BASE}")
        print(f"    API v2: {client.API_V2_BASE}")
    except Exception as e:
        print(f"  ✗ API client failed: {e}")
        return False
    
    return True


def test_dependency_check():
    """Check optional dependencies."""
    print("\nChecking dependencies...")
    
    dependencies = {
        'pandas': 'Data processing',
        'requests': 'HTTP requests',
        'pdfplumber': 'PDF extraction',
        'pypdf': 'PDF operations',
        'openpyxl': 'Excel files',
        'bs4': 'HTML parsing (BeautifulSoup)',
        'yaml': 'YAML configuration',
    }
    
    all_ok = True
    for module, purpose in dependencies.items():
        try:
            __import__(module)
            print(f"  ✓ {module}: {purpose}")
        except ImportError:
            print(f"  ✗ {module}: {purpose} (NOT INSTALLED)")
            all_ok = False
    
    # Check optional
    optional = {
        'docx': 'Word documents (python-docx)',
        'pyarrow': 'Parquet files',
    }
    
    print("\nOptional dependencies:")
    for module, purpose in optional.items():
        try:
            __import__(module)
            print(f"  ✓ {module}: {purpose}")
        except ImportError:
            print(f"  ○ {module}: {purpose} (optional)")
    
    return all_ok


def run_all_tests():
    """Run all tests."""
    print("=" * 60)
    print("SNS Healthcare Data Parser - Test Suite")
    print("=" * 60)
    
    results = []
    
    results.append(("Imports", test_imports()))
    results.append(("Configuration", test_configuration()))
    results.append(("Institutions", test_institutions_config()))
    results.append(("Dataset Registry", test_dataset_registry()))
    results.append(("Extractors", test_extractors()))
    results.append(("API Client", test_api_client()))
    results.append(("Dependencies", test_dependency_check()))
    
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, r in results if r)
    total = len(results)
    
    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"  {status}: {name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    return all(r for _, r in results)


if __name__ == '__main__':
    success = run_all_tests()
    sys.exit(0 if success else 1)
