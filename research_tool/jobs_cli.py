"""Command line interface for crawl job creation and inspection."""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from pathlib import Path

from rich.console import Console

from research_tool.application import CrawlJobRunner, CrawlRequest, load_job

console = Console()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Tạo và quản lý crawl job có trạng thái/artifacts riêng.")
    parser.add_argument("--output-root", default="crawl_jobs", help="Thư mục lưu các job")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Tạo và chạy job đồng bộ")
    run.add_argument("query", nargs="*", help="Chủ đề nghiên cứu")
    run.add_argument("--url", action="append", default=[], help="URL seed; dùng lặp lại được")
    run.add_argument("--mode", choices=["research", "playwright"], default="research")
    run.add_argument("--search", choices=["bing", "tavily", "none"], default="bing")
    run.add_argument("--academic", choices=["openalex", "crossref", "both", "none"], default="both")
    run.add_argument("--max-pages", type=int, default=8)
    run.add_argument("--max-papers", type=int, default=10)
    run.add_argument("--concurrency", type=int, default=4)
    run.add_argument("--timeout", type=int, default=25)
    run.add_argument("--max-pages-per-host", type=int, default=4)
    run.add_argument("--allowed-host", action="append", default=[], help="Allowlist host; có thể dùng lặp lại")
    run.add_argument("--no-expand", action="store_true", help="Không tìm thêm link cùng host từ URL seed")
    run.add_argument("--preset", choices=["default", "devops-cert", "freelance-it"], default="default")
    run.add_argument("--use-laya", action="store_true")
    run.add_argument("--headful", action="store_true")
    run.add_argument("--browser", choices=["chromium", "firefox", "webkit"], default="chromium")
    run.add_argument("--llm", action="store_true", help="Tổng hợp qua API OpenAI-compatible")
    run.add_argument("--base-url", default="https://api.openai.com/v1")
    run.add_argument("--model", default="gpt-4o-mini")

    status = sub.add_parser("status", help="Đọc trạng thái job")
    status.add_argument("job_id")
    cancel = sub.add_parser("cancel", help="Gửi yêu cầu hủy job đang chạy")
    cancel.add_argument("job_id")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output_root = Path(args.output_root)
    if not output_root.is_absolute():
        output_root = Path(__file__).resolve().parent.parent / output_root
    runner = CrawlJobRunner(output_root)
    try:
        if args.command == "status":
            console.print_json(json.dumps(load_job(args.job_id, output_root), ensure_ascii=False))
            return 0
        if args.command == "cancel":
            if not runner.cancel(args.job_id):
                console.print("[red]Không tìm thấy job.[/red]")
                return 1
            console.print(f"Yêu cầu hủy đã ghi cho job {args.job_id}.")
            return 0

        query = " ".join(args.query).strip()
        if query.startswith(("http://", "https://")):
            args.url.append(query)
            query = ""
        request = CrawlRequest(
            query=query, urls=tuple(args.url), mode=args.mode, search=args.search, academic=args.academic,
            max_pages=args.max_pages, max_papers=args.max_papers, max_concurrency=args.concurrency,
            timeout_seconds=args.timeout, max_pages_per_host=args.max_pages_per_host, preset=args.preset,
            use_laya=args.use_laya, headless=not args.headful, browser=args.browser,
            allowed_hosts=tuple(args.allowed_host), expand_same_host=not args.no_expand,
            use_llm=args.llm, base_url=args.base_url, model=args.model,
        )
        tavily_key = getpass.getpass("Tavily API key (không lưu): ") if args.search == "tavily" else None
        llm_key = getpass.getpass("LLM API key (không lưu): ") if args.llm else None
        result = runner.run(request, tavily_api_key=tavily_key, llm_api_key=llm_key,
                            progress=lambda state: console.print(
                                f"job={state['job_id']} [{state['status']}] {state.get('page_count', 0)} trang"))
        console.print_json(json.dumps(result.__dict__, ensure_ascii=False))
        return 0 if result.status == "succeeded" else (130 if result.status == "cancelled" else 1)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        console.print(f"[red]{type(exc).__name__}: {exc}[/red]")
        return 2
    except (KeyboardInterrupt, EOFError):
        console.print("\nĐã hủy từ terminal.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
