# Backend — API và xử lý ảnh

Backend gồm các Lambda Python kết nối API Gateway, S3 và DynamoDB. Các hàm lấy tên bucket/bảng từ biến môi trường; thông tin đăng nhập AWS do execution role cung cấp, không lưu trong repo.

## Các Lambda

| Thư mục | Hàm | Nhiệm vụ |
| --- | --- | --- |
| `api_upload/` | `getUploadUrl` | Kiểm tra tên, MIME type, kích thước; ghi metadata `PENDING`; trả pre-signed PUT URL cho Source bucket. |
| `api_gallery/` | `listImages` và tùy chọn xóa | Đọc `ImagesMetadata`, tạo pre-signed GET URL cho ba ảnh đã xong; hỗ trợ DELETE nếu API Gateway cấu hình route đó. |
| `image_processor/` | `processImage` | Nhận S3 event trực tiếp hoặc S3 event bọc trong SQS; xử lý ảnh, lưu WebP và cập nhật trạng thái/metadata. |
| `layers/` | Pillow Layer | Chứa `pillow-layer.zip` tương thích Python 3.12/Linux x86_64. |

## Luồng metadata

`getUploadUrl` ghi `imageId`, `fileName`, `status=PENDING`, `createdAt`, `originalKey`, `originalSize`. Worker đổi trạng thái sang `PROCESSING`, sau đó ghi `COMPLETED`, các trường `thumbKey`/`mediumKey`/`hdKey`, kích thước tương ứng và `processingTimeMs`. Khi xử lý lỗi, worker ghi `FAILED` và `processingError`, sau đó raise lỗi để trigger SQS có thể retry.

Output keys: `processed/{imageId}/thumb.webp`, `processed/{imageId}/medium.webp`, `processed/{imageId}/hd.webp`. Kích thước là chiều rộng tối đa 300/800/1920 px, giữ tỷ lệ. Ảnh đầu vào nhỏ hơn không bị phóng lớn. EXIF được áp trước khi resize; watermark PNG góc dưới phải có opacity mặc định 50%; WebP quality mặc định 82.

## Cấu hình Lambda

Tạo/deploy theo tài khoản nhóm và xác nhận giá trị thực tế với TV1/TV2:

- Region `us-east-1`; runtime Python 3.12.
- `processImage`: handler `lambda_function.lambda_handler`, role hiện có `LabRole`, memory 1024 MB, timeout 30 giây; gắn Pillow Layer.
- Environment: `SOURCE_BUCKET=img-proc-source-nhom16-2026-v2`, `OUTPUT_BUCKET=img-proc-output-nhom16-2026-v2`, `TABLE_NAME=ImagesMetadata`.
- Tuỳ chỉnh worker: `WATERMARK_PATH` (mặc định cạnh file Lambda), `WEBP_QUALITY=82`, `WATERMARK_OPACITY=0.5`, `WATERMARK_WIDTH_RATIO=0.15`, `WATERMARK_MARGIN=20`.
- `getUploadUrl` cần `SOURCE_BUCKET`; `listImages` cần `SOURCE_BUCKET`, `OUTPUT_BUCKET`, `TABLE_NAME`.
- Bảng DynamoDB có partition key `imageId` dạng String. Worker chỉ cập nhật item đã được `getUploadUrl` tạo trước.

Phân quyền role phải cho phép đúng thao tác S3/DynamoDB và đọc CloudWatch Logs. Không tạo role mới nếu Learner Lab yêu cầu dùng `LabRole`. Output bucket riêng để tránh notification lặp từ chính output.

## Nối SQS

Sau khi xử lý một ảnh bằng S3 event trực tiếp ổn, TV4 có thể nối Source S3 → `ImageProcessQueue` → Lambda. Theo cấu hình kế hoạch: queue standard, visibility timeout 180 giây, batch size 1, DLQ `ImageProcessDLQ`, `maxReceiveCount=3`; bật **Report batch item failures** cho event source mapping. Chỉ cấu hình notification với prefix `uploads/`.

## Kiểm thử cục bộ

Môi trường Python cần `Pillow` và `boto3`:

```bash
python -m pip install Pillow boto3
python backend/image_processor/test_local.py
```

Test tạo mẫu ngang/dọc, PNG trong suốt, ảnh 4K trên 5 MB và ảnh hỏng; mock S3/DynamoDB, kiểm tra parsing S3/SQS, ba kích thước, WebP, watermark và nhánh lỗi. Test không deploy hoặc gọi AWS thật.

## Pillow Layer

Xem [`layers/README.md`](layers/README.md) để biết cách upload `layers/pillow-layer.zip` thành Lambda Layer rồi gắn vào `processImage`. File layer đã có sẵn trong repo; không dùng wheel Windows trên Lambda.
