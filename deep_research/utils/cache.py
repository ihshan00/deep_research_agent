"""Cache management for search queries."""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Optional

from tenacity import retry, stop_after_attempt, wait_exponential


class QueryCache:
    """Cache for search queries with expiration."""
    
    def __init__(self, cache_dir: Optional[Path] = None):
        self.cache_dir = cache_dir or Path.home() / ".deep_research" / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.expiration = timedelta(hours=24)
    
    def _get_cache_path(self, query_hash: str) -> Path:
        """Get the cache file path for a query."""
        return self.cache_dir / f"{query_hash}.json"
    
    def get(self, query: str) -> Optional[Dict]:
        """Get cached results for a query."""
        query_hash = hash(query)
        cache_path = self._get_cache_path(query_hash)
        
        if not cache_path.exists():
            return None
        
        try:
            with open(cache_path) as f:
                cached = json.load(f)
            
            # Check expiration
            cached_time = datetime.fromisoformat(cached["timestamp"])
            if datetime.utcnow() - cached_time > self.expiration:
                return None
            
            return cached["results"]
            
        except (json.JSONDecodeError, KeyError):
            return None
    
    def set(self, query: str, results: Dict):
        """Cache results for a query."""
        query_hash = hash(query)
        cache_path = self._get_cache_path(query_hash)
        
        cache_data = {
            "query": query,
            "results": results,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        with open(cache_path, "w") as f:
            json.dump(cache_data, f)
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10)
    )
    def get_with_retry(self, query: str) -> Optional[Dict]:
        """Get cached results with retry logic."""
        return self.get(query)