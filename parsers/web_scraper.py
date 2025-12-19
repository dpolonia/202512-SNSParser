"""
SNS Healthcare Data Parser - Web Scraper Module
Handles web scraping from SNS portals and transparency API.
Author: Daniel Polónia (PhD Research - Universidade de Aveiro)
"""

import os
import json
import time
import logging
import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urljoin, urlparse
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


@dataclass
class ScrapingResult:
    """Result of a web scraping operation."""
    success: bool
    url: str
    status_code: int = 0
    data: Optional[Any] = None
    html: Optional[str] = None
    headers: Optional[Dict] = None
    elapsed_time: float = 0.0
    errors: Optional[List[str]] = None
    cached: bool = False


@dataclass
class APIResponse:
    """Structured response from the Transparency API."""
    success: bool
    dataset_id: str
    total_records: int = 0
    records: List[Dict] = field(default_factory=list)
    fields: List[str] = field(default_factory=list)
    metadata: Optional[Dict] = None
    next_url: Optional[str] = None
    errors: Optional[List[str]] = None


class RateLimiter:
    """Token bucket rate limiter for API requests."""
    
    def __init__(self, requests_per_minute: int = 100):
        self.requests_per_minute = requests_per_minute
        self.tokens = requests_per_minute
        self.last_update = time.time()
        self.min_interval = 60.0 / requests_per_minute
    
    def acquire(self) -> float:
        """
        Acquire a token for making a request.
        Returns wait time if rate limited, 0 otherwise.
        """
        current_time = time.time()
        elapsed = current_time - self.last_update
        
        # Refill tokens based on elapsed time
        self.tokens = min(
            self.requests_per_minute,
            self.tokens + elapsed * (self.requests_per_minute / 60.0)
        )
        self.last_update = current_time
        
        if self.tokens >= 1:
            self.tokens -= 1
            return 0.0
        else:
            wait_time = (1 - self.tokens) * (60.0 / self.requests_per_minute)
            time.sleep(wait_time)
            self.tokens = 0
            return wait_time


class CacheManager:
    """Simple file-based cache for web responses."""
    
    def __init__(self, cache_dir: Path, ttl_hours: int = 24):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl_seconds = ttl_hours * 3600
    
    def _get_cache_key(self, url: str, params: Optional[Dict] = None) -> str:
        """Generate cache key from URL and parameters."""
        key_str = url + json.dumps(params or {}, sort_keys=True)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def get(self, url: str, params: Optional[Dict] = None) -> Optional[Dict]:
        """Get cached response if valid."""
        cache_key = self._get_cache_key(url, params)
        cache_file = self.cache_dir / f"{cache_key}.json"
        
        if cache_file.exists():
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cached = json.load(f)
                
                cached_time = datetime.fromisoformat(cached['cached_at'])
                age = (datetime.now() - cached_time).total_seconds()
                
                if age < self.ttl_seconds:
                    return cached['data']
                else:
                    cache_file.unlink()  # Remove expired cache
            except Exception as e:
                logger.warning(f"Cache read error: {e}")
        
        return None
    
    def set(self, url: str, data: Any, params: Optional[Dict] = None):
        """Cache response data."""
        cache_key = self._get_cache_key(url, params)
        cache_file = self.cache_dir / f"{cache_key}.json"
        
        try:
            cached = {
                'url': url,
                'params': params,
                'cached_at': datetime.now().isoformat(),
                'data': data
            }
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(cached, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"Cache write error: {e}")


class SNSWebScraper:
    """
    Web scraper for SNS portals with rate limiting and caching.
    """
    
    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        rate_limit: int = 100,
        timeout: int = 30,
        retry_attempts: int = 3
    ):
        self.rate_limiter = RateLimiter(rate_limit)
        self.timeout = timeout
        self.retry_attempts = retry_attempts
        
        # Setup session with retry
        self.session = requests.Session()
        retries = Retry(
            total=retry_attempts,
            backoff_factor=0.5,
            status_forcelist=[500, 502, 503, 504]
        )
        self.session.mount('http://', HTTPAdapter(max_retries=retries))
        self.session.mount('https://', HTTPAdapter(max_retries=retries))
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (compatible; SNSResearchBot/1.0; PhD Research)',
            'Accept': 'application/json, text/html, */*',
            'Accept-Language': 'pt-PT,pt;q=0.9,en;q=0.8'
        })
        
        # Setup cache
        if cache_dir:
            self.cache = CacheManager(cache_dir)
        else:
            self.cache = None
    
    def fetch(
        self,
        url: str,
        params: Optional[Dict] = None,
        use_cache: bool = True
    ) -> ScrapingResult:
        """
        Fetch content from URL with rate limiting and caching.
        
        Args:
            url: URL to fetch
            params: Query parameters
            use_cache: Whether to use cache
            
        Returns:
            ScrapingResult with fetched data
        """
        # Check cache first
        if use_cache and self.cache:
            cached_data = self.cache.get(url, params)
            if cached_data is not None:
                logger.debug(f"Cache hit for {url}")
                return ScrapingResult(
                    success=True,
                    url=url,
                    status_code=200,
                    data=cached_data,
                    cached=True
                )
        
        # Rate limit
        wait_time = self.rate_limiter.acquire()
        if wait_time > 0:
            logger.debug(f"Rate limited, waited {wait_time:.2f}s")
        
        start_time = time.time()
        
        try:
            response = self.session.get(
                url,
                params=params,
                timeout=self.timeout
            )
            elapsed = time.time() - start_time
            
            if response.status_code == 200:
                # Try to parse as JSON
                try:
                    data = response.json()
                except (json.JSONDecodeError, ValueError):
                    data = None
                
                result = ScrapingResult(
                    success=True,
                    url=url,
                    status_code=response.status_code,
                    data=data,
                    html=response.text if data is None else None,
                    headers=dict(response.headers),
                    elapsed_time=elapsed
                )
                
                # Cache successful response
                if use_cache and self.cache and data:
                    self.cache.set(url, data, params)
                
                return result
            else:
                return ScrapingResult(
                    success=False,
                    url=url,
                    status_code=response.status_code,
                    elapsed_time=elapsed,
                    errors=[f"HTTP {response.status_code}: {response.reason}"]
                )
                
        except requests.exceptions.RequestException as e:
            elapsed = time.time() - start_time
            logger.error(f"Request error for {url}: {e}")
            return ScrapingResult(
                success=False,
                url=url,
                elapsed_time=elapsed,
                errors=[str(e)]
            )


class TransparencyAPIClient:
    """
    Client for the SNS Transparency Portal API.
    Supports both v1 and v2 API endpoints.
    """
    
    API_V1_BASE = "https://transparencia.sns.gov.pt/api/records/1.0/search/"
    API_V2_BASE = "https://transparencia.sns.gov.pt/api/explore/v2.1/catalog/datasets/"
    
    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        rate_limit: int = 100
    ):
        self.scraper = SNSWebScraper(
            cache_dir=cache_dir,
            rate_limit=rate_limit
        )
    
    def get_dataset_records(
        self,
        dataset_id: str,
        filters: Optional[Dict[str, Any]] = None,
        limit: int = 100,
        offset: int = 0,
        api_version: int = 2
    ) -> APIResponse:
        """
        Fetch records from a transparency portal dataset.
        
        Args:
            dataset_id: Dataset identifier
            filters: Filter conditions (e.g., {'nif': '503178849', 'ano': '2023'})
            limit: Maximum records per request
            offset: Starting offset
            api_version: API version (1 or 2)
            
        Returns:
            APIResponse with records
        """
        if api_version == 2:
            return self._fetch_v2(dataset_id, filters, limit, offset)
        else:
            return self._fetch_v1(dataset_id, filters, limit, offset)
    
    def _fetch_v2(
        self,
        dataset_id: str,
        filters: Optional[Dict],
        limit: int,
        offset: int
    ) -> APIResponse:
        """Fetch using API v2."""
        url = f"{self.API_V2_BASE}{dataset_id}/records"
        
        params = {
            'limit': limit,
            'offset': offset
        }
        
        # Build filter clause (SQL-like WHERE)
        if filters:
            where_clauses = []
            for key, value in filters.items():
                if isinstance(value, str):
                    where_clauses.append(f"{key}='{value}'")
                elif isinstance(value, list):
                    values = "','".join(str(v) for v in value)
                    where_clauses.append(f"{key} IN ('{values}')")
                else:
                    where_clauses.append(f"{key}={value}")
            
            if where_clauses:
                params['where'] = ' AND '.join(where_clauses)
        
        result = self.scraper.fetch(url, params)
        
        if result.success and result.data:
            records = result.data.get('results', [])
            total = result.data.get('total_count', len(records))
            
            # Extract next URL if more records available
            next_url = None
            if offset + limit < total:
                next_url = f"{url}?limit={limit}&offset={offset + limit}"
            
            return APIResponse(
                success=True,
                dataset_id=dataset_id,
                total_records=total,
                records=records,
                fields=list(records[0].keys()) if records else [],
                next_url=next_url,
                metadata={'api_version': 2, 'offset': offset}
            )
        else:
            return APIResponse(
                success=False,
                dataset_id=dataset_id,
                errors=result.errors
            )
    
    def _fetch_v1(
        self,
        dataset_id: str,
        filters: Optional[Dict],
        limit: int,
        offset: int
    ) -> APIResponse:
        """Fetch using API v1."""
        params = {
            'dataset': dataset_id,
            'rows': limit,
            'start': offset
        }
        
        # Build refine filters
        if filters:
            refines = []
            for key, value in filters.items():
                if isinstance(value, list):
                    for v in value:
                        refines.append(f"refine.{key}={v}")
                else:
                    refines.append(f"refine.{key}={value}")
            
            if refines:
                params['q'] = ' AND '.join(refines)
        
        result = self.scraper.fetch(self.API_V1_BASE, params)
        
        if result.success and result.data:
            records = [r.get('fields', {}) for r in result.data.get('records', [])]
            total = result.data.get('nhits', len(records))
            
            return APIResponse(
                success=True,
                dataset_id=dataset_id,
                total_records=total,
                records=records,
                fields=list(records[0].keys()) if records else [],
                metadata={'api_version': 1, 'offset': offset}
            )
        else:
            return APIResponse(
                success=False,
                dataset_id=dataset_id,
                errors=result.errors
            )
    
    def fetch_all_records(
        self,
        dataset_id: str,
        filters: Optional[Dict[str, Any]] = None,
        batch_size: int = 100,
        max_records: Optional[int] = None
    ) -> APIResponse:
        """
        Fetch all records from a dataset with pagination.
        
        Args:
            dataset_id: Dataset identifier
            filters: Filter conditions
            batch_size: Records per request
            max_records: Maximum total records to fetch
            
        Returns:
            APIResponse with all fetched records
        """
        all_records = []
        offset = 0
        total_count = None
        
        while True:
            logger.info(f"Fetching {dataset_id} offset={offset}")
            
            response = self.get_dataset_records(
                dataset_id=dataset_id,
                filters=filters,
                limit=batch_size,
                offset=offset
            )
            
            if not response.success:
                logger.error(f"Failed to fetch {dataset_id}: {response.errors}")
                break
            
            if total_count is None:
                total_count = response.total_records
                logger.info(f"Total records available: {total_count}")
            
            all_records.extend(response.records)
            offset += batch_size
            
            # Check termination conditions
            if len(response.records) < batch_size:
                break
            
            if max_records and len(all_records) >= max_records:
                all_records = all_records[:max_records]
                break
            
            if offset >= total_count:
                break
        
        return APIResponse(
            success=True,
            dataset_id=dataset_id,
            total_records=len(all_records),
            records=all_records,
            fields=response.fields if response.success else [],
            metadata={'total_available': total_count}
        )
    
    def list_datasets(self) -> List[Dict]:
        """List all available datasets in the transparency portal."""
        url = "https://transparencia.sns.gov.pt/api/explore/v2.1/catalog/datasets"
        params = {'limit': 100}
        
        result = self.scraper.fetch(url, params)
        
        if result.success and result.data:
            datasets = result.data.get('results', [])
            return [
                {
                    'dataset_id': ds.get('dataset_id'),
                    'title': ds.get('metas', {}).get('default', {}).get('title'),
                    'description': ds.get('metas', {}).get('default', {}).get('description'),
                    'records_count': ds.get('metas', {}).get('default', {}).get('records_count'),
                    'modified': ds.get('metas', {}).get('default', {}).get('modified')
                }
                for ds in datasets
            ]
        
        return []


class InstitutionScraper:
    """
    Scraper for individual institution websites and reports.
    """
    
    def __init__(self, cache_dir: Optional[Path] = None):
        self.scraper = SNSWebScraper(cache_dir=cache_dir, rate_limit=30)
    
    def scrape_institution_page(self, url: str) -> ScrapingResult:
        """Scrape an institution's main page for links and data."""
        result = self.scraper.fetch(url, use_cache=True)
        
        if result.success and result.html:
            try:
                from bs4 import BeautifulSoup
                
                soup = BeautifulSoup(result.html, 'html.parser')
                
                # Extract links to reports
                report_links = []
                for link in soup.find_all('a', href=True):
                    href = link['href']
                    text = link.get_text(strip=True)
                    
                    # Filter for report-like links
                    if any(ext in href.lower() for ext in ['.pdf', '.xlsx', '.xls', '.docx']):
                        full_url = urljoin(url, href)
                        report_links.append({
                            'url': full_url,
                            'text': text,
                            'type': Path(urlparse(href).path).suffix.lower()
                        })
                
                result.data = {
                    'title': soup.title.string if soup.title else None,
                    'report_links': report_links,
                    'link_count': len(report_links)
                }
                
            except ImportError:
                logger.warning("BeautifulSoup not available for HTML parsing")
        
        return result
    
    def download_file(
        self,
        url: str,
        destination: Path,
        overwrite: bool = False
    ) -> Tuple[bool, str]:
        """
        Download a file to the specified destination.
        
        Args:
            url: URL of the file to download
            destination: Local path to save the file
            overwrite: Whether to overwrite existing files
            
        Returns:
            Tuple of (success, message)
        """
        if destination.exists() and not overwrite:
            return True, f"File already exists: {destination}"
        
        destination.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            self.rate_limiter = self.scraper.rate_limiter
            self.rate_limiter.acquire()
            
            response = self.scraper.session.get(url, stream=True, timeout=60)
            response.raise_for_status()
            
            with open(destination, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            return True, f"Downloaded: {destination}"
            
        except Exception as e:
            logger.error(f"Download error for {url}: {e}")
            return False, str(e)
