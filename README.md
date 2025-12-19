# SNS Healthcare Data Parser

Sistema de extração, processamento e armazenamento de dados do Sistema Nacional de Saúde (SNS) português, desenvolvido para suporte à investigação em sustentabilidade financeira hospitalar.

## 🎯 Contexto

Este parser foi desenvolvido para o projecto de doutoramento em Finanças Corporativas Avançadas na Universidade de Aveiro, focado na análise de 42 instituições de saúde portuguesas:
- **39 Unidades Locais de Saúde (ULS)** - reorganizadas pelo Decreto-Lei 102/2023
- **3 Institutos Portugueses de Oncologia (IPO)** - Porto, Coimbra e Lisboa

## 📁 Estrutura do Projecto

```
sns_parser/
├── config/
│   ├── settings.py          # Configurações e parâmetros
│   └── institutions.json    # Base de dados das 42 instituições
├── extractors/
│   └── file_extractors.py   # Extractores multi-formato
├── parsers/
│   └── web_scraper.py       # Web scraping e API client
├── orchestrator.py          # Orquestrador principal
├── data/
│   ├── institutions/        # Dados por instituição
│   │   ├── uls_braga/
│   │   │   ├── financial/
│   │   │   ├── operational/
│   │   │   ├── governance/
│   │   │   └── reports/
│   │   └── ...
│   ├── raw/                  # Dados brutos
│   ├── processed/            # Dados processados
│   └── exports/              # Exportações
├── cache/                    # Cache de requests
├── logs/                     # Logs do sistema
└── requirements.txt
```

## 🔧 Instalação

```bash
# Clonar/criar directório
mkdir -p ~/sns_parser
cd ~/sns_parser

# Instalar dependências
pip install -r requirements.txt --break-system-packages

# Verificar instalação
python -c "from orchestrator import SNSDataOrchestrator; print('OK')"
```

## 📊 Formatos Suportados

| Formato | Extensões | Extractor |
|---------|-----------|-----------|
| PDF | .pdf | PDFExtractor (pdfplumber + pypdf) |
| Word | .docx, .doc | DOCXExtractor (python-docx) |
| Excel | .xlsx, .xls, .csv, .tsv | ExcelExtractor (pandas + openpyxl) |
| JSON | .json | JSONExtractor |
| Parquet | .parquet, .pq | ParquetExtractor |
| XML | .xml | XMLExtractor |
| HTML | .html, .htm | HTMLExtractor (BeautifulSoup) |
| Text | .txt, .md, .rst | TextExtractor |

## 🚀 Utilização

### 1. Colecção Completa de Dados

```python
from orchestrator import SNSDataOrchestrator

# Inicializar orquestrador
orchestrator = SNSDataOrchestrator()

# Executar colecção completa (2017-2024)
orchestrator.run_full_collection(
    years=[2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024]
)
```

### 2. Colecção de Dataset Específico

```python
# Colectar apenas dados financeiros
results = orchestrator.fetch_transparency_data(
    dataset_id='agregados-economico-financeiros',
    institutions=['uls_braga', 'ipo_porto'],
    years=[2023, 2024]
)
```

### 3. Extracção de Ficheiros Locais

```python
# Extrair dados de directório com ficheiros
results = orchestrator.extract_local_files(
    directory='/path/to/reports',
    institution_id='uls_coimbra'
)

for result in results:
    if result.success:
        print(f"Extraído: {result.file_path}")
        if result.tables:
            print(f"  - {len(result.tables)} tabelas encontradas")
```

### 4. Extracção Multi-Formato Directa

```python
from extractors.file_extractors import MultiFormatExtractor

extractor = MultiFormatExtractor()

# Extrair PDF
result = extractor.extract('/path/to/relatorio_contas.pdf')
if result.success:
    print(f"Texto: {len(result.text)} caracteres")
    print(f"Tabelas: {len(result.tables or [])}")

# Extrair Excel
result = extractor.extract('/path/to/dados_financeiros.xlsx')
for table in result.tables:
    print(table.head())
```

### 5. API do Portal de Transparência

```python
from parsers.web_scraper import TransparencyAPIClient

api = TransparencyAPIClient()

# Listar datasets disponíveis
datasets = api.list_datasets()
for ds in datasets:
    print(f"{ds['dataset_id']}: {ds['title']}")

# Obter registos de um dataset
response = api.fetch_all_records(
    dataset_id='agregados-economico-financeiros',
    filters={'nif': '503178849', 'ano': ['2023', '2024']}
)

if response.success:
    import pandas as pd
    df = pd.DataFrame(response.records)
    print(df.head())
```

### 6. Exportação de Dados

```python
# Exportar todos os dados de uma instituição
path = orchestrator.export_institution_data(
    institution_id='uls_sao_joao',
    output_format='xlsx'  # ou 'parquet', 'json', 'csv'
)
print(f"Exportado para: {path}")
```

### 7. Linha de Comando

```bash
# Colecção completa
python orchestrator.py collect --years 2023 2024

# Colecção de dataset específico
python orchestrator.py collect --dataset agregados-economico-financeiros

# Extracção de directório
python orchestrator.py extract --directory /path/to/files --institution uls_braga

# Exportação
python orchestrator.py export --institution uls_porto --format xlsx

# Estatísticas
python orchestrator.py stats
```

## 📋 Datasets Disponíveis

| Dataset ID | Descrição | Frequência |
|------------|-----------|------------|
| agregados-economico-financeiros | Agregados económico-financeiros | Mensal |
| despesa-com-medicamentos-nos-hospitais-do-sns | Despesa com medicamentos | Mensal |
| lotacao-hospitalar-para-doentes-agudos-1 | Lotação hospitalar | Mensal |
| tempos-de-espera | Tempos de espera | Mensal |
| pessoal-ao-servico | Recursos humanos | Mensal |
| portal-base | Contratos públicos | Contínuo |

## 🏥 Lista de Instituições

### ULS (39 instituições)

**ULS Originais (8):**
- ULS de Matosinhos (1999)
- ULS do Alto Minho (2008)
- ULS do Nordeste (2011)
- ULS da Guarda (2008)
- ULS de Castelo Branco (2011)
- ULS do Baixo Alentejo (2008)
- ULS do Norte Alentejano (2007)
- ULS do Litoral Alentejano (2012)

**ULS 2024 (31):**
- Criadas pelo Decreto-Lei 102/2023
- Integram centros hospitalares + ACES
- Cobertura nacional completa

### IPO (3 institutos)
- IPO do Porto (1974)
- IPO de Coimbra (1953)
- IPO de Lisboa (1923)

## 🔐 Base de Dados SQLite

O sistema mantém uma base de dados SQLite (`sns_institutions.db`) com:

```sql
-- Tabelas principais
institutions       -- 42 instituições com metadados
data_files        -- Registo de ficheiros recolhidos
extracted_data    -- Dados extraídos e estruturados
api_fetch_log     -- Log de chamadas à API
```

### Consultas Úteis

```python
import sqlite3
import pandas as pd

conn = sqlite3.connect('data/sns_institutions.db')

# Listar todas as ULS
df = pd.read_sql("SELECT * FROM institutions WHERE type LIKE 'ULS%'", conn)

# Ver ficheiros de uma instituição
df = pd.read_sql("""
    SELECT * FROM data_files 
    WHERE institution_id = 'uls_braga' 
    ORDER BY created_at DESC
""", conn)

# Estatísticas de colecção
df = pd.read_sql("""
    SELECT dataset_id, COUNT(*) as fetches, SUM(records_fetched) as total
    FROM api_fetch_log 
    WHERE success = 1 
    GROUP BY dataset_id
""", conn)
```

## 🔄 Integração com GCP

O parser está preparado para integração com Google Cloud Platform:

```python
# Configurar em config/settings.py
gcp_project_id = "cfe-481512"
bigquery_dataset = "sns_data"
storage_bucket = "cfe-481512-sns-data"
```

Ver `SNS_Data_Pipeline_Tutorial.md` no projecto para configuração detalhada.

## 📈 Métricas de Qualidade

```python
# Obter estatísticas do dashboard
stats = orchestrator.get_dashboard_data()
print(f"Instituições: {stats['total_institutions']}")
print(f"  - ULS: {stats['uls_count']}")
print(f"  - IPO: {stats['ipo_count']}")
print(f"Ficheiros: {stats['total_files']}")
print(f"Registos: {stats['total_extracted_records']}")
```

## 🛠️ Desenvolvimento

### Adicionar Novo Extractor

```python
from extractors.file_extractors import BaseExtractor, ExtractionResult

class CustomExtractor(BaseExtractor):
    SUPPORTED_EXTENSIONS = ['.custom']
    
    def can_extract(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS
    
    def extract(self, file_path: Path) -> ExtractionResult:
        # Implementar lógica de extracção
        pass
```

### Adicionar Novo Dataset

```python
# Em config/settings.py, adicionar ao DatasetRegistry
DatasetRegistry.DATASETS['novo-dataset'] = TransparencyDataset(
    id='novo-dataset',
    description='Descrição do Dataset',
    frequency='monthly',
    target_table='target_table_name',
    fields=['campo1', 'campo2']
)
```

## 📝 Notas Importantes

1. **Rate Limiting**: O parser implementa rate limiting (100 req/min) para respeitar os limites da API
2. **Cache**: Respostas são cacheadas por 24h por defeito
3. **Encoding**: Todos os ficheiros são tratados com UTF-8
4. **Logging**: Logs completos em `logs/sns_parser.log`

## 📚 Referências

- [Portal de Transparência SNS](https://transparencia.sns.gov.pt)
- [Portal SNS](https://www.sns.gov.pt)
- [Decreto-Lei 102/2023](https://dre.pt/dre/detalhe/decreto-lei/102-2023-223969698)
- [Karakolias (2025) - Greek Hospital Sustainability](https://doi.org/...)

## 👤 Autor

**Daniel Polónia**
- Doutoramento em Finanças Corporativas Avançadas
- Universidade de Aveiro
- ID: 6815

## 📄 Licença

Este projecto é desenvolvido exclusivamente para fins de investigação académica.
