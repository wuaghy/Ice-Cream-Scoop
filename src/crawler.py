import asyncio
import os
import re
import sys

# Đảm bảo mã hóa UTF-8 trên Windows Console
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from typing import Optional, List, Dict, Any, Callable
from datetime import timedelta
from crawlee import ConcurrencySettings
from crawlee.crawlers import PlaywrightCrawler, PlaywrightCrawlingContext
from rich.console import Console

from . import config
from .schemas import (DEFAULT_SCRAPING_QUESTIONS, DEVOPS_CERT_QUESTIONS,
                      FREELANCE_IT_QUESTIONS)

console = Console()

# Đuôi file không phải nội dung khoá học — bỏ qua để không tốn request
_SKIP_EXT = re.compile(
    r"\.(pdf|zip|png|jpe?g|gif|svg|webp|ico|css|js|json|xml|rss|mp4|mp3|woff2?|ttf|exe|dmg)$",
    re.I,
)

# Đoạn đường dẫn mang tín hiệu "khoá học / chứng chỉ" — dùng để lọc liên kết
_COURSE_HINTS = re.compile(
    r"(certif|credential|badge|course|training|learning|learn|exam|path|"
    r"tutorial|labs?|module|curriculum|skills?-?boost|academy|bootcamp|"
    r"devops|kubernetes|docker|terraform|jenkins|ansible|ci-?cd|gitops|sre|"
    r"cloud|aws|azure|gcp|linux|cncf|git)",
    re.I,
)

# Đoạn đường dẫn gần như luôn là nhiễu
_NOISE = re.compile(
    r"(login|sign-?in|sign-?up|register|logout|cart|checkout|pricing|"
    r"privacy|terms|cookie|legal|contact|about-us|careers|sitemap|"
    r"search\?|/tag/|/author/|/category/|/page/\d+|#|mailto:|tel:|javascript:)",
    re.I,
)

# Với preset freelance-it: các mẫu đường dẫn là DANH BẠ vô hạn, không phải
# trang chính sách. peopleperhour.com/hire-freelancers/* sinh 2861 URL từ một
# seed và ăn hết quota (đo được: 90 request chỉ phủ 1 domain). Đây là loại
# trang "liệt kê người bán", nội dung không nói gì về phí/nhận người mới.
_DIRECTORY_NOISE = re.compile(
    r"(/hire-freelancers?/|/freelancers?/[^/]+$|/freelancer/[^/]+$|"
    r"/profile[s]?/|/u/|/@|/jobs?/[^/]+$|/projects?/[^/]+$|"
    r"/contest[s]?/|/blog/|/articles?/[^/]*\d{6,}|/questions?/|/forum/|"
    r"/talent[s]?/[^/]+$|/experts?/[^/]+$|/members?/[^/]+$|"
    r"/companies?/[^/]+$|/portfolios?/|/showcase/)",
    re.I,
)

# Tín hiệu "nền tảng freelance" — dùng cho preset freelance-it. Trang chính
# sách (fee, payment, payout, how-it-works) mang đúng thông tin cần đo, nên
# bộ hint này ưu tiên chính sách thay vì nội dung marketing.
_FREELANCE_HINTS = re.compile(
    r"(fee|fees|pricing|commission|charge|payment|payout|withdraw|"
    r"getting-paid|how-i-get-paid|earnings?|how-it-works|"
    r"become-a|become-an|sign-?up|join|get-started|register|apply|"
    r"worker|tasker|tester|rater|annotator|freelancer-guide|"
    r"support|help|faq|policy|terms-of-service|"
    r"levels?|badge|eligibility|requirements?|"
    r"docs|guidelines|handbook)",
    re.I,
)

# ---------------------------------------------------------------------------
# Trích xuất bằng chứng "miễn phí / mất phí" trực tiếp từ văn bản.
#
# Laya là mô hình System 1 và trên thực tế trả về xác suất ~0.50 cho hầu hết
# mọi trang (đo được: trang miễn phí 0.556 vs trang thu 300 USD 0.511 — chênh
# lệch quá nhỏ để dùng). Vì vậy quyết định free/paid ở đây dựa trên bằng chứng
# chữ nghĩa đếm được, còn Laya chỉ giữ vai trò lọc spam.
# ---------------------------------------------------------------------------
_FREE_STRONG = re.compile(
    r"(\bfree\s+(?:of\s+charge|to\s+(?:access|take|enroll|complete))\b|"
    r"\bat\s+no\s+cost\b|\bno\s+cost\b|\b100%\s+free\b|\bfree\s+(?:digital\s+)?"
    r"(?:badge|certificate|credential|certification)\b|\bcost[s]?\s+nothing\b|"
    r"\bfree\s+tier\b|\bcomplimentary\b)",
    re.I,
)
_PAID_STRONG = re.compile(
    r"(\b(?:USD|US\$|\$|€)\s?\d{2,4}\b|\bexam\s+(?:fee|cost|price)\b|"
    r"\bregistration\s+fee\b|\bmust\s+pay\b|\bpaid\s+(?:exam|course|subscription)\b|"
    r"\bsubscription\s+(?:required|only)\b|\bper\s+year\b|\bper\s+month\b)",
    re.I,
)

# ---------------------------------------------------------------------------
# Bằng chứng "nền tảng freelance" — những trường quyết định một người mới có
# kiếm được tiền thật hay không, và kiếm được bao nhiêu.
#
# Mọi trường ở đây đều đếm được từ văn bản trang, kèm câu trích để người đọc
# tự kiểm chứng. Không có trường nào lấy từ output của Laya vì Laya trả ~0.5
# cho hầu hết trang (xem preset devops-cert).
# ---------------------------------------------------------------------------
_FEE_PATTERNS = {
    # Phí nền tảng trả theo % doanh thu — % càng thấp càng tốt cho người mới.
    # Có HAI thứ tự xuất hiện trong thực tế: "a 10% service fee" và
    # "service fee of 10%". Chỉ bắt một chiều là bỏ sót phân nửa trang thật
    # (đã đo: câu "Freelancers pay a 10% service fee" của Upwork không khớp).
    "fee_pct": re.compile(
        # chiều 1: "fee/commission/... <số>%"
        r"(?:\b(?:fee|commission|service\s+fee|platform\s+fee|freelancer\s+fee|"
        r"we\s+(?:charge|take)|takes?|charges?)\D{0,40})"
        r"(\d{1,2}(?:\.\d)?)\s?%"
        r"|"
        # chiều 2: "<số>% <từ khoá phí>"
        r"(\d{1,2}(?:\.\d)?)\s?%\s*"
        r"(?:[\w-]+\s+){0,3}?"
        r"(?:fee|commission|cut|charge)\b",
        re.I,
    ),
    # Phí cố định / phí rút tiền
    "fee_fixed": re.compile(
        r"\$\s?(\d{1,3}(?:\.\d{1,2})?)\s*(?:per\s+(?:withdrawal|payout|transaction)|"
        r"withdrawal\s+fee|flat\s+fee)",
        re.I,
    ),
    # Có kết nối (Connects) / credit phải mua mới bid được.
    # PHẢI đòi ngữ cảnh mua/bán/tiêu: từ "connects" xuất hiện như ĐỘNG TỪ ở gần
    # như mọi trang ("Freelancer connects employers with freelancers"), nên nếu
    # chỉ khớp chữ "connects" thì 16/76 trang bị gắn cờ sai (đã đo).
    "pay_to_bid": re.compile(
        r"(\bConnects\b[^.]{0,80}\b(?:cost|buy|purchase|spend|need|use|per\s+proposal)\b|"
        r"\b(?:buy|purchase|spend|need|using)\b[^.]{0,60}\bConnects\b|"
        r"\bUpwork\s+Connects\b|"
        r"\bproposal\s+credits?\b|\bbid\s+credits?\b|"
        r"\b(?:bidding|apply(?:ing)?|proposals?)\s+(?:is|are)\s+not\s+free\b|"
        r"\byou(?:'ll)?\s+need\s+to\s+(?:buy|purchase)\s+credits?)", re.I),
    # Ngưỡng rút tiền tối thiểu
    "payout_min": re.compile(
        r"(?:minimum|min\.?)\s+(?:payout|withdrawal)\D{0,20}\$\s?(\d{1,3})", re.I),
    # Thời gian giữ tiền (escrow / pending) — số ngày, dùng để so sánh tốc độ có tiền
    "hold_days": re.compile(
        r"(\d{1,2})\s*(?:-|to\s+)?\d{0,2}\s*(?:business\s+)?days?\s+"
        r"(?:after|before|to\s+(?:clear|be\s+released|get\s+paid))", re.I),
}

_PAYOUT_PATTERNS = {
    "paypal": re.compile(r"\bpaypal\b", re.I),
    "payoneer": re.compile(r"\bpayoneer\b", re.I),
    "wise": re.compile(r"\b(?:wise|transferwise)\b", re.I),
    "bank": re.compile(r"\b(?:bank\s+transfer|direct\s+deposit|wire\s+transfer)\b", re.I),
    "stripe": re.compile(r"\bstripe\b", re.I),
    "crypto": re.compile(r"\b(?:crypto|cryptocurrency|usdc|usdt|bitcoin|on-?chain\s+payout)\b", re.I),
    "vn_bank": re.compile(r"\b(?:vietcombank|techcombank|mbbank|vietinbank|vpbank|"
                          r"acb|bidv|agribank|sacombank|tpbank|chuyển\s+khoản)\b", re.I),
    "giftcard": re.compile(r"\bgift\s?cards?\b", re.I),
}

_GATE_PATTERNS = {
    "open_signup": re.compile(
        r"(?:sign\s?up\s+(?:is\s+)?free|create\s+a\s+free\s+account|"
        r"anyone\s+can\s+(?:join|sign\s?up)|no\s+(?:application|approval)\s+(?:needed|required)|"
        r"join\s+for\s+free)", re.I),
    "vetting": re.compile(
        r"(?:application\s+(?:process|review)|we\s+review\s+(?:your|all)\s+(?:profile|application)|"
        r"vetting\s+process|screening\s+process|acceptance\s+rate|"
        r"top\s+\d+\s*%\s+of\s+(?:applicants|freelancers))", re.I),
    "technical_interview": re.compile(
        r"(?:technical\s+interview|coding\s+(?:challenge|assessment|test)|"
        r"live\s+coding|take-?home\s+(?:project|assignment))", re.I),
    "invite_only": re.compile(r"(?:invite[- ]only|by\s+invitation|referral\s+only)", re.I),
    "experience_required": re.compile(
        r"(\d\+?\s*(?:\+\s*)?years?\s+(?:of\s+)?(?:professional\s+|industry\s+|hands-?on\s+)?"
        r"experience|minimum\s+of\s+\d+\s+years?)", re.I),
}

# Mức giá vào nghề mà nền tảng công bố (dùng để cảnh báo "phải bid giá rẻ")
_RATE_PATTERNS = {
    "budget_range": re.compile(
        r"\$\s?(\d{1,4})\s*(?:-|–|to)\s*\$\s?(\d{1,4})\s*(?:/|per\s+)?(?:hr|hour|project)?", re.I),
    "hourly_rate": re.compile(r"\$\s?(\d{1,3}(?:\.\d{1,2})?)\s*(?:/|per\s+)\s*(?:hr|hour)", re.I),
}

# Mẫu phí có CHỦ THỂ RÕ RÀNG. Ưu tiên tuyệt đối so với regex tổng quát bên
# dưới: regex tổng quát bắt mọi "…X%" gần chữ fee nên nó bắt cả phí của
# EMPLOYER (freelancer.com: "What fees does Freelancer charge employers? …
# 3%") lẫn phí của freelancer (10%). Các mẫu dưới đây chỉ khớp khi câu nói rõ
# ai trả, nên chúng không thể nhầm phía.
_FEE_EXPLICIT = re.compile(
    r"(?:"
    # "freelancers pay a project fee of 10%"
    r"freelancers?\s+pay\s+(?:a\s+)?(?:project\s+|contest\s+)?fee\s+of\s+(\d{1,2}(?:\.\d)?)\s?%"
    r"|"
    # "the fee for fixed price projects is 10%"
    r"fee\s+for\s+(?:fixed\s*[-\s]?price|hourly|fixed)\s+projects?\s+is\s+(\d{1,2}(?:\.\d)?)\s?%"
    r"|"
    # "10% for freelancers"
    r"(\d{1,2}(?:\.\d)?)\s?%\s+for\s+(?:the\s+)?(?:freelancers?|sellers?)\b"
    r"|"
    # "Freelancer's core fees are 3% for employers and 10% for freelancers"
    r"core\s+fees\s+are\s+\d{1,2}(?:\.\d)?\s?%\s+for\s+employers?"
    r"(?:\s+on\s+projects?)?\s+and\s+(\d{1,2}(?:\.\d)?)\s?%"
    r"|"
    # "charged a 15% project fee"
    r"charged\s+(?:a\s+)?(\d{1,2}(?:\.\d)?)\s?%\s+project\s+fee"
    r"|"
    # "a service fee on earnings as follows: … 20% (excl. VAT) service fee"
    r"(\d{1,2}(?:\.\d)?)\s?%\s*\(?\s*(?:excl\.?\s*VAT\s*)?\)?\s*service\s+fee"
    r"|"
    # Guru: bảng giá ghi "Job Fee** We charge … | **9%** | **9%** | 7% ..."
    # Số đứng SAU nhãn, và có thể bị markdown bold (**) bao quanh, nên phải
    # cho phép ký tự *, |, khoảng trắng, dấu câu giữa nhãn và con số.
    r"job\s+fee\*{0,2}[^0-9%]{0,120}?\*{0,2}(\d{1,2}(?:\.\d)?)\s?\*{0,2}\s?%"
    r")",
    re.I,
)


def _explicit_fee_pcts(blob: str) -> List[float]:
    """Lấy các mức phí từ những câu nói RÕ ai trả.

    Ưu tiên tuyệt đối so với regex tổng quát: nếu trang có ít nhất một câu
    chủ-thể-rõ thì dùng các câu đó và BỎ QUA regex tổng quát, vì regex tổng
    quát chắc chắn sẽ bắt thêm phí của employer ở các mục FAQ.
    """
    vals: List[float] = []
    for m in _FEE_EXPLICIT.finditer(blob):
        for g in m.groups():
            if g is None:
                continue
            try:
                v = float(g)
            except ValueError:
                continue
            if 0 < v <= 60:
                vals.append(v)
            break
    return vals


def _scope_to_freelancer_section(blob: str) -> str:
    """Cắt văn bản về phần nói về PHÍA NGƯỜI BÁN, bỏ phần phía người thuê.

    Trang phí gần như luôn có hai bảng: "For Employers" và "For Freelancers".
    Đọc cả trang rồi lấy số đầu tiên sẽ lấy phí của EMPLOYER — đã đo được:
    freelancer.com/feesandcharges ghi 3% cho employer ở trên và 10% cho
    freelancer ở dưới, bộ trích ban đầu trả về 3%.

    Cách cắt phải theo CẶP mốc, không phải "mốc sớm nhất": trang thật có tiêu
    đề "Freelancer Fees and Charges" ngay offset 2, nên nếu lấy mốc sớm nhất
    thì vùng cắt bắt đầu từ đầu trang và phí employer 3% vẫn lọt vào (đây đúng
    là lỗi còn lại sau lần sửa đầu — test văn bản nhân tạo không bắt được vì
    nó bắt đầu ngay bằng "For Employers").

    Thứ tự ưu tiên:
      1. "For Freelancers" xuất hiện SAU "For Employers" -> cắt từ đó.
      2. Chỉ có mốc người bán -> cắt từ mốc đó.
      3. Không có mốc nào -> trả lại toàn bộ văn bản.
    """
    def first(pat: str) -> int | None:
        m = re.search(pat, blob, re.I)
        return m.start() if m else None

    employers = first(r"For\s+Employers?\b")
    sellers = [
        first(r"For\s+Freelancers?\b"),
        first(r"For\s+Sellers?\b"),
        first(r"For\s+Workers?\b"),
        first(r"For\s+Taskers?\b"),
        first(r"What\s+(?:freelancers?|sellers?)\s+pay\b"),
    ]
    sellers = [s for s in sellers if s is not None]

    # Trường hợp 1: cặp Employer -> Freelancer rõ ràng.
    if employers is not None:
        after = [s for s in sellers if s > employers]
        if after:
            return blob[min(after):]

    # Trường hợp 2: chỉ có mốc người bán. Bỏ mốc nằm trong 300 ký tự đầu vì
    # đó thường là tiêu đề trang ("Freelancer Fees and Charges"), không phải
    # mốc phân vùng nội dung.
    if sellers:
        body = [s for s in sellers if s > 300]
        return blob[min(body):] if body else blob

    return blob


class LayaWebScraper:
    """
    Trình thu thập dữ liệu web kết hợp Crawlee và Laya AI Decision Engine.
    """
    def __init__(
        self,
        start_urls: List[str],
        max_requests: int = config.MAX_REQUESTS,
        headless: bool = config.HEADLESS,
        browser_type: str = config.BROWSER_TYPE,
        max_concurrency: int = config.MAX_CONCURRENCY,
        use_laya: bool = True,
        questions: Optional[Dict[str, Any]] = None,
        output_format: str = "csv",
        preset: str = "default",
        storage_dir: Optional[str] = None,
        max_pages_per_host: int = 4,
        allowed_hosts: Optional[List[str]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ):
        self.start_urls = start_urls
        self.max_requests = max_requests
        self.headless = headless
        self.browser_type = browser_type
        self.max_concurrency = max_concurrency
        self.use_laya = use_laya
        self.preset = preset
        self.storage_dir = storage_dir
        self.allowed_hosts = {host.lower() for host in (allowed_hosts or [])}
        self.cancel_check = cancel_check
        if questions is not None:
            self.questions = questions
        elif preset == "devops-cert":
            self.questions = DEVOPS_CERT_QUESTIONS
        elif preset == "freelance-it":
            self.questions = FREELANCE_IT_QUESTIONS
        else:
            self.questions = DEFAULT_SCRAPING_QUESTIONS
        self.output_format = output_format
        # Trần số trang mỗi domain. Không có trần thì một site lớn (peopleperhour
        # sinh 2861 URL từ 1 seed) ăn hết quota và 37 domain còn lại không được
        # crawl — dataset "90 record" nhưng chỉ phủ 1 nền tảng.
        self.max_pages_per_host = max(1, max_pages_per_host)
        self._host_counts: Dict[str, int] = {}
        
        self.laya_router = None
        if self.use_laya:
            self._init_laya()
            
        self._init_crawler()

    def _init_laya(self) -> None:
        """Khởi tạo mô hình Laya Router để phân loại/đánh giá nội dung."""
        try:
            from laya import Router
            console.print("[bold cyan]🔄 Đang khởi tạo Laya Decision Router...[/bold cyan]")
            self.laya_router = Router(
                default=config.LAYA_DEFAULT_MODEL,
                preload=config.LAYA_PRELOAD,
            )
            console.print("[bold green]✅ Laya Router đã sẵn sàng![/bold green]")
        except Exception as e:
            console.print(f"[bold yellow]⚠️ Không thể khởi tạo Laya ({e}). Tiếp tục cào mà không dùng AI decision.[/bold yellow]")
            self.laya_router = None

    def _clean_text(self, text: str) -> str:
        """Làm sạch văn bản, loại bỏ khoảng trắng và dòng trống dư thừa."""
        if not text:
            return ""
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def _strip_boilerplate(self, text: str) -> str:
        """Bỏ các đoạn văn bản thuộc khung trang, không thuộc nội dung chính.

        Trang Microsoft Learn đặt "Skip to main content" và banner cookie ở ngay
        đầu <main>, nên nếu không lọc thì bằng chứng "miễn phí/mất phí" sẽ được
        trích từ câu về cookie thay vì câu về học phí.
        """
        if not text:
            return ""
        drops = (
            "Skip to main content",
            "We use optional cookies",
            "This site uses cookies",
            "We value your privacy",
            "Accept All",
            "Reject All",
            "Cookie Settings",
            "By continuing to use our site",
            "Your California Privacy Rights",
            "Sign in",
            "Enter your search terms",
        )
        kept = []
        for line in text.split("\n"):
            s = line.strip()
            if not s:
                continue
            if any(s.startswith(d) or d in s[:80] for d in drops):
                continue
            kept.append(s)
        return "\n".join(kept)

    def _extract_fee_evidence(self, text: str) -> Dict[str, Any]:
        """Đếm bằng chứng miễn phí / mất phí trong văn bản trang.

        Trả về số lần khớp của mỗi nhóm cộng một phán quyết ``free_verdict``:
        ``likely_free`` / ``likely_paid`` / ``mixed`` / ``unknown``.
        Đây là tín hiệu kiểm chứng được, thay cho xác suất ~0.5 của Laya.
        """
        if not text:
            return {"free_hits": 0, "paid_hits": 0, "free_verdict": "unknown",
                    "free_quote": "", "paid_quote": ""}

        free_matches = list(_FREE_STRONG.finditer(text))
        paid_matches = list(_PAID_STRONG.finditer(text))

        # Lấy câu chứa bằng chứng để người đọc tự kiểm chứng
        def _quote(m, src):
            if not m:
                return ""
            start = max(0, m.start() - 90)
            return src[start:m.end() + 90].strip()

        fh, ph = len(free_matches), len(paid_matches)
        if fh and not ph:
            verdict = "likely_free"
        elif ph and not fh:
            verdict = "likely_paid"
        elif fh and ph:
            # Nhiều bằng chứng miễn phí hơn hẳn thì vẫn coi là miễn phí
            verdict = "likely_free" if fh >= ph * 2 else ("likely_paid" if ph >= fh * 2 else "mixed")
        else:
            verdict = "unknown"

        return {
            "free_hits": fh,
            "paid_hits": ph,
            "free_verdict": verdict,
            "free_quote": _quote(free_matches[0], text) if free_matches else "",
            "paid_quote": _quote(paid_matches[0], text) if paid_matches else "",
        }

    def _extract_platform_evidence(self, text: str, title: str = "") -> Dict[str, Any]:
        """Đếm bằng chứng về cấu trúc kinh tế của một nền tảng freelance.

        Trả về phí (%), phí cố định, có phải mua credit để bid không, ngưỡng
        rút tối thiểu, thời gian giữ tiền, kênh rút tiền, và loại rào cản
        gia nhập. Mọi giá trị đều kèm ``*_quote`` để audit được.

        Đây là tín hiệu thay thế cho output của Laya: Laya trả ~0.5 cho hầu
        hết trang nên không dùng được để quyết định nền tảng nào trả tiền thật.
        """
        if not text:
            return {}

        blob = title + "\n" + text
        # Phí phải đọc ở phần người bán; nếu đọc cả trang sẽ lấy phí employer.
        fee_blob = _scope_to_freelancer_section(blob)

        def quote(m, src, pad: int = 110) -> str:
            if not m:
                return ""
            s = max(0, m.start() - pad)
            return src[s:m.end() + pad].strip()

        out: Dict[str, Any] = {}

        # Vị từ nói về phía NGƯỜI THUÊ / NGƯỜI BÁN, dùng để loại từng con số
        # theo NGỮ CẢNH CỤC BỘ. Cắt theo mốc "For Freelancers" là chưa đủ:
        # trang freelancer.com có cả mục FAQ ở CUỐI trang hỏi "What fees does
        # Freelancer charge employers?" và trả lời 3% — mục đó nằm SAU mốc
        # freelancer nên vẫn lọt vào vùng đã cắt (đã đo: min vẫn ra 3.0).
        _EMP = re.compile(r"\bemployers?\b", re.I)
        _SEL = re.compile(r"\b(freelancers?|sellers?|workers?|taskers?)\b", re.I)

        def is_employer_context(src: str, m, pad: int = 220) -> bool:
            """True nếu con số phí nằm gần chữ 'employer' hơn 'freelancer'."""
            s = max(0, m.start() - pad)
            window = src[s:m.end() + pad]
            emp = len(_EMP.findall(window))
            sel = len(_SEL.findall(window))
            return emp > sel

        # Phí %: ưu tiên câu có chủ thể rõ. Chỉ khi trang không có câu nào
        # chủ-thể-rõ mới fallback về regex tổng quát (và lúc đó vẫn loại theo
        # ngữ cảnh employer).
        explicit = _explicit_fee_pcts(fee_blob)
        pcts = []
        quote_pct = ""
        if explicit:
            pcts = explicit
            # Quote: lấy câu chứa mức phí đầu tiên để người đọc audit
            for m in _FEE_EXPLICIT.finditer(fee_blob):
                for g in m.groups():
                    if g is not None and float(g) == explicit[0]:
                        quote_pct = quote(m, fee_blob)
                        break
                if quote_pct:
                    break
        else:
            for m in _FEE_PATTERNS["fee_pct"].finditer(fee_blob):
                # Regex có 2 nhánh (thứ tự "fee ... 10%" và "10% ... fee") nên
                # giá trị nằm ở group 1 hoặc group 2 — nhóm nào khác None là nhóm đó.
                raw = m.group(1) if m.group(1) is not None else m.group(2)
                try:
                    v = float(raw)
                except (TypeError, ValueError):
                    continue
                if not (0 < v <= 60):  # 60%+ là số khác (thuế, tăng trưởng...)
                    continue
                if is_employer_context(fee_blob, m):
                    continue  # phí của người thuê, không phải của bạn
                pcts.append(v)
                if not quote_pct:
                    quote_pct = quote(m, fee_blob)
        if pcts:
            out["fee_pct_min"] = min(pcts)
            out["fee_pct_max"] = max(pcts)
            out["fee_pct_quote"] = quote_pct

        m = _FEE_PATTERNS["fee_fixed"].search(blob)
        if m:
            out["fee_fixed_usd"] = m.group(1)
            out["fee_fixed_quote"] = quote(m, blob)

        m = _FEE_PATTERNS["pay_to_bid"].search(blob)
        out["pay_to_bid"] = bool(m)
        if m:
            out["pay_to_bid_quote"] = quote(m, blob)

        m = _FEE_PATTERNS["payout_min"].search(blob)
        if m:
            out["payout_min_usd"] = m.group(1)
            out["payout_min_quote"] = quote(m, blob)

        m = _FEE_PATTERNS["hold_days"].search(blob)
        if m:
            out["hold_days"] = m.group(1)
            out["hold_days_quote"] = quote(m, blob)

        # Kênh rút tiền — với người Việt, Payoneer/Wise/bank là điều kiện sống còn
        channels = [name for name, pat in _PAYOUT_PATTERNS.items() if pat.search(blob)]
        if channels:
            out["payout_channels"] = "|".join(channels)
            first = next((p.search(blob) for p in _PAYOUT_PATTERNS.values()
                          if p.search(blob)), None)
            out["payout_quote"] = quote(first, blob) if first else ""

        # Rào cản gia nhập: cờ mạnh nhất thắng
        gates = [name for name, pat in _GATE_PATTERNS.items() if pat.search(blob)]
        if gates:
            out["gate_flags"] = "|".join(gates)
            # technical_interview / invite_only / experience_required là cờ chặn
            blocking = {"technical_interview", "invite_only", "experience_required", "vetting"}
            out["gate_blocking"] = bool(blocking & set(gates))
            gm = next((_GATE_PATTERNS[g].search(blob) for g in gates), None)
            out["gate_quote"] = quote(gm, blob) if gm else ""

        # Mức giá công bố
        m = _RATE_PATTERNS["budget_range"].search(blob)
        if m:
            out["budget_range_usd"] = f"{m.group(1)}-{m.group(2)}"
            out["budget_quote"] = quote(m, blob)

        return out

    def _init_crawler(self) -> None:
        """Thiết lập Crawlee PlaywrightCrawler với các handler định tuyến."""
        # Crawlee xoá sạch thư mục storage/ khi khởi động và dùng chung
        # storage/datasets/default cho mọi tiến trình. Hai lượt cào chạy song song
        # sẽ xoá dữ liệu của nhau (đo được: lượt thứ hai reset 61 record về 0).
        # Vì vậy mỗi lượt phải trỏ storage riêng nếu người dùng chỉ định.
        crawl_kwargs = dict(
            max_requests_per_crawl=self.max_requests,
            headless=self.headless,
            browser_type=self.browser_type,
            # 404/403 là chuyện thường khi cào danh mục khoá học: ghi nhận rồi đi tiếp,
            # không được để một URL chết giết cả lượt cào.
            ignore_http_error_status_codes=[403, 404, 410, 429, 500, 502, 503],
            max_request_retries=1,
            request_handler_timeout=timedelta(seconds=90),
            concurrency_settings=ConcurrencySettings(
                min_concurrency=1,
                desired_concurrency=min(self.max_concurrency, 5),
                max_concurrency=self.max_concurrency,
            ),
        )
        if self.storage_dir:
            from crawlee.configuration import Configuration
            crawl_kwargs["configuration"] = Configuration(
                storage_dir=self.storage_dir,
                purge_on_start=False,
            )

        self.crawler = PlaywrightCrawler(**crawl_kwargs)

        async def _guard_public_navigation(context) -> None:
            """Install request validation before the browser opens each URL."""
            async def guard(route) -> None:
                request_url = route.request.url
                if request_url.startswith(("data:", "blob:", "about:")):
                    await route.continue_()
                    return
                try:
                    from research_tool.web import validate_public_url
                    validate_public_url(request_url)
                    if route.request.resource_type == "document" and self.allowed_hosts:
                        from urllib.parse import urlsplit
                        hostname = (urlsplit(request_url).hostname or "").lower()
                        if not any(hostname == allowed or hostname.endswith("." + allowed)
                                   for allowed in self.allowed_hosts):
                            raise ValueError("document vượt allowlist host")
                except ValueError:
                    await route.abort()
                    return
                await route.continue_()

            await context.page.route("**/*", guard)

        self.crawler.pre_navigation_hook(_guard_public_navigation)

        @self.crawler.router.default_handler
        async def request_handler(context: PlaywrightCrawlingContext) -> None:
            if self.cancel_check and self.cancel_check():
                self.crawler.stop("Crawl job cancellation requested")
                return
            url = context.request.url
            console.print(f"[bold blue]🌐 Đang xử lý trang:[/bold blue] {url}")
            page = context.page

            try:
                # Đợi trang tải xong cơ bản
                await page.wait_for_load_state("domcontentloaded", timeout=20000)
            except Exception:
                pass

            title = await page.title()

            # Nhiều nền tảng học (AWS Skill Builder, NetAcad, KubeAcademy,
            # freeCodeCamp) render bằng JS: domcontentloaded xong vẫn là trang rỗng.
            # Chờ network rảnh rồi mới đọc; nếu vẫn rỗng thì chờ thêm một nhịp.
            #
            # Đọc từ NHIỀU ứng viên rồi lấy khối dài nhất: trang của Microsoft
            # đặt banner cookie ngay đầu <main>, nên nếu chỉ lấy thẻ đầu tiên thì
            # toàn bộ "nội dung" thu được là văn bản cookie, không phải khoá học.
            async def _read_body() -> str:
                best = ""
                for sel in ("main article", "article", "main", "[role=main]",
                            "#main-content", ".content", "body"):
                    try:
                        el = page.locator(sel).first
                        if await el.count() == 0:
                            continue
                        txt = await el.inner_text()
                    except Exception:
                        continue
                    txt = self._strip_boilerplate(txt)
                    if len(txt) > len(best):
                        best = txt
                return best

            raw_text = ""
            try:
                await page.wait_for_load_state("networkidle", timeout=12000)
            except Exception:
                pass
            raw_text = await _read_body()

            if len(self._clean_text(raw_text)) < 400:
                try:
                    await page.wait_for_timeout(3500)
                except Exception:
                    pass
                retry_text = await _read_body()
                if len(self._clean_text(retry_text)) > len(self._clean_text(raw_text)):
                    raw_text = retry_text

            clean_text = self._clean_text(raw_text)
            text_preview = clean_text[:2500]  # Giới hạn context window cho Laya

            record: Dict[str, Any] = {
                "url": url,
                "title": title.strip() if title else "",
                "content_snippet": clean_text[:400] if clean_text else "",
                "text_length": len(clean_text),
            }

            # Bằng chứng miễn phí/mất phí đếm được — tín hiệu kiểm chứng được
            record.update(self._extract_fee_evidence(clean_text[:6000]))

            # Với preset freelance: thêm bằng chứng về phí nền tảng, cách rút
            # tiền và rào cản gia nhập — đây mới là thứ quyết định "có kiếm
            # được tiền thật hay không", không phải nhãn của Laya.
            if self.preset == "freelance-it":
                record.update(self._extract_platform_evidence(clean_text[:12000], title or ""))

            # Đánh giá bằng Laya AI Decision Engine
            if self.laya_router and text_preview:
                try:
                    decision = self.laya_router.predict(
                        state={"title": title, "body": text_preview},
                        questions=self.questions
                    )
                    answers = decision.get("answers", {})
                    routing = decision.get("routing", {})

                    # Ghi nhận TẤT CẢ câu trả lời, bất kể bộ câu hỏi nào đang dùng
                    for qname, ans in answers.items():
                        if not isinstance(ans, dict):
                            continue
                        qtype = ans.get("type")
                        if qtype == "choice":
                            record[f"ai_{qname}"] = ans.get("choice", "unknown")
                            record[f"ai_{qname}_conf"] = round(ans.get("answer_confidence", 0.0), 4)
                        elif qtype == "noul":
                            record[f"ai_{qname}"] = round(ans.get("noul", 0.0), 4)
                        elif qtype == "score":
                            record[f"ai_{qname}"] = round(ans.get("score", 0.0), 3)

                    record["ai_model_routed"] = routing.get("model", "unknown")

                    # Kiểm tra bộ lọc spam
                    spam = answers.get("is_spam_or_ad", {}).get("noul", 0.0)
                    if spam >= config.SPAM_THRESHOLD:
                        console.print(f"[bold red]🚫 Bỏ qua trang rác/spam ({url}) - P(Spam): {spam:.2f}[/bold red]")
                        return

                    console.print(
                        f"[green]✔ Đã phân tích AI:[/green] {record.get('ai_category','?')} "
                        f"| free={record.get('ai_is_free_credential','n/a')} "
                        f"| devops={record.get('ai_is_devops_topic','n/a')} "
                        f"| Routed={routing.get('model')}"
                    )

                except Exception as e:
                    console.print(f"[yellow]⚠️ Lỗi khi phân tích Laya trên {url}: {e}[/yellow]")
                    record["ai_error"] = str(e)

            # Lưu vào Dataset của Crawlee
            await context.push_data(record)

            if self.cancel_check and self.cancel_check():
                self.crawler.stop("Crawl job cancellation requested")
                return

            # Chỉ đi theo liên kết trông giống khoá học/chứng chỉ, cùng hostname.
            # Không lọc thì crawler bò lan sang blog, docs, trang pháp lý... và hết quota.
            await context.enqueue_links(
                strategy="same-hostname",
                transform_request_function=self._filter_link,
            )

    def _filter_link(self, request_options):
        """Giữ lại liên kết có khả năng là khoá học/chứng chỉ; bỏ nhiễu.

        Crawlee quy ước: trả về ``'skip'`` để bỏ liên kết, hoặc chính
        ``request_options`` (đã sửa tuỳ ý) để đưa vào hàng đợi.

        Chỉ so khớp trên ĐƯỜNG DẪN, không so trên hostname: hostname
        ``learn.microsoft.com`` chứa chữ "learn" nên nếu so cả URL thì mọi
        trang con đều lọt qua bộ lọc.
        """
        url = request_options.get("url", "") if isinstance(request_options, dict) else ""
        if not url:
            return request_options

        rest = url.split("://", 1)[-1]
        host, _, path = rest.partition("/")
        path = "/" + path

        if _SKIP_EXT.search(path) or _NOISE.search(path):
            return "skip"
        if self.preset == "freelance-it" and _DIRECTORY_NOISE.search(path):
            return "skip"

        # Thân URL không tính hostname, nhưng vẫn tính khi host tự nó là
        # miền chuyên biệt (vd khoá học nằm ngay ở host con).
        haystack = path + " " + (host if host.count(".") > 2 else "")
        hint = _FREELANCE_HINTS if self.preset == "freelance-it" else _COURSE_HINTS
        if not hint.search(haystack):
            return "skip"

        # Trần trang/domain: tính cả seed lẫn link con. Vượt trần thì bỏ, để
        # các domain khác còn quota.
        host_key = host.lower().lstrip("www.")
        count = self._host_counts.get(host_key, 0)
        if count >= self.max_pages_per_host:
            return "skip"
        self._host_counts[host_key] = count + 1
        return request_options


    async def run(self, export_path: Optional[str] = None) -> None:
        """Khởi động crawler và xuất kết quả ra file."""
        console.print(f"[bold green]🚀 Bắt đầu quá trình cào từ:[/bold green] {self.start_urls}")
        await self.crawler.run(self.start_urls)

        # Định dạng xuất file
        if not export_path:
            ext = "csv" if self.output_format == "csv" else "json"
            export_path = f"results.{ext}"

        console.print(f"[bold cyan]💾 Đang xuất dữ liệu ra file:[/bold cyan] {export_path}")
        # collect_all_keys=True là BẮT BUỘC: mặc định Crawlee chỉ ghi các cột có
        # mặt trong record ĐẦU TIÊN. Trang đầu tiên không có phí nên 11 trường
        # quan trọng nhất (fee_pct_min, payout_channels, gate_flags...) bị bỏ
        # âm thầm — dataset trông đầy đủ nhưng thiếu đúng dữ liệu cần phân tích.
        if str(export_path).lower().endswith(".csv"):
            await self.crawler.export_data(export_path, collect_all_keys=True)
        else:
            await self.crawler.export_data(export_path)
        console.print(f"[bold green]✨ Hoàn tất thu thập dữ liệu! Kết quả được lưu tại {export_path}[/bold green]")
