# Lambda xử lý ảnh

`lambda_function.py` triển khai worker `processImage`. Hàm nhận S3 event trực tiếp, S3 event bọc trong SQS và payload SQS tùy chỉnh có `imageId` cùng `originalKey`.

## Thành phần

- `lambda_function.py`: đọc ảnh gốc, áp EXIF, resize, watermark, mã hóa WebP và cập nhật DynamoDB.
- `watermark.png`: logo PNG trong suốt của nhóm, đặt cạnh file Lambda.
- Pillow Layer: nằm trong [`../layers/`](../layers/README.md), phải gắn vào runtime Lambda để import `PIL`.

Nếu thiếu watermark, worker báo lỗi thay vì âm thầm tạo ảnh không có logo. Có thể đổi đường dẫn bằng `WATERMARK_PATH`.

## Cấu hình

Các biến môi trường: `SOURCE_BUCKET`, `OUTPUT_BUCKET`, `TABLE_NAME` (mặc định `ImagesMetadata`), `WEBP_QUALITY` (82), `WATERMARK_OPACITY` (0.5), `WATERMARK_WIDTH_RATIO` (0.15), `WATERMARK_MARGIN` (20 px). Tên bucket mặc định khớp kế hoạch nhóm.

Worker chỉ cập nhật item DynamoDB đã tồn tại. Khi xử lý lỗi, hàm ghi `FAILED` và `processingError`, rồi raise lỗi để SQS retry và cuối cùng redrive vào DLQ. Với SQS trigger, bật **Report batch item failures**; kế hoạch dùng batch size 1, visibility timeout 180 giây và Lambda timeout 30 giây.

## Kiểm thử cục bộ

Chạy từ thư mục gốc repo:

```bash
python backend/image_processor/test_local.py
```

Script tạo ảnh JPG ngang/dọc, PNG trong suốt, PNG 4K lớn hơn 5 MB và ảnh lỗi. Nó kiểm tra ba chiều rộng, giữ tỷ lệ, watermark, WebP, giải mã event S3/SQS và nhánh lỗi bằng AWS mock. Bài test không gọi AWS thật.

Xem [`../../README.md`](../../README.md) để nắm luồng toàn dự án và các Lambda khác.
