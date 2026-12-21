# Frontend — Ảnh Lab

Giao diện HTML/CSS/JavaScript thuần cho tải ảnh và xem gallery. Không cần npm, bước build hay thư viện ngoài.

## Chạy demo giả lập

Mở `index.html` bằng Chrome/Edge hoặc chạy server tĩnh từ thư mục frontend:

```bash
python -m http.server 8000
```

Mở <http://localhost:8000>. `config.js` mặc định đặt `USE_MOCK: true`, nên trang dùng sáu ảnh minh họa; khi chọn ảnh, giao diện mô phỏng tiến trình xử lý tại trình duyệt. Ảnh được chọn không gửi lên AWS trong chế độ này.

## Chạy với API thật

Sau khi TV2 cung cấp API Gateway Invoke URL và backend đã triển khai, sửa `config.js`:

```js
window.APP_CONFIG = {
  API_BASE_URL: "https://<api-id>.execute-api.us-east-1.amazonaws.com",
  USE_MOCK: false,
  POLL_INTERVAL_MS: 2000,
};
```

Không thêm dấu `/` cuối URL. Frontend dùng luồng:

1. `POST /upload-url` với `{ fileName, contentType, fileSize }`.
2. Nhận `imageId`, `originalKey`, `uploadUrl`, rồi PUT ảnh thẳng lên S3 với `Content-Type` trùng MIME type.
3. Gọi `GET /images`; polling mỗi 2 giây khi có ảnh `PENDING` hoặc `PROCESSING`.
4. Khi `COMPLETED`, hiện thumb/medium/HD, dung lượng WebP, phần trăm tiết kiệm và thời gian xử lý.

API `GET /images` trả `{ "items": [...] }`. Mỗi item cần có `imageId`, `fileName`, `status`, `originalSize`, `createdAt`; item hoàn tất còn có `thumbUrl`, `mediumUrl`, `hdUrl`, `thumbSize`, `mediumSize`, `hdSize`, `processingTimeMs`. Trường kết quả có thể chưa có khi ảnh đang xử lý.

## Tính năng giao diện

- Chọn nhiều ảnh hoặc kéo thả; chỉ nhận JPG/JPEG, PNG, WebP, tối đa 10 MB mỗi ảnh.
- Thanh tiến trình theo file và trạng thái `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`.
- Tìm kiếm, lọc trạng thái, chuyển thumb/medium/HD, xem ảnh lớn và tải kết quả.
- Hiển thị dung lượng gốc/WebP và phần trăm tiết kiệm theo biến thể đang chọn.
- Bố cục thích ứng laptop và điện thoại.

## Nếu upload thật bị lỗi

- API Gateway cần bật CORS cho origin frontend và cho `POST`, `GET`, `OPTIONS` cùng header `Content-Type`.
- S3 Source bucket cần CORS cho `PUT` từ origin frontend và header cần thiết.
- URL output trong gallery là pre-signed GET URL theo phương án nhóm dùng khi CloudFront không khả dụng.
- Mở DevTools (`F12`) → **Console** và **Network** để xem request nào lỗi. `config.js` không được để API URL trống khi `USE_MOCK: false`.

## File chính

- `index.html`: cấu trúc trang và các vùng upload/gallery.
- `style.css`: giao diện responsive.
- `app.js`: mock, kiểm tra file, upload API/S3, polling và render.
- `config.js`: API URL và công tắc mock.
- `HUONG_DAN_TV5.md`: ghi chú trình bày và minh chứng của TV5.
