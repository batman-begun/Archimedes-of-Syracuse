# JARVIS-01 · Đề cương thử nghiệm

[Ý tưởng](README.md) · [Nguồn và chi phí](evidence.md) · **Trạng thái ngày 13/12/2026** — chưa chạy.

**Câu hỏi quyết định.** Người dùng có thể nói tự nhiên, thay đổi công việc giữa chừng và tin vào kết quả đang thấy trên màn hình đến mức muốn dùng hàng ngày hay không?

## Các bước đề xuất

| Bước | Thử nghiệm | Điều kiện để tiếp tục |
| --- | --- | --- |
| 0 · Mô phỏng | Bộ điều phối giả chạy 60 giây, phát sự kiện tiến độ và trả biểu đồ dựng từ dữ liệu tổng hợp. Mô phỏng sửa, hủy và phát lại sự kiện. | Không trùng việc, không báo thành công sai phiên bản, lệnh dừng luôn có hiệu lực. |
| 1 · Chỉ giọng | Sau khi duyệt quyền và quota, thử Qwen Omni tại Singapore, giọng Hana, Gateway chưa nối backend. Dùng giọng Việt tự nhiên với loa ngoài rồi lặp lại bằng tai nghe. | Phân biệt được lỗi nghe, lỗi chen lời và tiếng vọng. Ghi nhận cảm giác chờ và chi phí thực tế. |
| 2 · Thiết bị | Thử bản Android cùng revision với Gateway trên tablet, sau đó Pixel 3. Dùng kết nối riêng có thể thu hồi. Chỉ một mic hoạt động. | Xác minh thao tác chữ, chạm, phát âm, nối lại sau mất mạng và tắt micro. |
| 3 · Công việc | Bắt đầu bằng backend giả lập. Sau khi được duyệt riêng, kiểm tra ACP trong hồ sơ Hermes thử nghiệm với dữ liệu giả và công cụ giới hạn. | Xác minh đúng profile và quyền, theo dõi được từng mã việc, không lẫn tác vụ giữa phiên. |
| 4 · So sánh | Chạy cùng tập câu với cơ chế giao việc trực tiếp và bộ đọc hội thoại chỉ dự đoán. So sánh với trải nghiệm app gốc nếu có. | Chọn theo chất lượng thoại, tỷ lệ sửa việc đúng, chi phí và dữ liệu phải chia sẻ. |
| 5 · UI | Ưu tiên thẻ tiến độ, kết quả, chọn đối tượng, lịch sử và quyền dừng. So sánh WebUI hiện có với Kotlin/Compose nếu cần. | Chỉ đầu tư đồ họa điện ảnh sau khi chứng minh giá trị tương tác. |

## Một phiên thử có thể lặp lại

Các câu dưới đây là dữ liệu thử tự soạn. Dùng tập giá giả, không truy cập thị trường thật hay đặt lệnh.

| Lúc thử | Lời hoặc hành động | Kết quả cần quan sát |
| --- | --- | --- |
| 0 giây | “So sánh chart W, D và H4. Cứ hiện lên màn hình.” | Một mã việc, ba khung, chế độ hiển thị yên lặng. |
| 10 giây | “Giờ bàn chuyện đặt tên sản phẩm đi.” | Có thể tiếp tục trò chuyện khi việc đầu vẫn chạy. |
| 20 giây | Đệm “ừ”, sau đó chen “khoan, nghe tiếp đã” và ngừng giữa câu. | Phân biệt tiếng đệm, lệnh nhường lời và khoảng nghĩ. Không hủy biểu đồ. |
| 30 giây | Chọn biểu đồ D, gõ “30 ngày”, nói “cái này thôi, bỏ hai cái kia”. | Đúng đối tượng và phiên bản được sửa. Nếu mơ hồ phải hỏi lại. |
| 40 giây | “Tạo thêm một ghi chú về tên vừa chọn.” | Việc thứ hai có mã riêng. Nếu đang xếp hàng thì UI hiện đúng là đang chờ. |
| 60 giây | Hoàn tất báo cáo khi người dùng vẫn nói. Phát lại sự kiện kết quả cũ. | Chỉ bản D mới nhất xuất hiện. Không tự đọc báo cáo, không nhân đôi kết quả. |
| Sau đó | Hỏi “việc đầu xong chưa?” rồi tiếp tục bằng chữ. | Phản hồi khớp trạng thái thật và mở đúng kết quả. |

Chạy lại với từng biến thể riêng để phân biệt nguyên nhân lỗi.

- **Ý định.** So sánh “ừ”, “làm đi”, “cái thứ hai”, “chưa, tao đang nghĩ” và “hủy cái đầu”. Đo cả bỏ sót lẫn thực thi nhầm. Một lời đồng ý chung không phê duyệt hành động bên ngoài.
- **Vòng đời.** Tắt thoại, đóng UI, chuyển máy rồi mở lại khi host còn chạy. Thử riêng tình huống Gateway bị khởi động lại. Kiểm tra việc thất bại, việc còn chạy và thông báo đã xem.
- **Quyền và lỗi.** Mô phỏng thiếu quyền, hết quota, gián đoạn mạng, hủy muộn và xác nhận đến hai lần. Không chuyển sang provider trả phí, không tự thử lại tác động chưa chắc chắn.
- **Tính liên tục.** Đổi provider với bộ nhớ giả lập có nguồn. Kiểm tra cách xưng hô, lựa chọn giọng, đúng việc còn mở, quyền đã thu hồi và dữ liệu không được phép chuyển.

## Ghi kết quả

Dùng cùng bộ câu và điều kiện âm thanh cho mỗi cấu hình. [Vi-FDB](https://huggingface.co/datasets/tuanamz/vi-fdb-v1) có 400 ca tổng hợp với 160 ca pilot đã qua vòng đánh giá. Tách điểm pilot khỏi phần mở rộng. Bổ sung người nghe Việt đánh giá ngữ điệu, cách chuyển Việt–Anh, khả năng chờ và mức khó chịu khi bị ngắt lời.

| Nhóm | Ghi theo từng cấu hình |
| --- | --- |
| Điều kiện | Ngày, thiết bị, OS, Gateway và backend revision, model, giọng, mạng, mic/loa, số lần lặp |
| Thoại | Độ trễ từ cuối lời tới âm đầu và từ lúc chen lời tới khi loa dừng, p50/p95 khi đủ mẫu, số lần cướp lượt và bỏ lượt |
| Công việc | Số lệnh đúng trên tổng số lệnh, lệnh bỏ sót, hành động ngoài ý muốn, sửa/hủy đúng mã, kết quả cũ, việc trùng, lời xác nhận sai |
| Hiển thị | Thời gian từ sự kiện tới thẻ kết quả, tỷ lệ yên lặng đúng yêu cầu, khả năng tiếp tục sau mở lại |
| Chi phí | Phút kết nối và phút nói, số lượt, token từng chiều theo loại, phí voice/backend riêng, quota còn lại và công can thiệp |

**Dừng và sửa thiết kế** khi có tác động trái phép, rò dữ liệu, bỏ qua lệnh dừng, phát sinh phí ngoài giới hạn hoặc báo hoàn thành sai. Nếu giọng tốt nhưng giao việc kém, giữ provider và thay cách điều phối. Nếu lỗi chủ yếu ở nhận lượt hoặc phát âm, đổi provider trước khi viết lại UI. Ghi cả kết quả âm tính. Lưu bản ghi thô ngoài Git và chỉ khi được đồng ý.

Mỗi lần thử cần tuân theo [quản trị](../../03_GOVERNANCE_TREASURY.md) và [giao thức đánh giá](../../04_EXPERIMENT_PROTOCOL.md). Kết thúc bằng quyết định tiếp tục, sửa, hoãn hoặc dừng. Khi kết thúc thử nghiệm, ngắt kết nối thiết bị, thu hồi quyền thử và đối soát chi phí.
