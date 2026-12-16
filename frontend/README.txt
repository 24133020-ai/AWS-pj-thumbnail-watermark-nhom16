TV5 — Giao diện Web Upload và Gallery

Mở index.html bằng Chrome/Edge để chạy thử. Mặc định config.js bật USE_MOCK, nên có dữ liệu minh họa và không gửi ảnh người dùng lên mạng.

Khi API Gateway đã sẵn sàng, sửa config.js: thay API_BASE_URL bằng Invoke URL, đặt USE_MOCK: false. Frontend gọi POST /upload-url để lấy pre-signed PUT URL, upload ảnh trực tiếp lên S3 rồi gọi GET /images để cập nhật trạng thái và hiển thị thumbUrl, mediumUrl, hdUrl. Nhóm dùng pre-signed GET URL cho ảnh Output vì CloudFront bị chặn trong Learner Lab.

Xem HUONG_DAN_TV5.md để biết chi tiết luồng upload, cấu hình CORS, cách trình bày và các ảnh minh chứng nên chụp.
