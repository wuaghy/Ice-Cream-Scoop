"""Markdown report assembly with source cards and transparent quality notes."""

from __future__ import annotations

import re


def render_report(question: str, draft: str, sources: list[dict], papers: list[dict]) -> str:
    out = ["# Báo cáo nghiên cứu khoa học", "", f"**Câu hỏi:** {question}", "",
           "## Tổng hợp có dẫn nguồn", "", draft.strip(), ""]
    if papers:
        out += ["## Bài báo và công trình học thuật liên quan", "",
                "Metadata được lấy trực tiếp từ Crossref/OpenAlex. Lượt trích dẫn chỉ phản ánh metadata của kho tại thời điểm tìm; không chứng minh chất lượng.", ""]
        for index, paper in enumerate(papers, 1):
            pid = f"P{index}"
            authors = ", ".join(paper.get("authors", [])[:4]) or "Tác giả chưa có trong metadata"
            if len(paper.get("authors", [])) > 4:
                authors += ", et al."
            title = paper.get("title") or "Chưa có tiêu đề trong metadata"
            url = paper.get("url") or ""
            out.append(f"- **[{pid}] {title}** — {authors}; {paper.get('year') or 'năm chưa rõ'}; {paper.get('venue') or 'venue chưa rõ'}. DOI: `{paper.get('doi') or 'không có'}`. Trích dẫn: {paper.get('citations', 0)}. [Mở bài]({url})" if url else f"- **[{pid}] {title}** — {authors}; metadata chưa có URL.")
        out.append("")
    out += ["## Đánh giá nguồn đã crawl", ""]
    if not sources:
        out += ["Chưa tải được nguồn nào.", ""]
    for source in sources:
        trust = source.get("trust") or {}
        out.append(f"- **[{source.get('id')}] {source.get('title') or source.get('url')}** — {trust.get('score', 0)}/100 ({trust.get('tier', 'unrated')}); HTTP {source.get('status') or 'lỗi/không rõ'}; {source.get('final_url') or source.get('url')}")
        if source.get("content_source") == "academic_metadata_abstract":
            out.append("  - Nội dung dùng cho tổng hợp: abstract từ metadata học thuật, không phải toàn văn tải từ trang đích.")
        if trust.get("signals"):
            out.append("  - Tín hiệu: " + "; ".join(f"{signal['signal']} (+{signal['points']})" for signal in trust["signals"]))
        if source.get("error"):
            out.append("  - Lỗi tải: " + source["error"])
    out += ["", "## Cách hiểu điểm nguồn", "",
            "Điểm chỉ tổng hợp tín hiệu có thể kiểm tra như DOI, metadata tác giả/venue, loại miền và trạng thái HTTP. Điểm cao không đồng nghĩa bài đã qua phản biện hoặc kết luận đúng; cần đọc phương pháp, cỡ mẫu, hạn chế và xung đột lợi ích.", "",
            "## Giới hạn", "",
            "Tìm kiếm web không bao phủ mọi cơ sở dữ liệu hoặc nội dung paywall. Abstract/metadata có thể thiếu; nguồn có thể bị sửa hoặc sai. Kiểm tra văn bản gốc và thời điểm truy cập trước khi trích dẫn trong bài khoa học.", ""]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))
