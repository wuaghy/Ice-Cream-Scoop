import argparse
import asyncio
import os
import sys

# Đảm bảo mã hóa UTF-8 trên Windows Console
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from pathlib import Path
from rich.console import Console

from src.crawler import LayaWebScraper
from src import config

console = Console()

def parse_args():
    parser = argparse.ArgumentParser(
        description="Laya Web Scraper - Công cụ cào dữ liệu web tích hợp AI System 1 Decision Model"
    )
    parser.add_argument(
        "urls",
        nargs="*",
        default=["https://crawlee.dev"],
        help="Danh sách URL bắt đầu cào dữ liệu (mặc định: https://crawlee.dev)"
    )
    parser.add_argument(
        "--max-requests",
        "-m",
        type=int,
        default=config.MAX_REQUESTS,
        help=f"Số lượng trang tối đa cần cào (mặc định: {config.MAX_REQUESTS})"
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default="results.csv",
        help="Đường dẫn file kết quả xuất ra (vd: results.csv hoặc results.json)"
    )
    parser.add_argument(
        "--headful",
        action="store_true",
        help="Mở cửa sổ trình duyệt trực quan (bỏ chế độ headless)"
    )
    parser.add_argument(
        "--no-ai",
        action="store_true",
        help="Chỉ cào web thuần túy, không kích hoạt Laya AI decision engine"
    )
    parser.add_argument(
        "--browser",
        choices=["chromium", "firefox", "webkit"],
        default=config.BROWSER_TYPE,
        help="Loại trình duyệt Playwright sử dụng (mặc định: chromium)"
    )
    parser.add_argument(
        "--preset",
        choices=["default", "devops-cert", "freelance-it"],
        default="default",
        help="Bộ câu hỏi AI: 'default' (phân loại chung), 'devops-cert' (khoá học/chứng chỉ DevOps) "
             "hoặc 'freelance-it' (nền tảng freelance cho người mới: phí, rút tiền, rào cản)"
    )
    parser.add_argument(
        "--storage-dir",
        type=str,
        default=None,
        help="Thư mục storage riêng cho lượt cào này (bắt buộc nếu muốn chạy nhiều lượt song song, "
             "vì Crawlee xoá storage/ khi khởi động)"
    )
    return parser.parse_args()

async def async_main():
    args = parse_args()

    console.rule("[bold cyan]Laya Web Scraper Tool[/bold cyan]")
    console.print(f"[bold]URLs khởi điểm:[/bold] {args.urls}")
    console.print(f"[bold]Giới hạn trang:[/bold] {args.max_requests}")
    console.print(f"[bold]Chế độ hiển thị:[/bold] {'Headful (Có cửa sổ)' if args.headful else 'Headless (Chạy ẩn)'}")
    console.print(f"[bold]Sử dụng Laya AI:[/bold] {not args.no_ai}")
    console.print(f"[bold]Bộ câu hỏi:[/bold] {args.preset}")
    console.print(f"[bold]File xuất:[/bold] {args.output}\n")

    scraper = LayaWebScraper(
        start_urls=args.urls,
        max_requests=args.max_requests,
        headless=not args.headful,
        browser_type=args.browser,
        use_laya=not args.no_ai,
        preset=args.preset,
        storage_dir=args.storage_dir,
    )

    await scraper.run(export_path=args.output)

def main():
    try:
        asyncio.run(async_main())
    except KeyboardInterrupt:
        console.print("\n[bold red]🛑 Đã dừng tiến trình theo yêu cầu người dùng.[/bold red]")
        sys.exit(0)

if __name__ == "__main__":
    main()
