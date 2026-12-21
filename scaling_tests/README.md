# Kiểm thử tải, SQS và CloudWatch

Thư mục này thuộc phần TV4. Script gửi nhiều ảnh đồng thời qua API upload của nhóm; file policy là mẫu để Source S3 được phép gửi event vào SQS. Không chạy tải thật khi API/queue chưa được TV1–TV4 xác nhận.

## Batch upload

Repo có 20 ảnh JPEG và một file lỗi `anh_loi.jpg` trong `test_images/`. Cài dependency:

```bash
python -m pip install requests
```

Trong Git Bash, đặt base URL đúng API Gateway đã deploy rồi chạy:

```bash
export API_BASE_URL="https://<api-id>.execute-api.us-east-1.amazonaws.com/<stage-neu-co>"
python batch_upload_test.py
```

Trong PowerShell, lệnh tương đương:

```powershell
$env:API_BASE_URL = "https://<api-id>.execute-api.us-east-1.amazonaws.com/<stage-neu-co>"
python .\batch_upload_test.py
```

Script gửi các file trong `test_images/` trừ `anh_loi.jpg` bằng tối đa 20 worker. Với mỗi file, nó gọi `POST /upload-url`, sau đó PUT trực tiếp lên pre-signed S3 URL. Script in kết quả từng upload và tổng thời gian; nó không đợi Gallery báo `COMPLETED` và không tự xác nhận message DLQ.

Ảnh `anh_loi.jpg` đang bị loại khỏi batch có chủ ý; dùng nó riêng để kiểm tra lỗi/DLQ theo cách TV4 thống nhất. Sau khi upload, kiểm tra trạng thái `FAILED`, CloudWatch Logs, SQS redrive/DLQ và metrics trực tiếp.

## SQS và DLQ

Theo cấu hình kế hoạch: `ImageProcessQueue` là Standard Queue, visibility timeout 180 giây; DLQ `ImageProcessDLQ`, `maxReceiveCount=3`; Lambda `processImage` batch size 1 và bật **Report batch item failures**. Source S3 notification chỉ nhận object create trong prefix `uploads/`.

`sqs-policy.json` là mẫu access policy cho S3 `SendMessage`. Trước khi dán vào SQS, thay account ID trong Resource ARN bằng account Lab Chính và xác nhận queue ARN, region, source bucket ARN đúng tài nguyên thật. Không dùng policy mẫu nếu các giá trị chưa khớp.

## CloudWatch và minh chứng

Khi chạy batch trên Lab Chính, ghi nhận CloudWatch Lambda metrics: `Invocations`, `Duration`, `ConcurrentExecutions`, `Errors`; xem log stream của `processImage`. Chụp SQS Approximate Number Of Messages Visible/NotVisible và số message ở DLQ khi làm demo lỗi. Ghi rõ số ảnh gửi thành công, lỗi và thời gian quan sát; không kết luận “không mất event” chỉ từ tổng thời gian script.

`cloudwatch_report/` dành để lưu ảnh/log đã được nhóm cho phép chia sẻ trong bài nộp. Không commit credential, pre-signed URL còn hạn hoặc thông tin nhạy cảm của tài khoản AWS.
