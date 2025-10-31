import requests
DDG_API_URL = "https://api.duckduckgo.com/"
WIKI_API_URL = "https://en.wikipedia.org/w/api.php"
WIKI_REST_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/"

HEADERS = {
    "User-Agent": "MyResearchAgent/1.0 (https://example.com)"
}

def search_wikipedia(query: str, max_results: int = 3) -> list:
    results = []
    try:
        resp = requests.get(
            WIKI_API_URL,
            headers=HEADERS,
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": max_results,
                "format": "json",
                "utf8": 1
            },
            timeout=5
        )
        if resp.status_code != 200:
            print(f"[Wiki Search Error] Status {resp.status_code}: {resp.text}")
            return results

        data = resp.json()
        search_results = data.get("query", {}).get("search", [])
        for item in search_results:
            title = item.get("title")
            snippet = item.get("snippet", "")
            page_url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
            snippet_text = snippet.replace("<span class=\"searchmatch\">", "").replace("</span>", "")
            results.append({"title": title, "snippet": snippet_text, "url": page_url})
    except Exception as e:
        print(f"[Wiki Search Exception] {e}")
    return results

def wiki_summary(title: str) -> str:
    try:
        resp = requests.get(WIKI_REST_URL + title.replace(' ', '_'), headers=HEADERS, timeout=5)
        if resp.status_code != 200:
            print(f"[Wiki Summary Error] Status {resp.status_code}: {resp.text}")
            return ""
        data = resp.json()
        return data.get("extract", "").strip()
    except Exception as e:
        print(f"[Wiki Summary Exception] {e}")
        return ""

def search_duckduckgo(query: str) -> dict:
    """
    Query the DuckDuckGo Instant Answer API for the query.
    Returns the JSON response with keys like AbstractText, RelatedTopics, Results, etc.
    """
    print("DuckDuckGo Search query:", query)
    try:
        resp = requests.get(DDG_API_URL, params={
            "q": query,
            "format": "json",
            "no_html": 1,
            "no_redirect": 1,
            "skip_disambig": 1
        }, timeout=5)
        return resp.json()
    except Exception as e:
        print(f"[DuckDuckGo API Error] {e}")
        return {}
