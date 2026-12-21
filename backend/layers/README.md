# Pillow Lambda Layer

`processImage` dùng Pillow (`PIL`) để đọc, resize, gắn watermark và mã hóa ảnh. File layer đã đóng gói sẵn để tải lên AWS là `pillow-layer.zip` trong thư mục này.

## Thông số gói

- Runtime: Python 3.12.
- Kiến trúc: x86_64.
- Pillow: 13.0.0.
- Wheel Linux: `manylinux_2_27_x86_64`.
- Thư mục package ở gốc ZIP: `python/PIL/`.

Đây là wheel CPython 3.12 Linux x86_64 tải từ PyPI. Python 3.12 Lambda chạy trên Amazon Linux 2023. Xem [hướng dẫn đóng gói Python của AWS](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html) và [danh sách wheel Pillow 13.0.0 trên PyPI](https://pypi.org/project/pillow/13.0.0/).

## Tạo lại trên Windows

Chạy PowerShell từ thư mục `backend/layers`. Lệnh cài đúng wheel Linux vào `build/python`, rồi tạo ZIP với `python/` ở cấp gốc:

```powershell
New-Item -ItemType Directory -Force -Path build\python | Out-Null
python -m pip install --no-deps --only-binary=:all: `
  --platform manylinux_2_27_x86_64 `
  --implementation cp --python-version 3.12 --abi cp312 `
  --target build\python Pillow==13.0.0

Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::CreateFromDirectory(
  (Resolve-Path build).Path,
  (Join-Path (Get-Location) 'pillow-layer.zip'),
  [System.IO.Compression.CompressionLevel]::Optimal,
  $false
)
```

## Tạo và gắn layer trên AWS

1. Trong AWS Lambda, mở **Layers** rồi chọn **Create layer**.
2. Đặt tên `PillowLayer` và tải `pillow-layer.zip` lên.
3. Chọn runtime tương thích **Python 3.12** và kiến trúc **x86_64**, rồi tạo layer.
4. Mở hàm `processImage` → **Add a layer → Custom layers**, chọn `PillowLayer` cùng version vừa tạo rồi thêm vào.

Tạo layer và Lambda trong `us-east-1`. Dùng execution role `LabRole` có sẵn theo quy định nhóm; Layer không cần IAM role mới.
