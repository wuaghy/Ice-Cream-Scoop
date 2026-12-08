"""Academic discovery through public scholarly metadata APIs."""

from __future__ import annotations

import json
import urllib.parse

from research_tool.web import _request


def _abstract_from_inverted_index(index: dict | None) -> str:
    if not index:
        return ""
    words: list[tuple[int, str]] = []
    for word, positions in index.items():
        for position in positions:
            words.append((int(position), word))
    words.sort()
    return " ".join(word for _, word in words)


def _openalex(query: str, limit: int) -> list[dict]:
    params = urllib.parse.urlencode({
        "search": query,
        "per-page": limit,
        "sort": "relevance_score:desc",
        "select": "id,doi,title,publication_year,type,authorships,primary_location,biblio,cited_by_count,open_access,abstract_inverted_index,language",
    })
    payload, _, _ = _request("https://api.openalex.org/works?" + params,
                             headers={"Accept": "application/json", "User-Agent": "LayaResearch/2.0 (mailto:research@example.org)"})
    items = json.loads(payload).get("results", [])
    papers = []
    for item in items:
        location = item.get("primary_location") or {}
        source = location.get("source") or {}
        doi = item.get("doi") or ""
        landing = location.get("landing_page_url") or doi or item.get("id", "")
        authors = [((a.get("author") or {}).get("display_name", "")) for a in item.get("authorships", [])]
        papers.append({
            "id": item.get("id", ""), "provider": "OpenAlex", "title": item.get("title", ""),
            "url": landing, "doi": doi, "year": item.get("publication_year"), "type": item.get("type", ""),
            "authors": authors[:12], "venue": source.get("display_name", ""),
            "venue_type": source.get("type", ""), "citations": item.get("cited_by_count", 0),
            "open_access": (item.get("open_access") or {}).get("is_oa"),
            "abstract": _abstract_from_inverted_index(item.get("abstract_inverted_index")),
        })
    return papers


def _crossref(query: str, limit: int) -> list[dict]:
    params = urllib.parse.urlencode({"query.bibliographic": query, "rows": limit,
                                     "select": "DOI,title,author,published,container-title,type,URL,publisher,is-referenced-by-count,abstract,score"})
    payload, _, _ = _request("https://api.crossref.org/works?" + params,
                             headers={"Accept": "application/json", "User-Agent": "LayaResearch/2.0 (mailto:research@example.org)"})
    items = json.loads(payload).get("message", {}).get("items", [])
    papers = []
    for item in items:
        title = (item.get("title") or [""])[0]
        date_parts = (item.get("published") or item.get("published-print") or {}).get("date-parts", [[]])[0]
        doi = item.get("DOI", "")
        authors = [" ".join(part for part in (a.get("given"), a.get("family")) if part)
                   for a in item.get("author", [])]
        papers.append({
            "id": doi or item.get("URL", ""), "provider": "Crossref", "title": title,
            "url": item.get("URL") or (f"https://doi.org/{doi}" if doi else ""),
            "doi": doi, "year": date_parts[0] if date_parts else None, "type": item.get("type", ""),
            "authors": authors[:12], "venue": (item.get("container-title") or [""])[0],
            "venue_type": "", "citations": item.get("is-referenced-by-count", 0),
            "open_access": None, "abstract": item.get("abstract", ""),
            "metadata_score": item.get("score"), "publisher": item.get("publisher", ""),
        })
    return papers


def search_academic(query: str, *, provider: str = "both", limit: int = 10) -> list[dict]:
    """Query OpenAlex/Crossref; merge duplicated DOI records and preserve metadata."""
    if provider not in {"openalex", "crossref", "both", "none"}:
        raise ValueError(f"Academic provider không hỗ trợ: {provider}")
    if limit < 1 or limit > 30:
        raise ValueError("Số bài báo phải từ 1 đến 30")
    records: list[dict] = []
    errors = []
    providers = ["openalex", "crossref"] if provider == "both" else ([provider] if provider != "none" else [])
    for service in providers:
        try:
            records.extend(_openalex(query, limit) if service == "openalex" else _crossref(query, limit))
        except Exception as exc:
            errors.append(f"{service}: {type(exc).__name__}: {exc}")
    merged: dict[str, dict] = {}
    for item in records:
        key = (item.get("doi") or item.get("title", "")).lower().strip()
        if not key:
            continue
        if key not in merged:
            merged[key] = item
            continue
        current = merged[key]
        for field in ("abstract", "venue", "authors", "year", "publisher", "type", "url"):
            if not current.get(field) and item.get(field):
                current[field] = item[field]
        current["citations"] = max(current.get("citations") or 0, item.get("citations") or 0)
        current["providers"] = sorted(set(current.get("providers", [current["provider"]]) + [item["provider"]]))
    output = list(merged.values())
    for paper in output:
        paper.setdefault("providers", [paper["provider"]])
    output.sort(key=lambda p: (bool(p.get("abstract")), p.get("citations", 0)), reverse=True)
    if not output and errors:
        raise RuntimeError("Không lấy được metadata học thuật: " + "; ".join(errors))
    return output[:limit]
