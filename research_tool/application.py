"""Application seam for bounded, auditable web crawl jobs."""

from __future__ import annotations

import csv
import json
import re
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from research_tool.quality import evaluate_source
from research_tool.report import render_report
from research_tool.web import (fetch_sources, grounded_fallback, related_same_host_links,
                               search_bing, search_tavily, synthesize, validate_public_url)

ROOT = Path(__file__).resolve().parent.parent
_SAFE_PRESETS = {"default", "devops-cert", "freelance-it"}
_SAFE_SEARCH = {"bing", "tavily", "none"}
_SAFE_ACADEMIC = {"openalex", "crossref", "both", "none"}


@dataclass(frozen=True)
class CrawlRequest:
    """Serializable inputs for one user initiated crawl/research job."""

    query: str = ""
    urls: tuple[str, ...] = ()
    mode: str = "research"  # research | playwright
    search: str = "bing"
    academic: str = "both"
    max_pages: int = 8
    max_papers: int = 10
    max_concurrency: int = 4
    timeout_seconds: int = 25
    max_pages_per_host: int = 4
    preset: str = "default"
    use_laya: bool = False
    headless: bool = True
    browser: str = "chromium"
    allowed_hosts: tuple[str, ...] = ()
    expand_same_host: bool = True
    use_llm: bool = False
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"

    def validate(self) -> None:
        if self.mode not in {"research", "playwright"}:
            raise ValueError("mode phải là 'research' hoặc 'playwright'.")
        if self.search not in _SAFE_SEARCH or self.academic not in _SAFE_ACADEMIC:
            raise ValueError("search hoặc academic provider không hợp lệ.")
        if self.preset not in _SAFE_PRESETS:
            raise ValueError(f"Preset không hỗ trợ: {self.preset}")
        if not (1 <= self.max_pages <= 100):
            raise ValueError("max_pages phải nằm trong khoảng 1–100.")
        if not (1 <= self.max_papers <= 30):
            raise ValueError("max_papers phải nằm trong khoảng 1–30.")
        if not (1 <= self.max_concurrency <= 10):
            raise ValueError("max_concurrency phải nằm trong khoảng 1–10.")
        if not (1 <= self.timeout_seconds <= 120):
            raise ValueError("timeout_seconds phải nằm trong khoảng 1–120.")
        if not (1 <= self.max_pages_per_host <= 20):
            raise ValueError("max_pages_per_host phải nằm trong khoảng 1–20.")
        if len(self.query) > 2000 or len(self.urls) > 100:
            raise ValueError("Query hoặc số URL vượt giới hạn.")
        if not self.query.strip() and not self.urls:
            raise ValueError("Cần có query hoặc ít nhất một URL.")
        if self.use_llm and not self.query.strip():
            raise ValueError("Tổng hợp LLM cần query nghiên cứu.")
        for url in self.urls:
            validate_public_url(url)
        for host in self.allowed_hosts:
            if not host.strip() or "/" in host or ":" in host:
                raise ValueError(f"Host allowlist không hợp lệ: {host}")


@dataclass
class JobResult:
    job_id: str
    status: str
    job_dir: str
    artifacts: dict[str, str] = field(default_factory=dict)
    page_count: int = 0
    successful_pages: int = 0
    error: str = ""


class CrawlJobRunner:
    """Run jobs synchronously; adapters can run this in a worker thread."""

    def __init__(self, output_root: str | Path | None = None):
        self.output_root = Path(output_root) if output_root else ROOT / "crawl_jobs"
        self._cancelled: set[str] = set()
        self._lock = threading.Lock()

    def cancel(self, job_id: str) -> bool:
        """Request cancellation. Completed page results remain in the job."""
        job_dir = self._job_dir(job_id)
        if not job_dir.exists():
            return False
        try:
            current = json.loads((job_dir / "job.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        if current.get("status") not in {"queued", "running"}:
            return False
        with self._lock:
            self._cancelled.add(job_id)
        (job_dir / "cancel.request").write_text("cancel\n", encoding="utf-8")
        return True

    def _is_cancelled(self, job_id: str) -> bool:
        with self._lock:
            return job_id in self._cancelled or (self._job_dir(job_id) / "cancel.request").exists()

    def _job_dir(self, job_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}", job_id):
            raise ValueError("job_id không hợp lệ.")
        return self.output_root / job_id

    @staticmethod
    def _write_json(path: Path, value: Any) -> None:
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)

    def _set_status(self, job_dir: Path, state: dict[str, Any], status: str, **extra: Any) -> None:
        state.update(status=status, updated_at=datetime.now(timezone.utc).isoformat(), **extra)
        self._write_json(job_dir / "job.json", state)

    def run(
        self,
        request: CrawlRequest,
        *,
        job_id: str | None = None,
        tavily_api_key: str | None = None,
        llm_api_key: str | None = None,
        progress: Callable[[dict[str, Any]], None] | None = None,
    ) -> JobResult:
        request.validate()
        job_id = job_id or uuid.uuid4().hex
        job_dir = self._job_dir(job_id)
        job_dir.mkdir(parents=True, exist_ok=False)
        state = {"job_id": job_id, "status": "queued", "created_at": datetime.now(timezone.utc).isoformat(),
                 "updated_at": datetime.now(timezone.utc).isoformat(), "request": asdict(request),
                 "page_count": 0, "successful_pages": 0, "error": ""}
        self._write_json(job_dir / "job.json", state)
        callback = progress or (lambda _state: None)
        callback(dict(state))
        try:
            self._set_status(job_dir, state, "running", started_at=datetime.now(timezone.utc).isoformat())
            callback(dict(state))
            if request.mode == "playwright":
                sources, papers, draft = self._run_playwright(request, job_dir)
            else:
                sources, papers, draft = self._run_research(
                    request, job_id, tavily_api_key=tavily_api_key, llm_api_key=llm_api_key,
                    progress=lambda pages: self._progress(job_dir, state, pages, callback),
                )

            cancelled = self._is_cancelled(job_id) or (job_dir / "cancel.request").exists()
            if request.mode == "playwright":
                report = self._render_crawl_report(request, sources, cancelled)
            else:
                report = render_report(request.query or "Tóm tắt các URL được cung cấp", draft, sources, papers)
                if cancelled:
                    report = "> Job đã được hủy theo yêu cầu; kết quả dưới đây gồm các trang đã hoàn tất.\n\n" + report

            records_path = job_dir / "records.json"
            report_path = job_dir / "report.md"
            self._write_json(records_path, {"job_id": job_id, "request": asdict(request),
                                            "sources": sources, "papers": papers})
            report_path.write_text(report, encoding="utf-8")
            csv_path = job_dir / "records.csv"
            self._write_csv(csv_path, sources)
            successful = sum(bool(item.get("text") or item.get("content_snippet")) for item in sources)
            status = "cancelled" if cancelled else ("succeeded" if sources else "failed")
            if status == "failed" and not state.get("error"):
                state["error"] = "Không thu thập được trang nào."
            self._set_status(job_dir, state, status, finished_at=datetime.now(timezone.utc).isoformat(),
                             page_count=len(sources), successful_pages=successful)
            (job_dir / "cancel.request").unlink(missing_ok=True)
            callback(dict(state))
            return JobResult(job_id, status, str(job_dir),
                             {"report": str(report_path), "records_json": str(records_path),
                              "records_csv": str(csv_path), "state": str(job_dir / "job.json")},
                             len(sources), successful, state.get("error", ""))
        except Exception as exc:
            self._set_status(job_dir, state, "failed", finished_at=datetime.now(timezone.utc).isoformat(),
                             error=f"{type(exc).__name__}: {exc}")
            callback(dict(state))
            return JobResult(job_id, "failed", str(job_dir), {"state": str(job_dir / "job.json")},
                             state.get("page_count", 0), state.get("successful_pages", 0), state["error"])
        finally:
            with self._lock:
                self._cancelled.discard(job_id)

    def _progress(self, job_dir: Path, state: dict[str, Any], pages: list[dict[str, Any]], callback) -> None:
        successful = sum(bool(item.get("text")) for item in pages)
        self._set_status(job_dir, state, "running", page_count=len(pages), successful_pages=successful)
        callback(dict(state))

    def _allowed(self, item: dict[str, Any], request: CrawlRequest) -> bool:
        from urllib.parse import urlsplit
        hostname = (urlsplit(item.get("url", "")).hostname or "").lower()
        if request.allowed_hosts and not any(hostname == allowed.lower() or hostname.endswith("." + allowed.lower())
                                              for allowed in request.allowed_hosts):
            return False
        try:
            item["url"] = validate_public_url(item["url"])
            return True
        except (KeyError, ValueError):
            return False

    def _run_research(self, request: CrawlRequest, job_id: str, *, tavily_api_key: str | None,
                      llm_api_key: str | None, progress) -> tuple[list[dict], list[dict], str]:
        from research_tool.academic import search_academic

        user_items = [{"title": "User-provided URL", "url": url, "snippet": "", "source": "User URL"}
                      for url in request.urls]
        web_items: list[dict] = []
        if request.search != "none" and request.query.strip():
            if request.search == "tavily":
                if not tavily_api_key:
                    raise ValueError("Tavily được chọn nhưng API key chưa được cung cấp.")
                web_items = search_tavily(request.query, tavily_api_key, request.max_pages)
            else:
                web_items = search_bing(request.query, request.max_pages)
        papers = search_academic(request.query, provider=request.academic, limit=request.max_papers) \
            if request.academic != "none" and request.query.strip() else []
        academic_items = [{"title": paper.get("title", ""), "url": paper.get("url", ""),
                           "snippet": paper.get("abstract", ""), "source": "Academic metadata", "paper": paper}
                          for paper in papers if paper.get("url")]
        items = [item for item in user_items + academic_items + web_items if self._allowed(item, request)]
        # Search results are candidates. An explicit allowlist, when present,
        # applies to them too and cannot be bypassed by redirects.
        page_limit = request.max_pages + min(len(academic_items), request.max_papers)
        sources = fetch_sources(items, page_limit, max_workers=request.max_concurrency,
                                timeout=request.timeout_seconds, cancel_check=lambda: self._is_cancelled(job_id),
                                on_result=progress)
        for source in sources:
            if source.get("final_url"):
                try:
                    validate_public_url(source["final_url"])
                    if request.allowed_hosts and not self._host_allowed(source["final_url"], request.allowed_hosts):
                        raise ValueError("redirect vượt allowlist host của job")
                except ValueError as exc:
                    source["text"] = ""
                    source["error"] = f"Redirect rejected: {exc}"
                    source["status"] = None
            source["accessed_at"] = datetime.now(timezone.utc).isoformat()
            source["trust"] = evaluate_source(source)
        progress(sources)
        if request.expand_same_host and len(sources) < request.max_pages and not self._is_cancelled(job_id):
            related = related_same_host_links(sources, request.query, request.max_pages - len(sources))
            related = [item for item in related if self._allowed(item, request)]
            if related:
                more = fetch_sources(related, request.max_pages - len(sources),
                                     max_workers=request.max_concurrency, timeout=request.timeout_seconds,
                                     cancel_check=lambda: self._is_cancelled(job_id),
                                     on_result=lambda partial: progress(sources + partial))
                existing = {item.get("final_url") or item.get("url") for item in sources}
                sources.extend(item for item in more if (item.get("final_url") or item.get("url")) not in existing)
                for index, source in enumerate(sources, 1):
                    source["id"] = f"S{index}"
                    source.setdefault("accessed_at", datetime.now(timezone.utc).isoformat())
                    source["trust"] = evaluate_source(source)
                progress(sources)
        if request.use_llm:
            if not llm_api_key:
                raise ValueError("LLM đã bật nhưng API key chưa được cung cấp.")
            draft = synthesize(request.query, sources, base_url=request.base_url,
                               api_key=llm_api_key, model=request.model)
        else:
            draft = grounded_fallback(request.query, sources)
        return sources, papers, draft

    def _run_playwright(self, request: CrawlRequest, job_dir: Path) -> tuple[list[dict], list[dict], str]:
        from src.crawler import LayaWebScraper

        seeds = [validate_public_url(url) for url in request.urls]
        if request.allowed_hosts:
            seeds = [url for url in seeds if self._host_allowed(url, request.allowed_hosts)]
        if not seeds:
            raise ValueError("Không còn URL seed sau khi áp dụng allowlist.")
        storage_dir = job_dir / "crawlee_storage"
        output_path = job_dir / "crawlee_records.json"
        scraper = LayaWebScraper(start_urls=seeds, max_requests=request.max_pages,
                                 headless=request.headless, browser_type=request.browser,
                                 max_concurrency=request.max_concurrency, use_laya=request.use_laya,
                                 output_format="json", preset=request.preset, storage_dir=str(storage_dir),
                                 max_pages_per_host=request.max_pages_per_host,
                                 allowed_hosts=list(request.allowed_hosts),
                                 cancel_check=lambda: self._is_cancelled(job_dir.name))

        import asyncio
        asyncio.run(scraper.run(export_path=str(output_path)))
        try:
            rows = json.loads(output_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            rows = []
        sources = []
        for index, row in enumerate(rows, 1):
            url = row.get("url", "")
            if request.allowed_hosts and not self._host_allowed(url, request.allowed_hosts):
                continue
            sources.append({"id": f"S{index}", "url": url, "final_url": url, "title": row.get("title", ""),
                            "text": row.get("content_snippet", ""), "text_length": row.get("text_length", 0),
                            "status": None, "error": row.get("ai_error", ""),
                            "accessed_at": datetime.now(timezone.utc).isoformat(), "record": row})
        return sources, [], self._render_crawl_report(request, sources, False)

    @staticmethod
    def _host_allowed(url: str, allowed_hosts: tuple[str, ...]) -> bool:
        from urllib.parse import urlsplit
        hostname = (urlsplit(url).hostname or "").lower()
        return any(hostname == allowed.lower() or hostname.endswith("." + allowed.lower())
                   for allowed in allowed_hosts)

    @staticmethod
    def _write_csv(path: Path, sources: list[dict[str, Any]]) -> None:
        fields = ["id", "url", "final_url", "title", "source", "status", "accessed_at",
                  "content_source", "text_length", "error", "text"]
        rows = []
        for source in sources:
            row = {key: source.get(key, "") for key in fields}
            if source.get("record"):
                row.update(source["record"])
            rows.append(row)
        keys = list(dict.fromkeys(fields + [key for row in rows for key in row]))
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=keys, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

    @staticmethod
    def _render_crawl_report(request: CrawlRequest, sources: list[dict[str, Any]], cancelled: bool) -> str:
        lines = ["# Báo cáo crawl", "", f"**Query:** {request.query or '(không có)'}",
                 f"**Chế độ:** {request.mode}", f"**Trang ghi nhận:** {len(sources)}", ""]
        if cancelled:
            lines += ["Job đã được hủy theo yêu cầu; báo cáo gồm dữ liệu đã hoàn tất.", ""]
        for source in sources:
            lines.append(f"## [{source.get('id', '?')}] {source.get('title') or source.get('url', '')}")
            lines.append(f"- URL: {source.get('final_url') or source.get('url', '')}")
            lines.append(f"- HTTP: {source.get('status') or 'không được crawler báo cáo'}")
            lines.append(f"- Thời điểm truy cập: {source.get('accessed_at', '')}")
            if source.get("error"):
                lines.append(f"- Lỗi: {source['error']}")
            if source.get("content_source") == "academic_metadata_abstract":
                lines.append("- Nội dung lấy từ abstract metadata, không phải toàn văn.")
            lines.append("")
        return "\n".join(lines)


def load_job(job_id: str, output_root: str | Path | None = None) -> dict[str, Any]:
    root = Path(output_root) if output_root else ROOT / "crawl_jobs"
    if not re.fullmatch(r"[0-9a-f]{32}", job_id):
        raise ValueError("job_id không hợp lệ.")
    path = root / job_id / "job.json"
    return json.loads(path.read_text(encoding="utf-8"))
