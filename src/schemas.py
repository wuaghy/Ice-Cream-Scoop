"""
Định nghĩa các Typed Questions cho Laya System 1 Decision Model.
Bao gồm:
- choice: Phân loại theo danh mục
- score: Thang điểm thứ tự
- noul: Mệnh đề Đúng/Sai có calibrated probability
"""

DEFAULT_SCRAPING_QUESTIONS = {
    "category": {
        "type": "choice",
        "instructions": "Chủ đề chính hoặc danh mục của trang web này là gì?",
        "criteria": {
            "technology": "công nghệ, phần mềm, trí tuệ nhân tạo, thiết bị số",
            "business": "kinh doanh, tài chính, đầu tư, thương mại, marketing",
            "education": "giáo dục, tài liệu học tập, nghiên cứu khoa học, khóa học",
            "news": "tin tức thời sự, báo chí, sự kiện xã hội",
            "entertainment": "giải trí, phim ảnh, âm nhạc, game, đời sống",
            "other": "nội dung khác không thuộc các nhóm trên"
        }
    },
    "quality_score": {
        "type": "score",
        "instructions": "Đánh giá mức độ giá trị và chiều sâu thông tin của trang?",
        "criteria": [
            "rất sơ sài, ít thông tin hữu ích",
            "mức độ trung bình, cơ bản",
            "nội dung phong phú, giá trị tham khảo cao"
        ]
    },
    "is_spam_or_ad": {
        "type": "noul",
        "instructions": "Trang web này có phải chủ yếu là quảng cáo rác, tiếp thị liên kết (spam/affiliate) hoặc lừa đảo không?",
        "criteria": {
            "true": "nội dung là spam, quảng cáo rác, lừa đảo",
            "false": "nội dung bài viết hoặc thông tin hữu ích thực sự"
        }
    },
    "is_article": {
        "type": "noul",
        "instructions": "Trang web này có phải là một bài viết/bài báo hoàn chỉnh không?",
        "criteria": {
            "true": "đây là một bài báo hoặc bài viết có tiêu đề và nội dung đầy đủ",
            "false": "đây chỉ là trang chủ, danh sách liên kết, trang tìm kiếm hoặc trang chuyển hướng"
        }
    }
}


# Bộ câu hỏi chuyên biệt cho việc khảo sát khoá học / chứng chỉ DevOps.
# Dùng với main.py --preset devops-cert
DEVOPS_CERT_QUESTIONS = {
    "category": {
        "type": "choice",
        "instructions": "Trang này thuộc nhóm nào?",
        "criteria": {
            "learning_platform": "nền tảng học trực tuyến hoặc nhà cung cấp đào tạo",
            "certification_program": "trang giới thiệu chương trình chứng chỉ hoặc kỳ thi cụ thể",
            "course_or_path": "trang khoá học hoặc lộ trình học cụ thể",
            "vendor_cloud_training": "trang đào tạo chính thức của nhà cung cấp cloud (AWS, Azure, Google, Oracle, Red Hat)",
            "community_resource": "lộ trình/ghi chú cộng đồng, repo GitHub, bài blog tổng hợp",
            "other": "không thuộc các nhóm trên",
        },
    },
    "is_free_credential": {
        "type": "noul",
        "instructions": "Hoàn thành nội dung trên trang này có mang lại chứng chỉ/badge MIỄN PHÍ (không cần trả tiền thi) không?",
        "criteria": {
            "true": "có cấp chứng chỉ hoặc huy hiệu số miễn phí khi học xong",
            "false": "chỉ dạy miễn phí nhưng chứng chỉ phải trả tiền, hoặc không có chứng chỉ",
        },
    },
    "is_devops_topic": {
        "type": "noul",
        "instructions": "Nội dung trang có liên quan trực tiếp tới DevOps/SRE/Cloud/CI-CD/Kubernetes không?",
        "criteria": {
            "true": "có nội dung DevOps, CI/CD, container, hạ tầng, cloud, SRE",
            "false": "không liên quan tới DevOps",
        },
    },
    "credibility": {
        "type": "score",
        "instructions": "Mức độ uy tín của đơn vị cấp chứng chỉ/nội dung trang này trên CV?",
        "criteria": [
            "thấp, không ai biết hoặc nguồn không đáng tin",
            "trung bình, được biết trong cộng đồng nhỏ",
            "cao, nhà cung cấp lớn/tổ chức được nhà tuyển dụng nhận diện rộng rãi",
        ],
    },
    "is_spam_or_ad": {
        "type": "noul",
        "instructions": "Trang web này có phải chủ yếu là quảng cáo rác, tiếp thị liên kết (affiliate) hoặc lừa đảo không?",
        "criteria": {
            "true": "nội dung là spam, quảng cáo rác, lừa đảo",
            "false": "nội dung bài viết hoặc thông tin hữu ích thực sự",
        },
    },
}


# ---------------------------------------------------------------------------
# Bộ câu hỏi cho khảo sát nền tảng freelance phù hợp người mới (< junior).
# Dùng với main.py --preset freelance-it
#
# Lưu ý: Laya là mô hình System 1, trên thực tế trả ~0.5 cho hầu hết mọi trang
# (đã đo ở preset devops-cert). Vì vậy các trường quyết định — phí nền tảng,
# có gate tuyển chọn không, có nhận người mới không, cách rút tiền — được
# trích bằng regex đếm được trong crawler._extract_*. Bộ câu hỏi này chỉ giữ
# vai trò phân loại loại hình nền tảng và lọc spam.
# ---------------------------------------------------------------------------
FREELANCE_IT_QUESTIONS = {
    "category": {
        "type": "choice",
        "instructions": "Trang này thuộc loại nền tảng nào?",
        "criteria": {
            "bidding_marketplace": "chợ freelance đấu thầu theo dự án (client đăng job, freelancer bid)",
            "gig_marketplace": "chợ bán gói dịch vụ cố định (gig/productized service)",
            "ai_data_work": "nền tảng gán nhãn dữ liệu / RLHF / đánh giá output AI, trả theo giờ hoặc task",
            "bounty_platform": "treo thưởng cho issue open-source, bug bounty hoặc task on-chain",
            "crowdtesting": "nền tảng test phần mềm cộng đồng, trả theo bug/test case",
            "local_vn_marketplace": "chợ freelance/job Việt Nam, thanh toán nội địa",
            "job_board": "trang tuyển dụng toàn thời gian, không phải freelance",
            "other": "không thuộc các nhóm trên",
        },
    },
    "accepts_beginners": {
        "type": "noul",
        "instructions": "Nền tảng này có nhận người chưa có kinh nghiệm đi làm (sinh viên/fresher) đăng ký bán dịch vụ không?",
        "criteria": {
            "true": "đăng ký mở, không yêu cầu số năm kinh nghiệm hay portfolio bắt buộc",
            "false": "có gate tuyển chọn, yêu cầu kinh nghiệm, hoặc chỉ nhận chuyên gia",
        },
    },
    "gate_type": {
        "type": "choice",
        "instructions": "Rào cản gia nhập của nền tảng là gì?",
        "criteria": {
            "open": "mở hoàn toàn, ai đăng ký cũng được",
            "profile_review": "hồ sơ được duyệt thủ công nhưng không phỏng vấn kỹ thuật",
            "technical_interview": "có phỏng vấn kỹ thuật / bài test chuyên môn",
            "invite_only": "chỉ vào được khi có lời mời",
            "unknown": "trang không nói rõ",
        },
    },
    "is_spam_or_ad": {
        "type": "noul",
        "instructions": "Trang web này có phải chủ yếu là quảng cáo rác, tiếp thị liên kết (affiliate) hoặc lừa đảo không?",
        "criteria": {
            "true": "nội dung là spam, quảng cáo rác, lừa đảo, 'kiếm tiền online không cần làm gì'",
            "false": "nội dung thật về nền tảng hoặc chính sách của nền tảng",
        },
    },
}

