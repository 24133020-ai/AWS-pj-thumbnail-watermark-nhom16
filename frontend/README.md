# Frontend TV5 — Ảnh Lab

Giao diện HTML/CSS/JavaScript thuần cho phần upload và gallery của đồ án Nhóm 16.

## Chạy thử

Mở `index.html` trên trình duyệt. Ứng dụng chạy ở chế độ demo mặc định, dùng dữ liệu minh họa và cho phép kéo thả ảnh JPG, PNG hoặc WebP (tối đa 10 MB mỗi ảnh). Không cần cài package hay build.

## Nối API của nhóm

Trong `config.js`, đặt:

```js
window.APP_CONFIG = {
  API_BASE_URL: "https://<api-id>.execute-api.us-east-1.amazonaws.com",
  USE_MOCK: false,
  POLL_INTERVAL_MS: 2000,
};
```

Frontend gọi `POST /upload-url` với `{ fileName, contentType, fileSize }`, sau đó `PUT` file trực tiếp tới `uploadUrl` với header `Content-Type` đúng MIME type. Gallery đọc `GET /images` và polling mỗi 2 giây khi còn ảnh `PENDING` hoặc `PROCESSING`.

`GET /images` cần trả `{ items: [...] }` theo hợp đồng nhóm, gồm `imageId`, `fileName`, `status`, `originalSize`, `thumbSize`, `mediumSize`, `hdSize`, `thumbUrl`, `mediumUrl`, `hdUrl` và `createdAt` (các trường thống kê có thể chưa có khi đang xử lý). API Gateway cần bật CORS; Source S3 bucket cũng cần cho phép PUT từ origin đang chạy giao diện.

## Chức năng hiện có

- Chọn nhiều ảnh hoặc kéo thả; kiểm tra định dạng và giới hạn 10 MB.
- Danh sách upload và trạng thái `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`.
- Gallery có tìm kiếm, lọc trạng thái, chọn ảnh nhỏ/vừa/HD, xem trước và so sánh dung lượng.
- Giao diện responsive cho màn hình laptop và điện thoại.
- Tất cả dữ liệu minh họa được tạo ở trình duyệt; ảnh người dùng chọn không tải lên đâu khi `USE_MOCK: true`.
