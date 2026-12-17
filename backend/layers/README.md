# Pillow Lambda Layer

`processImage` imports Pillow (`PIL`) to decode, resize, watermark, and encode
images. The dependency is provided as an AWS Lambda Layer; no locally built
Windows ZIP is used.

## Pinned layer for the project

- Runtime: Python 3.12
- Region: `us-east-1`
- Architecture: `x86_64`
- Package: Pillow 13.0.0
- ARN: `arn:aws:lambda:us-east-1:770693421928:layer:Klayers-p312-Pillow:13`

This is a public, community-maintained Klayers layer. The ARN and version were
checked against the [Klayers Python 3.12 list for us-east-1](https://api.klayers.cloud/api/v2/p3.12/layers/latest/us-east-1/html).
Keep the version pinned in the deployment notes; only change it after checking
the new ARN in the same region and runtime.

## Attach it to `processImage`

In the Lambda console, open `processImage`, choose **Add a layer**,
**Specify an ARN**, enter the ARN above, and add the layer. The function must
use Python 3.12 and `x86_64` in `us-east-1`. Keep the group's existing
execution role `LabRole`; the layer does not require creating a new IAM role.

The layer must be attached before importing or invoking `lambda_function.py`,
otherwise `from PIL import Image, ImageOps` will fail with
`ModuleNotFoundError: No module named 'PIL'`.
