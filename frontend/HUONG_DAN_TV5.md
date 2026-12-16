# Hướng dẫn phần TV5 — Giao diện Upload và Gallery

## 1. Chạy giao diện

Mở `index.html` bằng Chrome hoặc Edge. Giao diện hiện có dữ liệu minh họa nên có thể xem thư viện ngay. Thử bấm **Tải ảnh lên** hoặc kéo nhiều ảnh vào vùng tải lên để xem trạng thái và thanh tiến độ. Chế độ demo chỉ đọc ảnh trong trình duyệt, không gửi ảnh đi đâu.

## 2. Các file trong phần frontend

- `index.html`: khung trang, khu vực tải ảnh, bộ lọc, gallery và cửa sổ xem ảnh.
- `style.css`: màu sắc, bố cục và cách giao diện đổi theo kích thước màn hình.
- `app.js`: chọn/kéo thả ảnh, kiểm tra định dạng/dung lượng, gọi API, cập nhật trạng thái, tìm kiếm và chọn phiên bản ảnh.
- `config.js`: địa chỉ API và công tắc dữ liệu giả.

## 3. Khi backend đã sẵn sàng

Mở `config.js`, thay `API_BASE_URL` bằng Invoke URL API Gateway của TV2 và đặt `USE_MOCK: false`:

```js
window.APP_CONFIG = {
  API_BASE_URL: "https://<api-id>.execute-api.us-east-1.amazonaws.com",
  USE_MOCK: false,
  POLL_INTERVAL_MS: 2000,
};
```

Luồng upload gồm hai bước:

1. Trình duyệt gửi `POST /upload-url` với tên file, MIME type và dung lượng.
2. Backend trả pre-signed URL; trình duyệt dùng `PUT` để tải file thẳng lên S3. Ảnh không đi xuyên qua API Gateway.

Gallery gọi `GET /images`. Khi còn ảnh `PENDING` hoặc `PROCESSING`, trang tự hỏi lại sau mỗi 2 giây. Backend trả các trường `thumbUrl`, `mediumUrl`, `hdUrl` và kích thước tương ứng theo hợp đồng trong kế hoạch nhóm.

## 4. Cấu hình cần phối hợp với TV2

- API Gateway bật CORS cho địa chỉ host frontend.
- S3 Source bucket cho phép CORS `PUT` từ địa chỉ frontend.
- API `POST /upload-url` trả `uploadUrl`, `imageId`, `originalKey`.
- API `GET /images` trả JSON dạng `{ "items": [...] }`.
- URL ảnh Output phải là pre-signed GET URL vì nhóm đã xác nhận Learner Lab không cấp quyền CloudFront.

Nếu trình duyệt báo CORS, mở Developer Tools bằng `F12`, xem tab **Console** và **Network** để phân biệt lỗi từ API Gateway hay S3. Địa chỉ frontend phải nằm trong danh sách AllowedOrigins của cả hai nơi.

## 5. Gợi ý thuyết trình/vấn đáp

- Vì sao xin URL trước rồi mới tải ảnh? API Gateway chỉ xử lý metadata; trình duyệt tải file trực tiếp lên S3 bằng URL có thời hạn.
- Vì sao polling? Lambda xử lý ảnh bất đồng bộ; giao diện cần hỏi lại trạng thái cho tới khi ảnh xong.
- Vì sao có `USE_MOCK`? TV5 có thể hoàn thiện giao diện trước khi backend/API thật được ghép.
- Tỷ lệ tiết kiệm đang hiển thị theo ảnh HD: `(originalSize - hdSize) / originalSize × 100%`.

## 6. Minh chứng nên chụp

1. Trang thư viện ở chế độ demo.
2. Kéo thả nhiều ảnh và trạng thái upload.
3. Gallery sau khi hoàn tất, lần lượt chọn Nhỏ, Vừa và HD.
4. Giao diện ở chiều rộng điện thoại.
5. Khi ghép API thật: Network có `POST /upload-url`, `PUT` S3 và `GET /images`; gallery hiển thị URL ảnh đã xử lý.
