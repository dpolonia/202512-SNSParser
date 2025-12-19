"""
SNS Healthcare Data Parser - Configuration Module
Handles all configuration and settings for the parser.
Author: Daniel Polónia (PhD Research - Universidade de Aveiro)
"""

import os
import json
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from pathlib import Path

@dataclass
class ParserConfig:
    """Main configuration class for the SNS parser."""

    # Base directories - using project root as base
    base_dir: Path = field(default_factory=lambda: Path(__file__).parent.parent)
    data_dir: Path = field(default_factory=lambda: Path(__file__).parent.parent / "data")
    output_dir: Path = field(default_factory=lambda: Path(__file__).parent.parent / "data" / "exports")
    
    # API settings
    transparency_api_base: str = "https://transparencia.sns.gov.pt/api/explore/v2.1/catalog/datasets"
    transparency_api_v1: str = "https://transparencia.sns.gov.pt/api/records/1.0/search/"
    rate_limit_requests: int = 100
    rate_limit_window: int = 60  # seconds
    request_timeout: int = 30
    retry_attempts: int = 3
    retry_delay: int = 5
    
    # Logging
    log_level: str = "INFO"
    log_file: str = "sns_parser.log"
    
    # GCP Integration
    gcp_project_id: str = "cfe-481512"
    bigquery_dataset: str = "sns_data"
    storage_bucket: str = "cfe-481512-sns-data"
    
    # File formats supported
    supported_formats: List[str] = field(default_factory=lambda: [
        '.pdf', '.docx', '.xlsx', '.xls', '.csv', '.json', 
        '.parquet', '.xml', '.html', '.txt'
    ])
    
    def __post_init__(self):
        """Initialize directories and logging after creation."""
        self._setup_directories()
        self._setup_logging()
        
    def _setup_directories(self):
        """Create required directory structure."""
        directories = [
            self.data_dir / "institutions",
            self.data_dir / "raw",
            self.data_dir / "processed",
            self.data_dir / "exports",
            self.base_dir / "logs",
            self.base_dir / "cache",
        ]
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
    
    def _setup_logging(self):
        """Configure logging for the parser."""
        log_path = self.base_dir / "logs" / self.log_file
        logging.basicConfig(
            level=getattr(logging, self.log_level),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_path),
                logging.StreamHandler()
            ]
        )
    
    def get_institution_dir(self, institution_id: str) -> Path:
        """Get the data directory for a specific institution."""
        inst_dir = self.data_dir / "institutions" / institution_id
        subdirs = ["financial", "operational", "governance", "reports", "raw"]
        for subdir in subdirs:
            (inst_dir / subdir).mkdir(parents=True, exist_ok=True)
        return inst_dir
    
    @classmethod
    def load_institutions(cls, config_path: Optional[Path] = None) -> Dict:
        """Load institutions configuration from JSON file."""
        if config_path is None:
            config_path = Path(__file__).parent / "institutions.json"
        
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)


@dataclass
class TransparencyDataset:
    """Represents a dataset from the transparency portal."""
    id: str
    description: str
    frequency: str
    target_table: Optional[str] = None
    fields: List[str] = field(default_factory=list)


class DatasetRegistry:
    """Registry of available datasets from the transparency portal."""
    
    DATASETS = {
        "agregados-economico-financeiros": TransparencyDataset(
            id="agregados-economico-financeiros",
            description="Agregados Económico-Financeiros",
            frequency="monthly",
            target_table="financial_aggregates",
            fields=["entidade", "nif", "ano", "mes", "ativo_total", "passivo_total", 
                   "resultado_liquido", "proveitos_operacionais", "custos_operacionais"]
        ),
        "despesa-com-medicamentos-nos-hospitais-do-sns": TransparencyDataset(
            id="despesa-com-medicamentos-nos-hospitais-do-sns",
            description="Despesa com Medicamentos",
            frequency="monthly",
            target_table="medication_expenses",
            fields=["entidade", "nif", "ano", "mes", "despesa_total", "despesa_ambulatorio"]
        ),
        "lotacao-hospitalar-para-doentes-agudos-1": TransparencyDataset(
            id="lotacao-hospitalar-para-doentes-agudos-1",
            description="Lotação Hospitalar",
            frequency="monthly",
            target_table="bed_capacity",
            fields=["entidade", "nif", "ano", "mes", "lotacao_praticada", "altas", "demora_media"]
        ),
        "tempos-de-espera": TransparencyDataset(
            id="tempos-de-espera",
            description="Tempos de Espera",
            frequency="monthly",
            target_table="waiting_times",
            fields=["entidade", "nif", "ano", "mes", "especialidade", "tempo_medio"]
        ),
        "pessoal-ao-servico": TransparencyDataset(
            id="pessoal-ao-servico",
            description="Recursos Humanos",
            frequency="monthly",
            target_table="personnel",
            fields=["entidade", "nif", "ano", "mes", "categoria", "numero"]
        ),
        "portal-base": TransparencyDataset(
            id="portal-base",
            description="Contratos Públicos",
            frequency="continuous",
            target_table="public_contracts",
            fields=["entidade_adjudicante", "nif", "ano", "tipo_procedimento", "valor_contrato"]
        )
    }
    
    @classmethod
    def get_dataset(cls, dataset_id: str) -> Optional[TransparencyDataset]:
        """Get dataset configuration by ID."""
        return cls.DATASETS.get(dataset_id)
    
    @classmethod
    def list_datasets(cls) -> List[str]:
        """List all available dataset IDs."""
        return list(cls.DATASETS.keys())
