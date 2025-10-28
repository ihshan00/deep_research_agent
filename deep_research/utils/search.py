"""Web search and document retrieval utilities."""

from typing import Dict, List
import requests
from tenacity import retry, stop_after_attempt, wait_exponential

from deep_research.utils.cache import QueryCache


class RateLimiter:
    """Simple rate limiter for API calls."""
    
    def __init__(self, max_requests: int = 60, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = []
    
    def wait_if_needed(self):
        """Wait if rate limit would be exceeded."""
        now = time.time()
        
        # Remove old requests
        self.requests = [r for r in self.requests if now - r < self.window_seconds]
        
        if len(self.requests) >= self.max_requests:
            sleep_time = self.requests[0] + self.window_seconds - now
            if sleep_time > 0:
                time.sleep(sleep_time)
        
        self.requests.append(now)


class SearchClient:
    """Web search client with caching and rate limiting."""
    
    def __init__(self):
        self.cache = QueryCache()
        self.rate_limiter = RateLimiter()
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10)
    )
    def search(self, query: str) -> List[Dict]:
        """Perform a web search with caching and rate limiting."""
        # Check cache first
        cached = self.cache.get(query)
        if cached:
            return cached
        
        # Wait for rate limit
        self.rate_limiter.wait_if_needed()
        
        # TODO: Implement actual search API call
        # For PoC, return mock results
        results = [
            {
                "title": "Mock Result 1",
                "url": "https://example.com/1",
                "snippet": "This is a mock search result"
            }
        ]
        
        # Cache results
        self.cache.set(query, results)
        
        return results


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=10)
)
def search_web(query: str) -> List[Dict]:
    """Perform a web search."""
    client = SearchClient()
    return client.search(query)


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=10)
)
def search_documents(results: List[Dict]) -> List[Dict]:
    """Fetch and process documents from search results."""
    documents = []
    
    for result in results:
        try:
            # TODO: Implement actual document fetching
            # For PoC, return mock document content
            document = {
                "url": result["url"],
                "title": result["title"],
                "content": "Mock document content"
            }
            documents.append(document)
            
        except Exception as e:
            print(f"Error fetching document {result['url']}: {e}")
            continue
    
    return documents