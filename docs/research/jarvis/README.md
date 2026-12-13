# JARVIS-01 · Trò chuyện trong lúc Archimedes làm việc

**13/12/2026 · Đề xuất nghiên cứu sản phẩm · Chưa thử trên thiết bị**

[Danh mục](../README.md) · [Đối chiếu công nghệ và chi phí](evidence.md) · [Kịch bản kiểm chứng](evaluation.md)

## Trải nghiệm cần đạt

Một người đang phân tích biểu đồ nhờ trợ lý so sánh ba khung thời gian. Trong lúc biểu đồ được dựng, người đó chuyển sang bàn một ý tưởng sản phẩm, gõ thêm một ghi chú rồi chỉ vào biểu đồ thứ hai và yêu cầu đổi phạm vi. Khi báo cáo xong, họ muốn xem kết quả trên màn hình và tiếp tục câu chuyện. Trợ lý chỉ nói về báo cáo khi được hỏi hoặc khi có lý do đã thống nhất để chen lời.

Tình huống trên là ví dụ dựng lại. Tiêu chí thành công là người dùng có thể đổi chủ đề, chen lời và sửa việc đang chạy mà vẫn biết hệ thống đang làm gì. Một lời đáp trôi chảy chưa chứng minh công việc đã bắt đầu.

## Ưu tiên của người dùng

1. **Hội thoại trước.** Tiếng Việt tự nhiên, có thể xen tiếng Anh, ngập ngừng, nói đè, đệm “ừ”, ngắt lời và nghĩ thành tiếng. Ưu tiên mô hình nghe và phát giọng trực tiếp, có thể tiếp tục nghe khi đang nói. Bản chép lời có thể hỗ trợ hiển thị và tìm lại ngữ cảnh.
2. **Bốn hoạt động độc lập.** Nói chuyện, suy luận, thực thi và hiển thị có nhịp riêng. Người dùng vẫn gõ, chạm, mở tài liệu hoặc xem tiến độ khi micro hoạt động. Công việc đủ điều kiện tiếp tục sau khi cuộc gọi kết thúc.
3. **Tận dụng thiết bị và dịch vụ sẵn có.** Ưu tiên model online, thử trong hạn mức miễn phí, không phụ thuộc vào việc lấy luồng âm thanh hoặc thông tin xác thực từ ứng dụng tiêu dùng. Có thể bấm mở phiên thủ công trong MVP.
4. **Giao diện điện ảnh để sau.** Mỗi đối tượng trên màn hình phải giúp người dùng hiểu, điều khiển hoặc kiểm tra công việc. Phong cách đề xuất là nền indigo, điểm nhấn hổ phách, IBM Plex Mono, chuyển động phản ánh trạng thái thật. Duy trì chế độ ít chuyển động và văn bản dễ đọc.

## Hướng sản phẩm

Archimedes giữ mục tiêu, công việc và lịch sử có nguồn. Jarvis là tên làm việc cho lớp giao tiếp bằng lời, chữ, hình và thao tác. Về dài hạn, đổi giọng, đổi nhà cung cấp, đổi máy hoặc đổi runtime vẫn phải tìm lại đúng người dùng, việc đang dang dở, lựa chọn giao tiếp và giới hạn quyền. Kiểm chứng điều này bằng bài thử chuyển phiên và thay nhà cung cấp.

Hướng này tiếp nối [đề xuất độc lập kiến trúc](../../06_DECISIONS.md) và [nghiên cứu bảo tồn mã nguồn](../../PRESERVATION.md). Có thể tái sử dụng lớp giao tiếp cho các sản phẩm AIPS nếu chứng minh được tính liên tục, chi phí và quyền riêng tư. Phạm vi hiện tại chỉ gồm nghiên cứu một trợ lý cá nhân.

## Kiến trúc đề xuất

```mermaid
flowchart TD
    A["Pixel 3 hoặc tablet"] <-->|"Âm thanh hai chiều"| G["Gateway trên MacBook"]
    U["Màn hình, chữ và thao tác"] <-->|"Sự kiện và trạng thái"| G
    G <-->|"Audio trực tiếp"| V["Nhà cung cấp voice"]
    G <-->|"Mã việc và tiến độ"| T["Bộ điều phối công việc"]
    T <-->|"ACP"| H["Hermes / Archimedes"]
    H <--> W["Công cụ được cấp quyền"]
    T <--> S["Trạng thái và kết quả"]
    G <--> M["Ngữ cảnh được phép dùng"]
```

- **Tablet** là nơi thử màn hình chính, ưu tiên Redmi Pad 7 theo tên thiết bị dự kiến. **Pixel 3** là điểm tương tác di động thứ hai. Xác minh model máy, Android, loa, mic, khả năng khử vọng trước khi chọn máy chính. Ban đầu mỗi lần chỉ một máy giữ micro.
- **MacBook** chạy Gateway và backend thử nghiệm. Camera là phần mở rộng tùy chọn, bắt đầu bằng một ảnh theo yêu cầu. Thử quan sát liên tục sau khi xác minh quyền, độ trễ và chi phí.
- **Cloud** nhận tối thiểu dữ liệu cần cho từng tác vụ. Model voice xử lý nhịp giao tiếp. Backend có thể dùng provider riêng. Chỉ chuyển phần ngữ cảnh được phép cho từng bên.
- **Giao diện** nhận sự kiện từ bộ điều phối. Trạng thái đang nghe, đang nói, có việc đang chạy và cần phê duyệt có thể cùng tồn tại. Để hiểu “cái thứ hai”, chuyển mã đối tượng, phiên bản và lựa chọn tại thời điểm phát ngôn. Nếu hai đối tượng cùng phù hợp, hỏi lại.

## Quy ước hành vi cần thử

| Sự kiện | Xử lý đề xuất | Bằng chứng cho người dùng |
| --- | --- | --- |
| Bắt đầu việc | Tạo mã việc và lưu yêu cầu trước khi xác nhận | Thẻ công việc hiện đúng mã và trạng thái chờ hoặc chạy |
| Chen lời hay chuyển chủ đề | Dừng phát câu đang nói khi bị ngắt, giữ công việc hiện tại | Thẻ vẫn cập nhật khi trò chuyện tiếp |
| Sửa yêu cầu bằng giọng hoặc chữ | Gắn thay đổi vào đúng việc và tăng phiên bản. Nếu backend không hỗ trợ sửa giữa chừng, báo rõ và xin chọn cách xử lý | Kết quả cũ không ghi đè yêu cầu mới |
| Yêu cầu hủy việc | Hủy đúng mã, chờ backend xác nhận | Phân biệt đang hủy, đã hủy và chưa xác định |
| Xong việc | Lưu kết quả dù người dùng đang nói | Chọn hiển thị yên lặng, báo lúc rảnh hoặc chen lời theo ưu tiên đã cho phép |
| Tắt thoại hoặc đóng UI | Nhả micro. Việc được phép có thể tiếp tục trên host còn chạy | Mở lại xem được trạng thái và kết quả, tránh tạo bản sao |
| Mất kết nối hoặc host khởi động lại | Đối soát trạng thái trước khi tiếp tục. Giữ trạng thái chưa rõ khi thiếu bằng chứng | Hiện lý do, cho phép người dùng quyết định việc phục hồi |
| Thu hồi quyền hoặc dừng hệ thống | Ưu tiên lệnh dừng của người vận hành trên mọi kênh. Chặn hành động mới | Xác nhận phần đã dừng và phần chưa thể xác minh |

## Ai quyết định một câu nói là lệnh?

**Phương án A** dùng cơ chế chuyển việc của Qwen Audio Agent. Mô hình thoại trả lời trực tiếp hoặc gọi công cụ chuyển mục tiêu sang backend. Ưu điểm là ít lần gọi model phụ. Rủi ro là bỏ sót câu ngắn và nhầm lời bàn bạc thành hành động.

**Phương án B** học từ True Jarvis 2.0. Một model khác đọc diễn biến hội thoại để nhận diện yêu cầu và các lần sửa. Cách này tăng chi phí, độ trễ ra quyết định và phạm vi tiếp xúc dữ liệu. Chỉ thử với dữ liệu giả hoặc ngữ cảnh được phép chia sẻ.

**Đề xuất thử A trước.** Nếu bỏ sót lệnh, thử B ở chế độ chỉ dự đoán, đối chiếu với nhãn người dùng. Duy trì một nơi duy nhất được tạo việc, đối chiếu mã lượt và mã việc để chống trùng. Lời hứa của model chỉ là dấu hiệu cần kiểm tra. Quyền thực thi phải đến từ người dùng và chính sách hiện hành.

## Ranh giới

Phiên thoại, ký ức gợi ý và câu xác nhận mơ hồ không cấp quyền cho tác động bên ngoài. Giữ quyền phê duyệt theo đúng hành động và phiên bản, bao gồm quyền thu hồi. Tách hồ sơ thử nghiệm, không dùng dữ liệu công việc thật. Không có kết nối production, thay đổi HeartBeat, khả năng giao dịch hoặc phát hành nào được cấp qua tài liệu này.

**Quyết định tiếp theo** là liệu chất lượng thoại và độ tin cậy khi giao việc có đủ để đầu tư vào client riêng. Xem [bài thử và tiêu chí dừng](evaluation.md).
