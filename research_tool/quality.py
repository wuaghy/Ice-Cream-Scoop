"""Transparent source reliability signals; a heuristic, never a truth score."""

from __future__ import annotations

from urllib.parse import urlsplit


def evaluate_source(source: dict) -> dict:
    url = source.get("final_url") or source.get("url") or ""
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    points: list[dict[str, str | int]] = []

    def add(label: str, value: int, reason: str) -> None:
        points.append({"signal": label, "points": value, "reason": reason})

    if parsed.scheme == "https":
        add("HTTPS", 5, "Kết nối được mã hóa; không chứng minh nội dung đúng.")
    if source.get("paper") or source.get("source") == "Academic metadata":
        paper = source.get("paper") or {}
        if paper.get("doi"):
            add("DOI", 20, "Có định danh DOI có thể truy nguyên.")
        if paper.get("venue"):
            add("Publication venue", 15, "Metadata nêu tên tạp chí/hội nghị; chưa xác minh peer review.")
        if paper.get("authors"):
            add("Authorship metadata", 5, "Có metadata tác giả.")
        if paper.get("year"):
            add("Publication year", 5, "Có metadata năm xuất bản.")
        if paper.get("citations", 0) >= 100:
            add("Citation count", 5, "Có ít nhất 100 lượt trích dẫn theo metadata; không phải thước đo chất lượng độc lập.")
    if host.endswith(".gov") or ".gov." in host:
        add("Government domain", 20, "Miền cơ quan chính phủ; cần kiểm tra tác giả và phương pháp.")
    if host.endswith(".edu") or ".edu." in host or host.endswith(".ac.uk"):
        add("Academic domain", 15, "Miền cơ sở giáo dục; trang cá nhân vẫn có thể ở miền này.")
    if any(host == domain or host.endswith("." + domain) for domain in ("pubmed.ncbi.nlm.nih.gov", "pmc.ncbi.nlm.nih.gov", "who.int", "oecd.org", "worldbank.org", "nature.com", "science.org", "thelancet.com", "bmj.com")):
        add("Recognized scholarly/institutional host", 20, "Nguồn thuộc kho học thuật hoặc tổ chức được biết đến; uy tín cần đánh giá theo từng bài.")
    if source.get("status") and 200 <= source["status"] < 300:
        add("Live page", 5, "Trang phản hồi HTTP thành công tại thời điểm crawl.")
    score = min(100, sum(int(point["points"]) for point in points))
    tier = "strong signals" if score >= 60 else "some signals" if score >= 35 else "limited signals"
    return {"score": score, "tier": tier, "signals": points,
            "caveat": "Điểm là tín hiệu truy nguyên, không phải xác minh peer review, phương pháp hay tính đúng đắn của kết luận."}
