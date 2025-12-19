"""
SNS Healthcare Data Parser - Multi-Format Extractors
Handles extraction from PDF, DOCX, XLSX, JSON, Parquet, etc.
Author: Daniel Polónia (PhD Research - Universidade de Aveiro)
"""

import os
import json
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class ExtractionResult:
    """Result of a file extraction operation."""
    success: bool
    file_path: Path
    file_type: str
    data: Optional[Any] = None
    tables: Optional[List[pd.DataFrame]] = None
    text: Optional[str] = None
    metadata: Optional[Dict] = None
    errors: Optional[List[str]] = None


class BaseExtractor(ABC):
    """Abstract base class for file extractors."""
    
    @abstractmethod
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extract data from file."""
        pass
    
    @abstractmethod
    def can_extract(self, file_path: Path) -> bool:
        """Check if extractor can handle this file type."""
        pass


class PDFExtractor(BaseExtractor):
    """Extractor for PDF files using pdfplumber and pypdf."""
    
    SUPPORTED_EXTENSIONS = ['.pdf']
    
    def can_extract(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS
    
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extract text and tables from PDF files."""
        try:
            import pdfplumber
            from pypdf import PdfReader
            
            text_content = ""
            tables = []
            metadata = {}
            
            # Extract metadata with pypdf
            try:
                reader = PdfReader(str(file_path))
                meta = reader.metadata
                metadata = {
                    'title': meta.title if meta else None,
                    'author': meta.author if meta else None,
                    'subject': meta.subject if meta else None,
                    'pages': len(reader.pages)
                }
            except Exception as e:
                logger.warning(f"Could not extract PDF metadata: {e}")
            
            # Extract text and tables with pdfplumber
            with pdfplumber.open(str(file_path)) as pdf:
                for i, page in enumerate(pdf.pages):
                    # Extract text
                    page_text = page.extract_text()
                    if page_text:
                        text_content += f"\n--- Page {i+1} ---\n{page_text}"
                    
                    # Extract tables
                    page_tables = page.extract_tables()
                    for j, table in enumerate(page_tables):
                        if table and len(table) > 1:
                            try:
                                df = pd.DataFrame(table[1:], columns=table[0])
                                df['_source_page'] = i + 1
                                df['_source_table'] = j + 1
                                tables.append(df)
                            except Exception as e:
                                logger.warning(f"Could not parse table {j+1} on page {i+1}: {e}")
            
            return ExtractionResult(
                success=True,
                file_path=file_path,
                file_type='pdf',
                text=text_content,
                tables=tables if tables else None,
                metadata=metadata
            )
            
        except ImportError as e:
            return ExtractionResult(
                success=False,
                file_path=file_path,
                file_type='pdf',
                errors=[f"Missing dependency: {e}. Install with: pip install pdfplumber pypdf"]
            )
        except Exception as e:
            logger.error(f"Error extracting PDF {file_path}: {e}")
            return ExtractionResult(
                success=False,
                file_path=file_path,
                file_type='pdf',
                errors=[str(e)]
            )


class DOCXExtractor(BaseExtractor):
    """Extractor for DOCX files using python-docx."""
    
    SUPPORTED_EXTENSIONS = ['.docx', '.doc']
    
    def can_extract(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS
    
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extract text and tables from DOCX files."""
        try:
            from docx import Document
            
            doc = Document(str(file_path))
            
            # Extract text from paragraphs
            text_content = "\n".join([para.text for para in doc.paragraphs])
            
            # Extract tables
            tables = []
            for i, table in enumerate(doc.tables):
                data = []
                for row in table.rows:
                    row_data = [cell.text.strip() for cell in row.cells]
                    data.append(row_data)
                
                if data and len(data) > 1:
                    try:
                        df = pd.DataFrame(data[1:], columns=data[0])
                        df['_source_table'] = i + 1
                        tables.append(df)
                    except Exception as e:
                        logger.warning(f"Could not parse DOCX table {i+1}: {e}")
            
            # Extract metadata
            metadata = {
                'title': doc.core_properties.title,
                'author': doc.core_properties.author,
                'created': str(doc.core_properties.created) if doc.core_properties.created else None,
                'modified': str(doc.core_properties.modified) if doc.core_properties.modified else None
            }
            
            return ExtractionResult(
                success=True,
                file_path=file_path,
                file_type='docx',
                text=text_content,
                tables=tables if tables else None,
                metadata=metadata
            )
            
        except ImportError as e:
            return ExtractionResult(
                success=False,
                file_path=file_path,
                file_type='docx',
                errors=[f"Missing dependency: {e}. Install with: pip install python-docx"]
            )
        except Exception as e:
            logger.error(f"Error extracting DOCX {file_path}: {e}")
            return ExtractionResult(
                success=False,
                file_path=file_path,
                file_type='docx',
                errors=[str(e)]
            )


class ExcelExtractor(BaseExtractor):
    """Extractor for Excel files (XLSX, XLS, CSV, TSV)."""
    
    SUPPORTED_EXTENSIONS = ['.xlsx', '.xls', '.csv', '.tsv']
    
    def can_extract(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS
    
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extract data from Excel/CSV files."""
        try:
            suffix = file_path.suffix.lower()
            tables = []
            metadata = {'sheets': []}
            
            if suffix in ['.csv']:
                df = pd.read_csv(file_path, encoding='utf-8')
                df['_source_sheet'] = 'main'
                tables.append(df)
                metadata['sheets'].append('main')
                
            elif suffix in ['.tsv']:
                df = pd.read_csv(file_path, sep='\t', encoding='utf-8')
                df['_source_sheet'] = 'main'
                tables.append(df)
                metadata['sheets'].append('main')
                
            else:  # Excel files
                excel_file = pd.ExcelFile(file_path)
                metadata['sheets'] = excel_file.sheet_names
                
                for sheet_name in excel_file.sheet_names:
                    try:
                        df = pd.read_excel(excel_file, sheet_name=sheet_name)
                        df['_source_sheet'] = sheet_name
                        tables.append(df)
                    except Exception as e:
                        logger.warning(f"Could not read sheet {sheet_name}: {e}")
            
            return ExtractionResult(
                success=True,
                file_path=file_path,
                file_type='excel',
                tables=tables if tables else None,
                metadata=metadata
            )
            
        except Exception as e:
            logger.error(f"Error extracting Excel {file_path}: {e}")
            return ExtractionResult(
                success=False,
                file_path=file_path,
                file_type='excel',
                errors=[str(e)]
            )


class JSONExtractor(BaseExtractor):
    """Extractor for JSON files."""
    
    SUPPORTED_EXTENSIONS = ['.json']
    
    def can_extract(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS
    
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extract data from JSON files."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Try to convert to DataFrame if it's tabular data
            tables = []
            if isinstance(data, list) and len(data) > 0:
                try:
                    df = pd.DataFrame(data)
                    tables.append(df)
                except Exception:
                    pass
            elif isinstance(data, dict):
                # Check for nested records
                for key, value in data.items():
                    if isinstance(value, list) and len(value) > 0:
                        try:
                            df = pd.DataFrame(value)
                            df['_source_key'] = key
                            tables.append(df)
                        except Exception:
                            pass
            
            return ExtractionResult(
                success=True,
                file_path=file_path,
                file_type='json',
                data=data,
                tables=tables if tables else None,
                metadata={'type': type(data).__name__, 'size': len(str(data))}
            )
            
        except Exception as e:
            logger.error(f"Error extracting JSON {file_path}: {e}")
            return ExtractionResult(
                success=False,
                file_path=file_path,
                file_type='json',
                errors=[str(e)]
            )


class ParquetExtractor(BaseExtractor):
    """Extractor for Parquet files."""
    
    SUPPORTED_EXTENSIONS = ['.parquet', '.pq']
    
    def can_extract(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS
    
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extract data from Parquet files."""
        try:
            df = pd.read_parquet(file_path)
            
            metadata = {
                'rows': len(df),
                'columns': list(df.columns),
                'dtypes': {col: str(dtype) for col, dtype in df.dtypes.items()}
            }
            
            return ExtractionResult(
                success=True,
                file_path=file_path,
                file_type='parquet',
                tables=[df],
                metadata=metadata
            )
            
        except Exception as e:
            logger.error(f"Error extracting Parquet {file_path}: {e}")
            return ExtractionResult(
                success=False,
                file_path=file_path,
                file_type='parquet',
                errors=[str(e)]
            )


class XMLExtractor(BaseExtractor):
    """Extractor for XML files."""
    
    SUPPORTED_EXTENSIONS = ['.xml']
    
    def can_extract(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS
    
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extract data from XML files."""
        try:
            import xml.etree.ElementTree as ET
            
            tree = ET.parse(file_path)
            root = tree.getroot()
            
            # Convert to text representation
            text_content = ET.tostring(root, encoding='unicode', method='text')
            
            # Try to convert to DataFrame (works for flat XML)
            tables = []
            try:
                # Attempt to read as tabular data
                records = []
                for child in root:
                    record = {elem.tag: elem.text for elem in child}
                    record['_tag'] = child.tag
                    records.append(record)
                
                if records:
                    df = pd.DataFrame(records)
                    tables.append(df)
            except Exception:
                pass
            
            metadata = {
                'root_tag': root.tag,
                'child_count': len(root),
                'namespaces': dict(root.attrib) if root.attrib else None
            }
            
            return ExtractionResult(
                success=True,
                file_path=file_path,
                file_type='xml',
                text=text_content,
                tables=tables if tables else None,
                data={'root': root.tag},
                metadata=metadata
            )
            
        except Exception as e:
            logger.error(f"Error extracting XML {file_path}: {e}")
            return ExtractionResult(
                success=False,
                file_path=file_path,
                file_type='xml',
                errors=[str(e)]
            )


class HTMLExtractor(BaseExtractor):
    """Extractor for HTML files."""
    
    SUPPORTED_EXTENSIONS = ['.html', '.htm']
    
    def can_extract(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS
    
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extract tables and text from HTML files."""
        try:
            from bs4 import BeautifulSoup
            
            with open(file_path, 'r', encoding='utf-8') as f:
                soup = BeautifulSoup(f.read(), 'html.parser')
            
            # Extract text
            text_content = soup.get_text(separator='\n', strip=True)
            
            # Extract tables
            tables = []
            html_tables = soup.find_all('table')
            for i, table in enumerate(html_tables):
                try:
                    # Convert HTML table to DataFrame
                    dfs = pd.read_html(str(table))
                    for df in dfs:
                        df['_source_table'] = i + 1
                        tables.append(df)
                except Exception as e:
                    logger.warning(f"Could not parse HTML table {i+1}: {e}")
            
            # Extract metadata
            title = soup.find('title')
            metadata = {
                'title': title.text if title else None,
                'table_count': len(html_tables)
            }
            
            return ExtractionResult(
                success=True,
                file_path=file_path,
                file_type='html',
                text=text_content,
                tables=tables if tables else None,
                metadata=metadata
            )
            
        except ImportError as e:
            return ExtractionResult(
                success=False,
                file_path=file_path,
                file_type='html',
                errors=[f"Missing dependency: {e}. Install with: pip install beautifulsoup4 lxml"]
            )
        except Exception as e:
            logger.error(f"Error extracting HTML {file_path}: {e}")
            return ExtractionResult(
                success=False,
                file_path=file_path,
                file_type='html',
                errors=[str(e)]
            )


class TextExtractor(BaseExtractor):
    """Extractor for plain text files."""
    
    SUPPORTED_EXTENSIONS = ['.txt', '.md', '.rst']
    
    def can_extract(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS
    
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extract content from text files."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text_content = f.read()
            
            metadata = {
                'lines': text_content.count('\n') + 1,
                'characters': len(text_content),
                'words': len(text_content.split())
            }
            
            return ExtractionResult(
                success=True,
                file_path=file_path,
                file_type='text',
                text=text_content,
                metadata=metadata
            )
            
        except Exception as e:
            logger.error(f"Error extracting text {file_path}: {e}")
            return ExtractionResult(
                success=False,
                file_path=file_path,
                file_type='text',
                errors=[str(e)]
            )


class MultiFormatExtractor:
    """
    Master extractor that delegates to appropriate format-specific extractors.
    """
    
    def __init__(self):
        self.extractors = [
            PDFExtractor(),
            DOCXExtractor(),
            ExcelExtractor(),
            JSONExtractor(),
            ParquetExtractor(),
            XMLExtractor(),
            HTMLExtractor(),
            TextExtractor()
        ]
    
    def extract(self, file_path: Union[str, Path]) -> ExtractionResult:
        """
        Extract data from file using appropriate extractor.
        
        Args:
            file_path: Path to the file to extract
            
        Returns:
            ExtractionResult with extracted data
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            return ExtractionResult(
                success=False,
                file_path=file_path,
                file_type='unknown',
                errors=[f"File not found: {file_path}"]
            )
        
        for extractor in self.extractors:
            if extractor.can_extract(file_path):
                logger.info(f"Extracting {file_path} using {extractor.__class__.__name__}")
                return extractor.extract(file_path)
        
        return ExtractionResult(
            success=False,
            file_path=file_path,
            file_type='unknown',
            errors=[f"No extractor available for file type: {file_path.suffix}"]
        )
    
    def extract_directory(self, directory: Union[str, Path], 
                         recursive: bool = True) -> List[ExtractionResult]:
        """
        Extract all supported files from a directory.
        
        Args:
            directory: Directory path to scan
            recursive: Whether to scan subdirectories
            
        Returns:
            List of ExtractionResults
        """
        directory = Path(directory)
        results = []
        
        if recursive:
            files = directory.rglob('*')
        else:
            files = directory.glob('*')
        
        for file_path in files:
            if file_path.is_file():
                for extractor in self.extractors:
                    if extractor.can_extract(file_path):
                        results.append(self.extract(file_path))
                        break
        
        return results
    
    def supported_extensions(self) -> List[str]:
        """Get list of all supported file extensions."""
        extensions = []
        for extractor in self.extractors:
            extensions.extend(extractor.SUPPORTED_EXTENSIONS)
        return extensions
