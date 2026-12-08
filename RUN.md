# Hướng dẫn chạy local

Repository GitHub chứa mã nguồn và tài liệu. Dữ liệu và báo cáo được tạo local
khi chạy tool, không nằm trong repository.

## Cài đặt

Sử dụng Python 3.12. Nếu đã có bản mã nguồn local, chạy các lệnh cài đặt trong
thư mục đó. Với máy mới, clone trước:

```powershell
git clone https://github.com/wuaghy/Ice-Cream-Scoop.git
cd Ice-Cream-Scoop
```

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m playwright install chromium
```

Không commit `.env`, key/token, cookie, `.venv`, dữ liệu crawl hoặc báo cáo sinh ra.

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
