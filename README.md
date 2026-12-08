# Laya Research Toolkit

Tool nghiên cứu web và metadata học thuật, hỗ trợ crawl từ URL hoặc tìm nguồn theo từ khóa. Repository chứa mã nguồn, đặc tả và hướng dẫn chạy. Dữ liệu crawl, báo cáo sinh ra và thông tin xác thực được giữ trên máy chạy.

---

## Nội dung tài liệu

- [Đặc tả bot crawl web](docs/specs/web-crawl-bot.md) — phạm vi, user stories, application seam, giới hạn và quyết định kiểm thử.
- [Hướng dẫn chạy](RUN.md) — cài đặt môi trường local, chạy research job, chạy Playwright crawler và quy tắc bảo vệ dữ liệu.

---

## Nguyên tắc đưa tài liệu lên GitHub

- Chỉ theo dõi mã nguồn của tool, launcher, dependency và tài liệu hướng dẫn/đặc tả.
- Không commit dữ liệu đã chạy, báo cáo sinh ra, `.env`, key/token, cookie hoặc môi trường ảo.
- `.gitignore` sử dụng danh sách file được phép theo dõi để tránh thêm nhầm file local khi dùng `git add .`.

## Mã nguồn

- `research_tool/`: tìm kiếm Bing/Tavily, metadata OpenAlex/Crossref, crawl HTTP, job runner, CSV/JSON và báo cáo có citation.
- `src/`: crawler Crawlee/Playwright và preset trích xuất DevOps/freelance.
- `research_cli.py`: launcher nghiên cứu tương thích; `main.py` và `run.bat`: launcher crawler.

Xem [RUN.md](RUN.md) để cài đặt và chạy. Điểm nguồn là heuristic có giải thích, không xác nhận peer review hoặc tính đúng của kết luận.

