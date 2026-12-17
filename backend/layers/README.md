# Pillow Lambda Layer ZIP

`processImage` imports Pillow (`PIL`) to read, resize, watermark, and encode
images. The ready-to-upload layer is `pillow-layer.zip` in this folder.

## Build target

- Runtime: Python 3.12
- Architecture: x86_64
- Pillow: 13.0.0
- Wheel platform: `manylinux_2_27_x86_64`
- ZIP package root: `python/PIL/`

The wheel is the CPython 3.12 Linux x86_64 build from PyPI. AWS Lambda Python
3.12 runs on Amazon Linux 2023, so this Linux wheel is compatible with the
Lambda runtime. See [AWS Python package guidance](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html)
and the [Pillow 13.0.0 wheel list on PyPI](https://pypi.org/project/pillow/13.0.0/).

## Rebuild on Windows

Run these commands from `backend/layers` in PowerShell. They install the Linux
wheel into `build/python`, then make a ZIP whose top-level folder is `python/`:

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

## Publish and attach the layer

1. In AWS Lambda, open **Layers** and choose **Create layer**.
2. Name it `PillowLayer`; upload `pillow-layer.zip`.
3. Select compatible runtime **Python 3.12** and architecture **x86_64**, then
   create the layer.
4. Open `processImage`, choose **Add a layer → Custom layers**, select
   `PillowLayer` and its version, then add it.

Deploy the function and layer in `us-east-1`. Keep the group's existing
execution role `LabRole`; a layer does not require a new IAM role.
