# Hướng dẫn chạy local

Repository GitHub chỉ chứa tài liệu. Muốn chạy tool, dùng bản mã nguồn local
đã được cài đặt trong thư mục dự án của máy.

## Cài đặt

```powershell
cd C:\2.Work\Tools\laya
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m playwright install chromium
```

Không đưa `.env`, `.venv`, API key, token, cookie, dữ liệu crawl hoặc báo cáo
sinh ra vào GitHub.

## Chạy research job

Tìm web và metadata học thuật bằng các nguồn công khai, không cần API key:

```powershell
.venv\Scripts\python.exe -m research_tool jobs run byzantine --max-pages 4 --max-papers 5
```

Chỉ dùng URL đã cung cấp:

```powershell
.venv\Scripts\python.exe -m research_tool jobs run `
  --url https://example.org `
  --search none --academic none --max-pages 1
```

Giới hạn host và không mở rộng link cùng host:

```powershell
.venv\Scripts\python.exe -m research_tool jobs run `
  --url https://example.org `
  --allowed-host example.org --no-expand --max-pages 5
```

Mỗi job tạo artifact local trong `crawl_jobs/<job_id>/`: `job.json`,
`records.json`, `records.csv` và `report.md`. Các file này chỉ phục vụ kiểm tra
local và không được commit.

## Xem hoặc hủy job

```powershell
.venv\Scripts\python.exe -m research_tool jobs status <job_id>
.venv\Scripts\python.exe -m research_tool jobs cancel <job_id>
```

## Chạy Playwright crawler

```powershell
.venv\Scripts\python.exe -m research_tool jobs run `
  --mode playwright `
  --url https://example.org `
  --max-pages 20 `
  --preset default
```

## API key tùy chọn

Tavily và API LLM chỉ được dùng khi cần. Tool nhập key ẩn trong terminal và
không ghi key vào file:

```powershell
.venv\Scripts\python.exe -m research_tool jobs run "chu de nghien cuu" --search tavily
.venv\Scripts\python.exe -m research_tool jobs run "chu de nghien cuu" --llm
```

Không đặt key trực tiếp vào lệnh shell, README, source code hoặc artifact.
