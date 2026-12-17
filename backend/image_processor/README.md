# Image processor Lambda

`lambda_function.py` implements the `processImage` worker. It supports direct
S3 notifications, S3 notifications wrapped in SQS, and the custom SQS body
containing `imageId` and `originalKey`.

## Package files

- `lambda_function.py`
- `watermark.png` (the group's transparent PNG logo; not yet present in this
  repository)
- Pillow Lambda Layer compatible with the selected Python runtime

The handler intentionally raises an error for a missing watermark rather than
silently producing unwatermarked output. Place the supplied logo beside
`lambda_function.py`, or set `WATERMARK_PATH` to its deployed path.

## Lambda configuration

Set `SOURCE_BUCKET`, `OUTPUT_BUCKET`, and `TABLE_NAME` (defaults to
`ImagesMetadata`). The source and output bucket defaults match the project
plan. `WEBP_QUALITY` defaults to 82, `WATERMARK_OPACITY` to 0.5,
`WATERMARK_WIDTH_RATIO` to 0.15, and `WATERMARK_MARGIN` to 20 pixels.

For an SQS trigger, enable **Report batch item failures** so a failed message is
retried without retrying successful messages from the same batch. The assigned
configuration uses batch size 1, visibility timeout 180 seconds, a 30 second
Lambda timeout, and the existing `LabRole`.

The worker updates existing `ImagesMetadata` items only. It does not create a
metadata row when the `imageId` is missing, and it re-raises processing errors
after recording `FAILED` so SQS can retry and eventually move poison messages
to the DLQ.

## Local smoke test

From the repository root, run:

```bash
python backend/image_processor/test_local.py
```

The script generates landscape and portrait JPEGs, a transparent PNG, and a
random 4K PNG larger than 5 MB. It checks the three output widths, aspect
ratio, watermark composition, WebP encoding, and the corrupt-image SQS failure
path. AWS calls are replaced with local mocks.
