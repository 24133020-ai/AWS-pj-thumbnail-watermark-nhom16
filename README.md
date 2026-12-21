# Nhóm 16 — Tự động tạo thumbnail và watermark trên AWS

Dự án môn Điện toán đám mây xây dựng quy trình tải ảnh lên, tạo ba phiên bản WebP có watermark, lưu metadata và hiển thị kết quả trong thư viện web.

## Luồng xử lý

```text
Frontend
  └─ POST /upload-url ──> API Gateway ──> Lambda getUploadUrl
       └─ PUT ảnh bằng pre-signed URL ──> S3 Source (uploads/)
            └─ S3 Event ──> SQS ImageProcessQueue ──> Lambda processImage
                 ├─ đọc ảnh và watermark bằng Pillow
                 ├─ tạo thumb / medium / HD WebP
                 ├─ ghi kết quả vào S3 Output (processed/{imageId}/)
                 └─ cập nhật ImagesMetadata trong DynamoDB
Frontend ── GET /images ──> API Gateway ──> Lambda listImages
```

Luồng ghép cuối dùng SQS/DLQ để đệm tải và giữ thông điệp xử lý lỗi; worker cũng nhận S3 event trực tiếp để kiểm tra bước đầu. Frontend có chế độ demo giả lập mặc định, không cần AWS.

## Cấu trúc repo

| Thư mục | Nội dung |
| --- | --- |
| [`frontend/`](frontend/README.md) | Giao diện upload, trạng thái và gallery ảnh |
| [`backend/`](backend/README.md) | Các Lambda cấp URL, liệt kê ảnh và xử lý ảnh |
| [`infra/`](infra/README.md) | Cấu hình CORS cho hai S3 bucket |
| [`scaling_tests/`](scaling_tests/README.md) | Script tải đồng thời và chính sách S3 gửi thông điệp vào SQS |

## Chạy demo giao diện

Mở `frontend/index.html` bằng Chrome/Edge. Hoặc từ thư mục repo chạy:

```bash
cd frontend
python -m http.server 8000
```

Mở <http://localhost:8000>. Mặc định `frontend/config.js` đặt `USE_MOCK: true`; dữ liệu và trạng thái xử lý được giả lập trong trình duyệt, ảnh không được tải lên AWS. Xem [hướng dẫn frontend](frontend/README.md) để nối API thật.

## Kiểm tra xử lý ảnh cục bộ

Cần Python, Pillow và boto3 trong môi trường phát triển. Từ thư mục gốc repo chạy:

```bash
python backend/image_processor/test_local.py
```

Bài kiểm tra tạo mẫu ngang/dọc, PNG trong suốt, PNG 4K trên 5 MB và ảnh hỏng; kiểm tra ba kích thước, WebP, watermark, parsing S3/SQS và nhánh lỗi. AWS được mock, nên bài này không xác nhận quyền IAM, Lambda Layer hay tài nguyên AWS thật.

## Cấu hình AWS theo kế hoạch nhóm

- Region: `us-east-1`.
- S3 Source: `img-proc-source-nhom16-2026-v2` (ảnh gốc trong `uploads/`).
- S3 Output: `img-proc-output-nhom16-2026-2` (các bản trong `processed/{imageId}/`).
- DynamoDB: `ImagesMetadata`, partition key `imageId` kiểu String.
- Lambda: `getUploadUrl`, `listImages`, `processImage`; role hiện có `LabRole` theo quy định Learner Lab.
- Pillow Layer: xem [`backend/layers/README.md`](backend/layers/README.md); file ZIP có sẵn trong `backend/layers/`.

Tên, ID API Gateway, trạng thái deploy và cấu hình thật phải được xác nhận trong tài khoản AWS của nhóm; repo không chứa thông tin đăng nhập hay endpoint API đã deploy.

## Tài liệu theo phần

- [Frontend](frontend/README.md)
- [Backend và Lambda](backend/README.md)
- [Hạ tầng/CORS](infra/README.md)
- [Kiểm thử tải và SQS](scaling_tests/README.md)
