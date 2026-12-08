"""Run evidence-first web research from a question and/or seed URLs."""

from __future__ import annotations

import argparse
import getpass
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from rich.console import Console

from research_tool.academic import search_academic
from research_tool.quality import evaluate_source
from research_tool.report import render_report
from research_tool.web import (fetch_sources, grounded_fallback, related_same_host_links,
                                search_bing, search_tavily, synthesize, validate_public_url)

console = Console()
ROOT = Path(__file__).resolve().parent.parent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Nghiên cứu web dựa trên nguồn thật, lưu dữ liệu và citation.")
    parser.add_argument("question", nargs="*", help="Câu hỏi/chủ đề nghiên cứu; có thể nhập URL làm seed")
    parser.add_argument("--url", action="append", default=[], help="URL seed; dùng nhiều lần nếu cần")
    parser.add_argument("--search", choices=["bing", "tavily", "none"], default="bing", help="Nguồn tìm kiếm web (mặc định Bing RSS)")
    parser.add_argument("--academic", choices=["openalex", "crossref", "both", "none"], default="both",
                        help="Tìm bài báo học thuật qua OpenAlex/Crossref (mặc định cả hai)")
    parser.add_argument("--llm", action="store_true", help="Dùng LLM OpenAI-compatible để tổng hợp có dẫn nguồn")
    parser.add_argument("--base-url", default="https://api.openai.com/v1", help="Base URL OpenAI-compatible")
    parser.add_argument("--model", default="gpt-4o-mini", help="Tên model cho API tương thích OpenAI")
    parser.add_argument("--max-sources", type=int, default=8, help="Số trang tối đa tải (1-20, mặc định 8)")
    parser.add_argument("--max-papers", type=int, default=10, help="Số bài báo học thuật tối đa (1-30, mặc định 10)")
    parser.add_argument("--output-dir", default="research_runs", help="Thư mục lưu reports và nguồn thô")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    text = " ".join(args.question).strip()
    seeds = list(args.url)
    if text.startswith(("http://", "https://")):
        seeds.append(text)
        text = ""
    if not text and not seeds:
        console.print("Nhập câu hỏi hoặc URL cần nghiên cứu:")
        text = input("> ").strip()
        if text.startswith(("http://", "https://")):
            seeds.append(text)
            text = ""
    if args.max_sources < 1 or args.max_sources > 20 or args.max_papers < 1 or args.max_papers > 30:
        console.print("[red]--max-sources phải 1–20 và --max-papers phải 1–30[/red]")
        return 2
    if not text and not seeds:
        console.print("[red]Cần có câu hỏi hoặc URL.[/red]")
        return 2
    question = text or "Tóm tắt nội dung, dữ kiện và điểm cần xác minh của các trang được cung cấp."

    try:
        user_items = []
        for url in seeds:
            clean = validate_public_url(url)
            user_items.append({"title": "User-provided URL", "url": clean, "snippet": "", "source": "User URL"})

        web_items = []
        if args.search != "none" and text:
            console.print(f"[cyan]Đang tìm nguồn web cho:[/cyan] {question}")
            if args.search == "tavily":
                search_key = getpass.getpass("Tavily API key (không lưu): ")
                search_items = search_tavily(question, search_key, args.max_sources)
            else:
                search_items = search_bing(question, args.max_sources)
            web_items.extend(search_items)

        papers = []
        academic_items = []
        if args.academic != "none" and text:
            console.print("[cyan]Đang tìm bài báo học thuật qua metadata Crossref/OpenAlex...[/cyan]")
            papers = search_academic(question, provider=args.academic, limit=args.max_papers)
            academic_items.extend({"title": p.get("title", ""), "url": p.get("url", ""), "snippet": p.get("abstract", ""),
                                   "source": "Academic metadata", "paper_id": p.get("id"), "paper": p}
                                  for p in papers if p.get("url"))

        # Order crawls by research value: user seeds, scholarly records, then broad web results.
        seed_items = user_items + academic_items + web_items

        if not seed_items:
            raise RuntimeError("Không tìm thấy nguồn. Thử --search tavily hoặc cung cấp --url.")
        console.print(f"[cyan]Đang tải tối đa {args.max_sources} trang web và {len(academic_items)} trang bài báo...[/cyan]")
        source_limit = args.max_sources + (len(papers) if papers else 0)
        sources = fetch_sources(seed_items, source_limit)
        if len(sources) < args.max_sources:
            related = related_same_host_links(sources, question, source_limit - len(sources))
            if related:
                sources.extend(fetch_sources(related, source_limit - len(sources)))
                for index, source in enumerate(sources, 1):
                    source["id"] = f"S{index}"
        for source in sources:
            source["trust"] = evaluate_source(source)
        successful = sum(bool(source.get("text")) for source in sources)
        console.print(f"Đã tải nội dung từ {successful}/{len(sources)} nguồn.")

        if args.llm:
            llm_key = getpass.getpass("LLM API key (không lưu): ")
            draft = synthesize(question, sources, base_url=args.base_url, api_key=llm_key, model=args.model)
        else:
            draft = grounded_fallback(question, sources)
        report = render_report(question, draft, sources, papers)

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = re.sub(r"[^\w-]+", "_", question[:48], flags=re.UNICODE).strip("_") or "url_research"
        output = Path(args.output_dir)
        if not output.is_absolute():
            output = ROOT / output
        run_dir = output / f"{stamp}_{safe_name}"
        run_dir.mkdir(parents=True, exist_ok=False)
        (run_dir / "report.md").write_text(report, encoding="utf-8")
        (run_dir / "sources.json").write_text(json.dumps({"question": question, "sources": sources, "papers": papers}, ensure_ascii=False, indent=2), encoding="utf-8")
        console.print(f"[bold green]Xong. Báo cáo: {run_dir / 'report.md'}[/bold green]")
        console.print(f"Nguồn thô: {run_dir / 'sources.json'}")
        return 0
    except (KeyboardInterrupt, EOFError):
        console.print("\nĐã hủy.")
        return 130
    except Exception as exc:
        console.print(f"[bold red]Lỗi nghiên cứu:[/bold red] {type(exc).__name__}: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
