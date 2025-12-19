"""
SNS Healthcare Data Parser - Main Orchestrator
Orchestrates data collection, extraction, storage, and database management.
Author: Daniel Polónia (PhD Research - Universidade de Aveiro)
"""

import os
import json
import logging
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from datetime import datetime
from dataclasses import dataclass, asdict
import pandas as pd

# Local imports
from config.settings import ParserConfig, DatasetRegistry
from extractors.file_extractors import MultiFormatExtractor, ExtractionResult
from parsers.web_scraper import TransparencyAPIClient, InstitutionScraper, APIResponse

logger = logging.getLogger(__name__)


@dataclass
class Institution:
    """Data class representing an SNS institution."""
    id: str
    name: str
    official_name: str
    region: str
    ars: str
    nif: str
    creation_year: int
    type: str
    website: Optional[str] = None
    legacy_entities: Optional[List[str]] = None
    municipalities: Optional[List[str]] = None
    specialization: Optional[str] = None


class InstitutionDatabase:
    """
    SQLite database for managing institution data and metadata.
    """
    
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._init_database()
    
    def _init_database(self):
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Institutions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS institutions (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    official_name TEXT,
                    region TEXT,
                    ars TEXT,
                    nif TEXT UNIQUE,
                    creation_year INTEGER,
                    type TEXT,
                    website TEXT,
                    legacy_entities TEXT,
                    municipalities TEXT,
                    specialization TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Data files table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS data_files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    institution_id TEXT,
                    file_path TEXT NOT NULL,
                    file_type TEXT,
                    file_size INTEGER,
                    source_url TEXT,
                    dataset_id TEXT,
                    data_category TEXT,
                    year INTEGER,
                    month INTEGER,
                    checksum TEXT,
                    extracted BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (institution_id) REFERENCES institutions(id)
                )
            ''')
            
            # Extracted data table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS extracted_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id INTEGER,
                    institution_id TEXT,
                    data_type TEXT,
                    table_name TEXT,
                    row_count INTEGER,
                    column_count INTEGER,
                    data_json TEXT,
                    metadata_json TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (file_id) REFERENCES data_files(id),
                    FOREIGN KEY (institution_id) REFERENCES institutions(id)
                )
            ''')
            
            # API fetch log
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS api_fetch_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    dataset_id TEXT,
                    institution_nif TEXT,
                    records_fetched INTEGER,
                    success BOOLEAN,
                    error_message TEXT,
                    fetch_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create indexes
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_files_institution ON data_files(institution_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_files_year ON data_files(year)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_extracted_institution ON extracted_data(institution_id)')
            
            conn.commit()
    
    def add_institution(self, institution: Institution) -> bool:
        """Add or update an institution in the database."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT OR REPLACE INTO institutions 
                    (id, name, official_name, region, ars, nif, creation_year, 
                     type, website, legacy_entities, municipalities, specialization, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ''', (
                    institution.id,
                    institution.name,
                    institution.official_name,
                    institution.region,
                    institution.ars,
                    institution.nif,
                    institution.creation_year,
                    institution.type,
                    institution.website,
                    json.dumps(institution.legacy_entities) if institution.legacy_entities else None,
                    json.dumps(institution.municipalities) if institution.municipalities else None,
                    institution.specialization
                ))
                conn.commit()
                return True
            except Exception as e:
                logger.error(f"Error adding institution {institution.id}: {e}")
                return False
    
    def get_institution(self, institution_id: str) -> Optional[Dict]:
        """Get institution by ID."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM institutions WHERE id = ?', (institution_id,))
            row = cursor.fetchone()
            return dict(row) if row else None
    
    def get_institution_by_nif(self, nif: str) -> Optional[Dict]:
        """Get institution by NIF."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM institutions WHERE nif = ?', (nif,))
            row = cursor.fetchone()
            return dict(row) if row else None
    
    def list_institutions(self, institution_type: Optional[str] = None) -> List[Dict]:
        """List all institutions, optionally filtered by type."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            if institution_type:
                cursor.execute('SELECT * FROM institutions WHERE type LIKE ?', (f'%{institution_type}%',))
            else:
                cursor.execute('SELECT * FROM institutions')
            
            return [dict(row) for row in cursor.fetchall()]
    
    def add_data_file(
        self,
        institution_id: str,
        file_path: str,
        file_type: str,
        source_url: Optional[str] = None,
        dataset_id: Optional[str] = None,
        data_category: Optional[str] = None,
        year: Optional[int] = None,
        month: Optional[int] = None
    ) -> int:
        """Add a data file record and return its ID."""
        file_size = Path(file_path).stat().st_size if Path(file_path).exists() else 0
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO data_files 
                (institution_id, file_path, file_type, file_size, source_url, 
                 dataset_id, data_category, year, month)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                institution_id, str(file_path), file_type, file_size,
                source_url, dataset_id, data_category, year, month
            ))
            conn.commit()
            return cursor.lastrowid
    
    def add_extracted_data(
        self,
        file_id: int,
        institution_id: str,
        data_type: str,
        table_name: str,
        data_df: pd.DataFrame,
        metadata: Optional[Dict] = None
    ):
        """Add extracted data record."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO extracted_data 
                (file_id, institution_id, data_type, table_name, 
                 row_count, column_count, data_json, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                file_id,
                institution_id,
                data_type,
                table_name,
                len(data_df),
                len(data_df.columns),
                data_df.to_json(orient='records', date_format='iso'),
                json.dumps(metadata) if metadata else None
            ))
            conn.commit()
    
    def log_api_fetch(
        self,
        dataset_id: str,
        institution_nif: str,
        records_fetched: int,
        success: bool,
        error_message: Optional[str] = None
    ):
        """Log an API fetch operation."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO api_fetch_log 
                (dataset_id, institution_nif, records_fetched, success, error_message)
                VALUES (?, ?, ?, ?, ?)
            ''', (dataset_id, institution_nif, records_fetched, success, error_message))
            conn.commit()
    
    def get_statistics(self) -> Dict:
        """Get database statistics."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('SELECT COUNT(*) FROM institutions')
            total_institutions = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM institutions WHERE type = 'ULS_ORIGINAL' OR type = 'ULS_2024'")
            uls_count = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM institutions WHERE type = 'IPO'")
            ipo_count = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM data_files')
            total_files = cursor.fetchone()[0]
            
            cursor.execute('SELECT SUM(row_count) FROM extracted_data')
            total_records = cursor.fetchone()[0] or 0
            
            return {
                'total_institutions': total_institutions,
                'uls_count': uls_count,
                'ipo_count': ipo_count,
                'total_files': total_files,
                'total_extracted_records': total_records
            }


class SNSDataOrchestrator:
    """
    Main orchestrator for SNS data collection, extraction, and storage.
    """
    
    def __init__(self, config: Optional[ParserConfig] = None):
        self.config = config or ParserConfig()
        
        # Initialize database
        db_path = self.config.base_dir / "data" / "sns_institutions.db"
        self.db = InstitutionDatabase(db_path)
        
        # Initialize extractors
        self.file_extractor = MultiFormatExtractor()
        
        # Initialize API client
        cache_dir = self.config.base_dir / "cache"
        self.api_client = TransparencyAPIClient(cache_dir=cache_dir)
        self.institution_scraper = InstitutionScraper(cache_dir=cache_dir)
        
        # Load and initialize institutions
        self._load_institutions()
    
    def _load_institutions(self):
        """Load institutions from configuration into database."""
        config_data = ParserConfig.load_institutions(
            self.config.base_dir / "config" / "institutions.json"
        )
        
        count = 0
        for uls_data in config_data.get('institutions', {}).get('ULS', []):
            institution = Institution(**uls_data)
            if self.db.add_institution(institution):
                count += 1
        
        for ipo_data in config_data.get('institutions', {}).get('IPO', []):
            institution = Institution(**ipo_data)
            if self.db.add_institution(institution):
                count += 1
        
        logger.info(f"Loaded {count} institutions into database")
    
    def fetch_transparency_data(
        self,
        dataset_id: str,
        institutions: Optional[List[str]] = None,
        years: Optional[List[int]] = None,
        save_to_files: bool = True
    ) -> Dict[str, pd.DataFrame]:
        """
        Fetch data from transparency portal for specified institutions.
        
        Args:
            dataset_id: Dataset identifier
            institutions: List of institution IDs (None for all)
            years: List of years to fetch
            save_to_files: Whether to save data to files
            
        Returns:
            Dictionary mapping institution IDs to DataFrames
        """
        results = {}
        
        # Get institution list
        if institutions:
            inst_list = [self.db.get_institution(i) for i in institutions]
            inst_list = [i for i in inst_list if i]
        else:
            inst_list = self.db.list_institutions()
        
        logger.info(f"Fetching {dataset_id} for {len(inst_list)} institutions")
        
        for inst in inst_list:
            nif = inst['nif']
            inst_id = inst['id']
            
            # Build filters
            filters = {'nif': nif}
            if years:
                filters['ano'] = [str(y) for y in years]
            
            # Fetch data
            response = self.api_client.fetch_all_records(
                dataset_id=dataset_id,
                filters=filters
            )
            
            # Log the fetch
            self.db.log_api_fetch(
                dataset_id=dataset_id,
                institution_nif=nif,
                records_fetched=response.total_records,
                success=response.success,
                error_message=str(response.errors) if response.errors else None
            )
            
            if response.success and response.records:
                df = pd.DataFrame(response.records)
                results[inst_id] = df
                
                if save_to_files:
                    self._save_institution_data(inst_id, dataset_id, df)
                
                logger.info(f"Fetched {len(df)} records for {inst['name']}")
            else:
                logger.warning(f"No data for {inst['name']}: {response.errors}")
        
        return results
    
    def _save_institution_data(
        self,
        institution_id: str,
        dataset_id: str,
        df: pd.DataFrame
    ):
        """Save fetched data to institution directory."""
        inst_dir = self.config.get_institution_dir(institution_id)
        
        # Determine category from dataset
        if 'financ' in dataset_id.lower() or 'economico' in dataset_id.lower():
            category = 'financial'
        elif 'pessoal' in dataset_id.lower() or 'recursos' in dataset_id.lower():
            category = 'governance'
        else:
            category = 'operational'
        
        # Save as multiple formats
        timestamp = datetime.now().strftime('%Y%m%d')
        base_name = f"{dataset_id}_{timestamp}"
        
        # CSV
        csv_path = inst_dir / category / f"{base_name}.csv"
        df.to_csv(csv_path, index=False, encoding='utf-8')
        
        # Parquet (more efficient for large datasets)
        parquet_path = inst_dir / category / f"{base_name}.parquet"
        df.to_parquet(parquet_path, index=False)
        
        # Register in database
        self.db.add_data_file(
            institution_id=institution_id,
            file_path=str(csv_path),
            file_type='csv',
            dataset_id=dataset_id,
            data_category=category
        )
        
        logger.info(f"Saved data to {csv_path}")
    
    def extract_local_files(
        self,
        directory: Union[str, Path],
        institution_id: Optional[str] = None
    ) -> List[ExtractionResult]:
        """
        Extract data from local files in a directory.
        
        Args:
            directory: Directory to scan for files
            institution_id: Associate files with this institution
            
        Returns:
            List of extraction results
        """
        directory = Path(directory)
        results = self.file_extractor.extract_directory(directory, recursive=True)
        
        successful = 0
        for result in results:
            if result.success:
                successful += 1
                
                if institution_id and result.tables:
                    # Register in database
                    file_id = self.db.add_data_file(
                        institution_id=institution_id,
                        file_path=str(result.file_path),
                        file_type=result.file_type
                    )
                    
                    for i, table in enumerate(result.tables):
                        self.db.add_extracted_data(
                            file_id=file_id,
                            institution_id=institution_id,
                            data_type=result.file_type,
                            table_name=f"table_{i+1}",
                            data_df=table,
                            metadata=result.metadata
                        )
        
        logger.info(f"Extracted {successful}/{len(results)} files successfully")
        return results
    
    def collect_institution_reports(
        self,
        institution_id: str,
        download_dir: Optional[Path] = None
    ) -> List[Dict]:
        """
        Scrape and download reports from an institution's website.
        
        Args:
            institution_id: Institution ID
            download_dir: Directory to save downloads
            
        Returns:
            List of downloaded file information
        """
        institution = self.db.get_institution(institution_id)
        if not institution or not institution.get('website'):
            logger.warning(f"No website found for {institution_id}")
            return []
        
        if download_dir is None:
            download_dir = self.config.get_institution_dir(institution_id) / "reports"
        
        # Scrape institution page
        result = self.institution_scraper.scrape_institution_page(institution['website'])
        
        if not result.success or not result.data:
            logger.warning(f"Could not scrape {institution['website']}")
            return []
        
        # Download report files
        downloaded = []
        for link in result.data.get('report_links', []):
            url = link['url']
            filename = Path(url).name
            dest_path = download_dir / filename
            
            success, message = self.institution_scraper.download_file(url, dest_path)
            
            if success:
                self.db.add_data_file(
                    institution_id=institution_id,
                    file_path=str(dest_path),
                    file_type=link['type'],
                    source_url=url,
                    data_category='reports'
                )
                
                downloaded.append({
                    'url': url,
                    'path': str(dest_path),
                    'type': link['type']
                })
                
                logger.info(f"Downloaded: {filename}")
        
        return downloaded
    
    def export_institution_data(
        self,
        institution_id: str,
        output_format: str = 'xlsx',
        output_path: Optional[Path] = None
    ) -> Path:
        """
        Export all data for an institution to a single file.
        
        Args:
            institution_id: Institution ID
            output_format: Output format ('xlsx', 'csv', 'json', 'parquet')
            output_path: Custom output path
            
        Returns:
            Path to exported file
        """
        institution = self.db.get_institution(institution_id)
        if not institution:
            raise ValueError(f"Institution not found: {institution_id}")
        
        if output_path is None:
            output_path = self.config.output_dir / f"{institution_id}_export.{output_format}"
        
        # Collect all data from institution directory
        inst_dir = self.config.get_institution_dir(institution_id)
        all_data = {}
        
        for category in ['financial', 'operational', 'governance', 'reports']:
            category_dir = inst_dir / category
            if category_dir.exists():
                for file_path in category_dir.glob('*.csv'):
                    df = pd.read_csv(file_path)
                    key = f"{category}_{file_path.stem}"
                    all_data[key] = df
        
        if not all_data:
            logger.warning(f"No data found for {institution_id}")
            return output_path
        
        # Export based on format
        if output_format == 'xlsx':
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                for sheet_name, df in all_data.items():
                    # Excel sheet names max 31 chars
                    sheet_name = sheet_name[:31]
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
        
        elif output_format == 'parquet':
            # Combine all tables into one with category column
            combined = []
            for key, df in all_data.items():
                df['_source'] = key
                combined.append(df)
            pd.concat(combined, ignore_index=True).to_parquet(output_path)
        
        elif output_format == 'json':
            export_data = {k: v.to_dict(orient='records') for k, v in all_data.items()}
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, ensure_ascii=False, indent=2)
        
        else:  # csv
            # Export as zip of CSVs
            import zipfile
            zip_path = output_path.with_suffix('.zip')
            with zipfile.ZipFile(zip_path, 'w') as zf:
                for key, df in all_data.items():
                    csv_content = df.to_csv(index=False)
                    zf.writestr(f"{key}.csv", csv_content)
            output_path = zip_path
        
        logger.info(f"Exported data to {output_path}")
        return output_path
    
    def get_dashboard_data(self) -> Dict:
        """Get summary data for dashboard/monitoring."""
        stats = self.db.get_statistics()
        
        # Add available datasets
        stats['available_datasets'] = DatasetRegistry.list_datasets()
        
        # Add recent API fetches
        with sqlite3.connect(self.db.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('''
                SELECT dataset_id, COUNT(*) as fetch_count, 
                       SUM(records_fetched) as total_records,
                       MAX(fetch_time) as last_fetch
                FROM api_fetch_log 
                WHERE success = 1
                GROUP BY dataset_id
            ''')
            stats['dataset_fetches'] = [dict(row) for row in cursor.fetchall()]
        
        return stats
    
    def run_full_collection(
        self,
        datasets: Optional[List[str]] = None,
        years: Optional[List[int]] = None
    ):
        """
        Run a full data collection for all datasets and institutions.
        
        Args:
            datasets: List of dataset IDs (None for all)
            years: Years to collect
        """
        if datasets is None:
            datasets = DatasetRegistry.list_datasets()
        
        if years is None:
            years = list(range(2017, datetime.now().year + 1))
        
        logger.info(f"Starting full collection: {len(datasets)} datasets, years {min(years)}-{max(years)}")
        
        for dataset_id in datasets:
            logger.info(f"Processing dataset: {dataset_id}")
            try:
                self.fetch_transparency_data(
                    dataset_id=dataset_id,
                    years=years,
                    save_to_files=True
                )
            except Exception as e:
                logger.error(f"Error processing {dataset_id}: {e}")
        
        logger.info("Full collection completed")
        stats = self.db.get_statistics()
        logger.info(f"Final stats: {json.dumps(stats, indent=2)}")


def main():
    """Main entry point for the SNS parser."""
    import argparse
    
    parser = argparse.ArgumentParser(description='SNS Healthcare Data Parser')
    parser.add_argument('command', choices=['collect', 'extract', 'export', 'stats'],
                       help='Command to execute')
    parser.add_argument('--dataset', help='Dataset ID for collection')
    parser.add_argument('--institution', help='Institution ID')
    parser.add_argument('--years', nargs='+', type=int, help='Years to collect')
    parser.add_argument('--format', default='xlsx', help='Export format')
    parser.add_argument('--directory', help='Directory for extraction')
    
    args = parser.parse_args()
    
    orchestrator = SNSDataOrchestrator()
    
    if args.command == 'collect':
        datasets = [args.dataset] if args.dataset else None
        orchestrator.run_full_collection(datasets=datasets, years=args.years)
    
    elif args.command == 'extract':
        if not args.directory:
            print("Error: --directory required for extract command")
            return
        orchestrator.extract_local_files(args.directory, args.institution)
    
    elif args.command == 'export':
        if not args.institution:
            print("Error: --institution required for export command")
            return
        path = orchestrator.export_institution_data(args.institution, args.format)
        print(f"Exported to: {path}")
    
    elif args.command == 'stats':
        stats = orchestrator.get_dashboard_data()
        print(json.dumps(stats, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
