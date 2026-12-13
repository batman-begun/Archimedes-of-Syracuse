# JARVIS-01 · Lựa chọn công nghệ và bằng chứng

[Ý tưởng](README.md) · [Bài thử](evaluation.md) · Đối chiếu ngày 13/12/2026

Đã xem tài liệu, báo cáo và một phần mã nguồn công khai. Các con số của nhà cung cấp cần kiểm tra lại trong vùng và tài khoản thực tế. Chưa đo giọng Việt, latency, độ ổn định, chi phí mỗi phiên hay khả năng phối hợp trên máy thật.

## Vì sao thử Qwen Audio Agent trước?

[Qwen Audio Agent](https://github.com/QwenAudio/qwen-audio-agent) là framework điều phối mã nguồn mở Apache-2.0. [Báo cáo kỹ thuật của Alibaba](https://arxiv.org/abs/2609.25195) tách cuộc hội thoại, thực thi và thời điểm trả kết quả. Đây là điểm gần nhất với mục tiêu trải nghiệm. Kết quả do nhóm tác giả đo trong bối cảnh khác chưa trả lời được câu hỏi về tiếng Việt.

Mốc tham chiếu để tái kiểm tra là [source bd84aa77](https://github.com/QwenAudio/qwen-audio-agent/blob/bd84aa77ff93203becf548d93642868ed10d6246/README.md), [package 2.2.0](https://github.com/QwenAudio/qwen-audio-agent/blob/bd84aa77ff93203becf548d93642868ed10d6246/package.json). Mốc này không thay đổi các dependency của Archimedes.

| Hạng mục | Bằng chứng và giới hạn |
| --- | --- |
| Điều phối | [Kiến trúc](https://github.com/QwenAudio/qwen-audio-agent/blob/bd84aa77ff93203becf548d93642868ed10d6246/docs/architecture/deep-dive.md) và [TaskOperations](https://github.com/QwenAudio/qwen-audio-agent/blob/bd84aa77ff93203becf548d93642868ed10d6246/server/src/orchestration/task-operations.mjs) tách tạo, sửa và hủy việc. `spawn_thinking` trả quyền điều khiển sớm. Mặc định chỉ nhận một việc đang chạy toàn cục và một việc cho mỗi chủ sở hữu. Việc khác có thể xếp hàng. Chạy nhiều phiên con đồng thời còn tùy adapter. |
| Trả kết quả | Gateway theo dõi tiến độ và trạng thái thông báo. Có thể tùy biến cách báo qua `taskAnnouncementFactory`. Chế độ chỉ hiện trên màn hình cần kiểm thử riêng. Đóng UI khác với khởi động lại Gateway. Khi Gateway khởi động lại, việc xếp hàng và việc chạy trực tiếp có thể bị đánh dấu thất bại. |
| Hermes | [Cấu hình backend](https://github.com/QwenAudio/qwen-audio-agent/blob/bd84aa77ff93203becf548d93642868ed10d6246/docs/backends/configuration.md) dùng `AGENT_PROTOCOL=hermes`, `QWEN_AUDIO_AGENT_BACKEND_PERMISSION_MODE=native` và `hermes acp`. [Pin của Archimedes](../../../dependencies.lock.json) là Hermes 0.23.5. [Tài liệu ACP ở đúng pin](https://github.com/NousResearch/hermes-agent/blob/a428f5344f777ccafe389c79d5b09384abef1437/website/docs/user-guide/features/acp.md) có `hermes acp --check`. Vẫn cần xác minh profile, quyền, model, xử lý yêu cầu cấp phép và sửa việc. Chế độ native không tự bảo đảm an toàn cho mọi công cụ. |
| Android | [Hướng dẫn mobile](https://github.com/QwenAudio/qwen-audio-agent/blob/bd84aa77ff93203becf548d93642868ed10d6246/docs/getting-started/mobile.md) và [workflow](https://github.com/QwenAudio/qwen-audio-agent/blob/bd84aa77ff93203becf548d93642868ed10d6246/.github/workflows/mobile.yml) mô tả artifact `mobile-android-debug-apk`. Có thể dùng bản Actions cùng revision với Gateway nếu còn hiệu lực, tránh tải toàn repo và Android SDK xuống máy. Đây là build thử nghiệm. Chưa xác nhận artifact còn tải được. |
| Vùng dịch vụ | [Adapter Omni](https://github.com/QwenAudio/qwen-audio-agent/blob/bd84aa77ff93203becf548d93642868ed10d6246/docs/voice-frontends/qwen-omni-realtime.md) có ví dụ Beijing. Khi dùng Singapore, cần endpoint theo workspace và key cùng vùng theo [tài liệu quốc tế](https://www.alibabacloud.com/help/en/model-studio/realtime). Xác minh đường truyền qua Gateway trước khi thử trực tiếp WebRTC. |

## Model hội thoại

**Thử đầu tiên** với `qwen3.8-omni-flash-realtime` tại Singapore, chọn giọng `Hana`. Đây là lựa chọn có dữ liệu rõ về API, giọng Việt và quota thử. [Hướng dẫn realtime](https://www.alibabacloud.com/help/en/model-studio/realtime) mô tả full-duplex, WebSocket/WebRTC, phân biệt lượt theo ngữ nghĩa, gọi công cụ và hình ảnh. [Danh sách giọng](https://www.alibabacloud.com/help/en/model-studio/omni-voice-list) có tiếng Việt. Khả năng ngắt lời tự nhiên khi nói nhanh hoặc xen thuật ngữ Anh vẫn là giả thuyết.

| Phương án | Lý do giữ lại hoặc tạm hoãn |
| --- | --- |
| [Qwen Audio 3.1 Live](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/qwen-audio-3-1-live) | Có cơ chế ủy thác trong lúc hội thoại và tùy chọn để ứng dụng xử lý việc. Tính tiền theo thời gian kết nối, kể cả khi im lặng. Cần xác minh giọng Việt và quyền truy cập. |
| [ByteDance SeedDuplex 3.0](https://docs.volcengine.com/docs/doubao-voice/access-must-read?lang=zh) và [StepAudio 3](https://github.com/QwenAudio/qwen-audio-agent/blob/bd84aa77ff93203becf548d93642868ed10d6246/README.md) | Có trong danh mục frontend của framework. Cần kiểm tra API quốc tế, ngôn ngữ, chi phí và khả năng phối hợp công cụ của từng model. |
| [MiniCPM-o 4.5](https://github.com/OpenBMB/MiniCPM-o-Demo) | Tham khảo full-duplex có thị giác và khả năng tự host. Adapter Qwen tại mốc khảo sát chưa có tool calling cho model này. Chưa đo tài nguyên và tiếng Việt. |
| [Grok Voice](https://docs.grok.com/developers/model-capabilities/audio/speech-to-speech) | Có tiếng Việt. [Giá tham khảo](https://grok.com/product/api/voice) 0,08 USD/phút tương đương 4,80 USD/giờ thoại, vượt mục tiêu thử miễn phí. |
| [GPT-Live](https://developers.openai.com/api/docs/guides/live) | Tham chiếu cách hội thoại và backend cùng làm việc. [GPT-Live-1.1](https://developers.openai.com/api/docs/models/gpt-live-1.1) công bố 0,05 USD/phút hoạt động, tức 3 USD/giờ, chưa gồm backend. |
| [Gemini Live](https://aistudio.google.com/docs/live-api/capabilities) | API chính thức là lựa chọn đối chứng. 3.8 Live hỗ trợ gọi hàm bất đồng bộ và lập lịch trả kết quả. Kiểm tra [hạn mức và sử dụng dữ liệu](https://aistudio.google.com/docs/pricing) trước khi thử. |

### Phạm vi của tài khoản tiêu dùng

Đề xuất ban đầu muốn tận dụng Plus để giảm chi phí. [Voice trong Work](https://help.openai.com/en/articles/20001274-chatgpt-voice) có thể dùng làm chuẩn trải nghiệm. [Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations) cho phép một số yêu cầu Responses đủ điều kiện, nhưng luồng này không hỗ trợ đầu vào audio/video. [Quyền dùng gói](https://help.openai.com/en/articles/20001542-using-your-chatgpt-plan-in-other-apps-and-sites) cũng không tự chuyển memory hoặc lịch sử. Bỏ phương án lấy session, cookie hay luồng voice nội bộ của ChatGPT/Gemini. API chính thức và quyền dùng ứng dụng là hai bề mặt riêng.

### Kiểm soát chi phí Qwen

[Bảng giá model](https://www.alibabacloud.com/help/en/model-studio/qwen3-8-omni-flash-realtime) tại Singapore ghi mức USD trên một triệu token như sau.

| Chiều | Audio | Text |
| --- | ---: | ---: |
| Vào | 0,93 | 0,23 |
| Ra | 1,87 | 0,70 |

Quota thử được công bố là 1 triệu token trong 90 ngày cho tài khoản đủ điều kiện tại Singapore. [Free Quota Only](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/new-free-quota) mặc định tắt. Kiểm tra số dư, ngày hết hạn và bật giới hạn đúng model trước phiên có mạng. Khi không xác minh được giới hạn, giữ bài thử ngoại tuyến. Kiểm soát riêng phí backend, dịch vụ phụ và hạ tầng.

Tài liệu realtime nêu lịch sử còn trong cửa sổ được tính lại khi model trả lời. Đầu ra thoại còn tính cả phần chữ tương ứng. Giới hạn lịch sử audio 100 lượt hoặc 600 giây tích lũy không phải giới hạn thời lượng cuộc gọi. Đo usage từng lượt và đối chiếu dashboard cho các phiên ngắn, dài và cùng thời lượng nhưng số lượt khác nhau. Chỉ ước tính chi phí sử dụng hàng ngày sau khi đã đo.

## Tự xây kênh thoại với Nemotron

- [Nemotron 3 Super](https://build.nvidia.com/nvidia/nemotron-3-super-120b-a12b) nhận và trả text. Có thể thử làm backend lập kế hoạch và gọi công cụ. [Endpoint miễn phí](https://openrouter.ai/nvidia/nemotron-3-super-120b-a12b:free) có điều kiện dữ liệu và giới hạn riêng. Chỉ dùng tình huống giả lập, không gửi giọng thật, bí mật hay hồ sơ cá nhân.
- [Nemotron 3 Nano Omni](https://build.nvidia.com/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning/modelcard) nhận audio nhưng trả text. Cần bộ sinh tiếng nói riêng.
- [NemotronLabs VoiceChat 11B](https://huggingface.co/nvidia/NVIDIA-NemotronLabs-VoiceChat-11B) có [kiến trúc full-duplex và gọi công cụ](https://arxiv.org/abs/2609.21967). [Nhóm phát triển xác nhận tiếng Anh](https://huggingface.co/nvidia/NVIDIA-NemotronLabs-VoiceChat-11B/discussions/6). Chưa xác minh endpoint miễn phí hay chất lượng tiếng Việt.

Có thể tự ráp ASR streaming → LLM → TTS streaming làm mẫu đối chứng. Cần đo độ trễ nối tầng, khả năng dừng phát, khử vọng, cách nhận lượt và mất sắc thái. Để tạo hẳn model thoại từ LLM text còn cần bộ mã hóa âm thanh, bộ sinh giọng và huấn luyện phối hợp. Ưu tiên tự làm phần quản lý ngữ cảnh, điều phối và hiển thị trước.

## Đối chiếu cách xây dựng

- [True Jarvis v1](https://github.com/magomed-esendirov/true-jarvis) và [v2](https://github.com/magomed-esendirov/true-jarvis-2.0) mô tả hai cách nhận diện lệnh. Tác giả báo tỷ lệ chuyển việc 14% với phát ngôn dưới 5 giây và 92% với phát ngôn trên 20 giây ở v1. Đây là quan sát của một triển khai. Tỷ lệ chuyển việc không đo trực tiếp tỷ lệ bỏ sót lệnh thật.
- [LiveKit Agents](https://docs.livekit.io/agents/logic/tools/async/) có công cụ bất đồng bộ và [Android starter](https://github.com/livekit-examples/agent-starter-android). Xem xét nếu cần chủ động điều khiển audio và UI Android.
- [TEN Framework](https://github.com/TEN-framework/ten-framework/tree/main/ai_agents/agents/examples/voice-assistant-realtime) minh họa cách thay module voice. Giữ làm phương án dự phòng nếu phải tự xây Gateway.
- [Joi-Bench-Task](https://arxiv.org/abs/2611.12118) gợi ý đo riêng khả năng đổi yêu cầu và xử lý gián đoạn. [Vi-FDB](https://huggingface.co/datasets/tuanamz/vi-fdb-v1) cung cấp tình huống kiểm tra cách trao lượt tiếng Việt. Kết quả ở benchmark khác không thay thế thử nghiệm end-to-end của Archimedes.
