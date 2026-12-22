import os
import time
import glob
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

# Khi ghép bài, thay bằng URL thật từ TV2 (hoặc đặt biến môi trường API_BASE_URL)
API_BASE_URL = os.environ.get("API_BASE_URL", "https://<New_id_api>.execute-api.us-east-1.amazonaws.com")
TEST_IMAGES_DIR = os.path.join(os.path.dirname(__file__), "test_images")


def upload_single_image(file_path):
    file_name = os.path.basename(file_path)
    file_size = os.path.getsize(file_path)
    content_type = "image/png" if file_name.lower().endswith(".png") else "image/jpeg"

    start = time.time()
    # Bước 1: Xin Pre-signed PUT URL từ API Gateway
    res = requests.post(
        f"{API_BASE_URL}/upload-url",
        json={
            "fileName": file_name,
            "contentType": content_type,
            "fileSize": file_size,
        },
        timeout=15,
    )
    res.raise_for_status()
    data = res.json()
    upload_url = data["uploadUrl"]
    image_id = data["imageId"]

    # Bước 2: PUT file trực tiếp lên S3
    with open(file_path, "rb") as f:
        put_res = requests.put(
            upload_url,
            data=f,
            headers={"Content-Type": content_type},
            timeout=30,
        )
        put_res.raise_for_status()

    elapsed = round(time.time() - start, 2)
    return f"[OK] {file_name} (id={image_id}) - {elapsed}s"


def main():
    files = [
        f for f in glob.glob(os.path.join(TEST_IMAGES_DIR, "*.*"))
        if os.path.basename(f) != "anh_loi.jpg"
    ]
    if not files:
        print("Chưa có ảnh mẫu trong thư mục:", TEST_IMAGES_DIR)
        return

    print(f"Bắt đầu bắn đồng thời {len(files)} ảnh...")
    total_start = time.time()

    with ThreadPoolExecutor(max_workers=20) as executor:
        futures = [executor.submit(upload_single_image, f) for f in files]
        for future in as_completed(futures):
            try:
                print(future.result())
            except Exception as e:
                print(f"[ERR] {e}")

    print(f"Hoàn tất toàn bộ trong {round(time.time() - total_start, 2)}s")


if __name__ == "__main__":
    main()
