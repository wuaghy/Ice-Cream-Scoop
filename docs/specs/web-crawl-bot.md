# Đặc tả dự thảo: Bot thu thập dữ liệu web

Trạng thái: **Draft — hướng giao diện, lĩnh vực ưu tiên và cách khởi chạy chưa được người dùng xác nhận.**

## Problem Statement

Người dùng muốn một bot thu thập dữ liệu từ web để phục vụ nghiên cứu. Hiện dự án có crawler chạy từ URL với Crawlee/Playwright, các bộ trích xuất riêng cho DevOps và freelance, cùng một Research Tool tìm nguồn web và metadata học thuật. Các luồng này có giao diện, cách lấy dữ liệu và đầu ra riêng; chưa có một hợp đồng công việc chung để tạo job, theo dõi tiến độ, lưu kết quả và lấy lại dữ liệu.

Phạm vi cuối cùng chưa rõ: “bot” có thể là worker chạy crawl theo yêu cầu, giao diện hội thoại cho người dùng, hoặc cả hai; dữ liệu có thể đến từ URL được cung cấp hoặc truy vấn tìm kiếm; lĩnh vực ưu tiên chưa được xác nhận.

## Solution

Đề xuất một luồng crawl có thể nhận một yêu cầu thu thập, thực thi trong giới hạn đã đặt, lưu các trang đã xử lý cùng dữ liệu truy nguyên được, rồi xuất kết quả có cấu trúc. Luồng này cần hỗ trợ các profile trích xuất theo lĩnh vực để không áp một schema như phí freelance lên mọi website.

Đề xuất giữ CLI làm giao diện MVP và đặt một application seam duy nhất giữa giao diện và quá trình crawl. Các giao diện khác như chat hoặc HTTP API có thể gọi cùng seam sau khi người dùng xác nhận nhu cầu. Luồng crawl tổng quát, crawler theo preset và tìm kiếm học thuật hiện tại được xem là các khả năng cần phối hợp qua seam này, chưa quyết định phải hợp nhất thành một crawler hay không.

## User Stories

1. As a researcher, I want to tạo một yêu cầu crawl từ URL hoặc danh sách URL, so that tôi có thể thu thập những trang mình đã chọn.
2. As a researcher, I want to tìm ứng viên nguồn từ một chủ đề, so that tôi có thể phát hiện trang và bài báo liên quan mà không phải chuẩn bị toàn bộ URL trước.
3. As a researcher, I want to chọn profile trích xuất theo lĩnh vực, so that dữ liệu lấy ra phù hợp với câu hỏi nghiên cứu.
4. As a researcher, I want to đặt giới hạn số trang và phạm vi domain, so that một site lớn không chiếm toàn bộ lượt crawl.
5. As a researcher, I want bot lưu URL gốc, URL cuối, tiêu đề, thời điểm truy cập, trạng thái tải và nội dung lấy được, so that tôi có thể truy lại nguồn và kiểm tra dữ liệu.
6. As a researcher, I want mỗi giá trị được trích xuất đi kèm đoạn bằng chứng khi có thể, so that tôi có thể đối chiếu kết quả với văn bản nguồn.
7. As a researcher, I want phân biệt trang tải thành công, trang bị chặn, lỗi HTTP và lỗi trích xuất, so that lỗi không bị hiểu nhầm là dữ liệu rỗng hợp lệ.
8. As a researcher, I want phát hiện và loại trùng URL theo quy tắc rõ ràng, so that báo cáo không đếm lặp cùng một trang.
9. As a researcher, I want xem các kết quả tìm kiếm web riêng với metadata bài báo học thuật, so that loại nguồn và mức độ xác minh không bị trộn lẫn.
10. As a researcher, I want báo cáo nêu rõ nguồn, giới hạn truy cập và nội dung nào đến từ abstract thay vì toàn văn, so that tôi không trích dẫn metadata như thể đã đọc toàn bài.
11. As a researcher, I want xuất dữ liệu nguồn ở định dạng máy đọc được và báo cáo dễ đọc, so that tôi có thể phân tích tiếp hoặc đưa kết quả vào bài nghiên cứu.
12. As a researcher, I want giới hạn concurrency, thời gian chờ và số lần thử lại, so that một job có thể chạy ổn định và không gây tải quá mức lên một host.
13. As a researcher, I want bot chỉ truy cập địa chỉ web công khai và kiểm tra redirect, so that job không vô tình tải tài nguyên mạng nội bộ.
14. As a researcher, I want đánh giá nguồn có giải thích được từng tín hiệu, so that điểm không bị hiểu nhầm là chứng nhận độ đúng hoặc peer review.
15. As a researcher, I want lưu riêng dữ liệu của từng job, so that hai lượt chạy song song không ghi đè kết quả của nhau.
16. As a researcher, I want dừng một job đang chạy và vẫn giữ lại kết quả đã hoàn tất, so that tôi có thể kiểm soát chi phí và không mất toàn bộ tiến độ.
17. As a researcher, I want biết job đã hoàn tất hay thất bại và xem lỗi theo từng trang, so that tôi có thể quyết định có cần chạy lại hoặc đổi nguồn.
18. As a researcher, I want tái chạy cùng yêu cầu với cấu hình được ghi lại, so that kết quả có thể được so sánh và quy trình nghiên cứu có thể được lặp lại.

## Implementation Decisions

Các mục dưới đây là **đề xuất cần duyệt**, không phải quyết định đã được người dùng xác nhận:

- Dùng một application seam cấp cao cho vòng đời job: nhận yêu cầu, thực thi, lưu trạng thái/kết quả và trả artifacts. CLI, API hoặc chatbot không tự triển khai logic crawl riêng.
- Giữ các chiến lược lấy trang hiện có: Playwright cho trang cần render JavaScript; HTTP fetch cho trang tĩnh/metadata. Chọn chiến lược theo profile hoặc cấu hình job, chưa chốt tự động fallback.
- Dùng schema chung cho metadata trang và lưu phần trích xuất theo profile. Không dùng xác suất Laya làm bằng chứng duy nhất cho dữ kiện cần kiểm chứng; giữ quote/đoạn nguồn cho trường có thể trích.
- Mỗi job có giới hạn domain, số trang, concurrency, timeout và retry; job không được tự mở rộng ra ngoài phạm vi được cấu hình.
- Tách trạng thái tải trang khỏi kết quả phân tích. Trang lỗi vẫn được ghi thành kết quả có lỗi thay vì âm thầm biến mất.
- Giữ CSV/JSON và Markdown làm các đầu ra ứng viên cho MVP. Chưa chọn cơ sở dữ liệu dài hạn, UI, scheduler, Telegram hay multi-user.
- Coi điểm uy tín là tập hợp tín hiệu giải thích được; không gọi điểm đó là xác minh peer review hoặc tính đúng của nội dung.
- Ưu tiên crawl theo yêu cầu thủ công ở MVP; lịch chạy định kỳ và hàng đợi nhiều người dùng phụ thuộc quyết định vận hành.

## Testing Decisions

- Kiểm thử tại application seam bằng hành vi bên ngoài: đưa một yêu cầu crawl với fetcher giả lập, xác nhận trạng thái job, record đã lưu, bằng chứng, lỗi và artifacts đầu ra.
- Dùng máy chủ HTTP fixture để kiểm tra URL hợp lệ, redirect, lỗi HTTP, trang rỗng, trang trùng và giới hạn phạm vi/domain mà không phụ thuộc website bên ngoài.
- Kiểm tra profile trích xuất bằng known-answer: văn bản có kết quả đúng, văn bản nhiễu không tạo dữ kiện, và trường trích xuất giữ được quote hỗ trợ.
- Kiểm tra contract đầu ra cho cả trang thành công và thất bại; CSV cần giữ các cột xuất hiện muộn trong dataset.
- Chỉ chạy smoke/integration với nguồn web thật như kiểm tra bổ sung; không dùng nó thay cho test xác định vì nguồn có thể đổi hoặc chặn request.
- Tiền lệ trong dự án: các ca known-answer của extractor và kiểm tra schema hiện có. Chưa thấy test tập trung vào toàn bộ CLI crawler hoặc vòng đời job chung.
- Seam đề xuất: một hàm application công khai nhận Crawl Request và trả Job Result cùng tham chiếu đến artifacts. Đây là seam được đề xuất để xác nhận với người dùng trước khi triển khai.

## Out of Scope

- Vượt CAPTCHA, đăng nhập, paywall hoặc cơ chế chống truy cập của website.
- Khẳng định nội dung web là đúng chỉ dựa trên domain nổi tiếng, DOI, venue hoặc citation count.
- Xây ngay giao diện Telegram, dashboard, scheduler phân tán hay dịch vụ nhiều tenant trước khi chốt người dùng và cách vận hành.
- Tự động viết hoặc nộp bài nghiên cứu mà không cho người dùng kiểm tra citation và văn bản gốc.
- Hợp nhất prototype bot freelance với crawler web; chúng là hai bài toán khác nhau.

## Further Notes

- Không tìm thấy glossary hay ADR trong dự án. Vì các thuật ngữ như “bot”, “crawl job”, “profile trích xuất” và “nguồn đáng tin” chưa được người dùng xác nhận nghĩa, chưa tạo glossary hoặc ADR.
- Repo có hai nguồn tiền lệ kiểm thử nội bộ: validator schema cho prototype bot freelance và known-answer tests cho extractor freelance. Các test trong thư mục vendored `scrapling` thuộc thư viện bên thứ ba, không được xem là test của sản phẩm.
- Tracker dự án và vocabulary nhãn triage chưa được cung cấp. Theo quy trình `to-spec`, bản này là draft cục bộ; chưa phát hành issue và chưa áp nhãn `ready-for-agent`.
- Đề xuất seam ở trên cần được xác nhận trước khi xem đặc tả này là sẵn sàng triển khai.
