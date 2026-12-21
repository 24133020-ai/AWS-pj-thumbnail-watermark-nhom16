# Infra — cấu hình S3 và các điều kiện tích hợp

Thư mục này chứa cấu hình CORS JSON cho hai bucket. Chúng là file cấu hình để áp dụng trong AWS Console/CLI, không tự tạo hoặc deploy tài nguyên.

## Tệp cấu hình

- `s3-cors-source.json`: cho phép trình duyệt PUT ảnh gốc lên Source bucket và các method được ghi trong JSON.
- `s3-cors-output.json`: cho phép GET/HEAD ảnh kết quả từ Output bucket.

Trong AWS Console: mở bucket → **Permissions → Cross-origin resource sharing (CORS)** → dán nội dung JSON tương ứng → lưu.

## Bucket và key theo quy ước nhóm

- Source: `img-proc-source-nhom16-2026-v2`, giữ private, bật Block Public Access; ảnh gốc dùng `uploads/{imageId}.{ext}`.
- Output: `img-proc-output-nhom16-2026-v2`, giữ private; ba file nằm dưới `processed/{imageId}/`.
- Toàn bộ dịch vụ dùng `us-east-1` theo kế hoạch nhóm.
- Gallery nhận pre-signed GET URL; không cần public bucket để hiển thị ảnh.

## Kiểm tra trước demo thật

1. API Gateway bật CORS cho `POST /upload-url` và `GET /images`, gồm `OPTIONS` và header `Content-Type`.
2. CORS Source bucket cho phép origin trang web demo, method `PUT` và header ký trong pre-signed URL.
3. CORS Output chỉ cần cho phép `GET`/`HEAD` từ frontend khi cách truy cập yêu cầu CORS.
4. Thay `AllowedOrigins: ["*"]` trong file mẫu bằng origin frontend cụ thể trước khi dùng production/demo có dữ liệu thật; không mở public access của bucket.
5. Kiểm tra Lambda role có quyền S3/DynamoDB tương ứng và không tạo vòng lặp: notification chỉ từ Source bucket/prefix `uploads/`, output ở bucket riêng.

Nhóm phân công TV1 quản lý hạ tầng tích hợp. Phối hợp TV1 trước khi thay đổi bucket, event notification, policy hoặc tài nguyên trong Lab Chính.
