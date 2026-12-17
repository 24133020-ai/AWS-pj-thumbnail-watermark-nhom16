"""Local smoke tests for the image processor; no AWS calls are made."""

from __future__ import annotations

import io
import json
import logging
import os
import random
import sys
from pathlib import Path

# Prevent boto3 from looking for real credentials or contacting instance metadata.
os.environ["AWS_ACCESS_KEY_ID"] = "local-test"
os.environ["AWS_SECRET_ACCESS_KEY"] = "local-test"
os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
os.environ["AWS_EC2_METADATA_DISABLED"] = "true"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lambda_function as processor  # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageOps, UnidentifiedImageError  # noqa: E402


TARGET_WIDTHS = (300, 800, 1920)


def _make_samples() -> dict[str, tuple[bytes, int]]:
    samples: dict[str, tuple[bytes, int]] = {}

    landscape = Image.new("RGB", (2400, 1350), (220, 170, 120))
    ImageDraw.Draw(landscape).rectangle((0, 0, 500, 400), fill=(30, 100, 200))
    buffer = io.BytesIO()
    landscape.save(buffer, format="JPEG", quality=90)
    image_bytes = buffer.getvalue()
    samples["landscape_jpg"] = (image_bytes, len(image_bytes))

    portrait = Image.new("RGB", (2400, 4000), (100, 180, 130))
    ImageDraw.Draw(portrait).ellipse((300, 500, 2100, 2300), fill=(210, 60, 70))
    buffer = io.BytesIO()
    portrait.save(buffer, format="JPEG", quality=90)
    image_bytes = buffer.getvalue()
    samples["portrait_jpg"] = (image_bytes, len(image_bytes))

    transparent = Image.new("RGBA", (2400, 1800), (40, 130, 220, 120))
    ImageDraw.Draw(transparent).rectangle((300, 300, 2100, 1500), fill=(250, 200, 30, 80))
    buffer = io.BytesIO()
    transparent.save(buffer, format="PNG")
    image_bytes = buffer.getvalue()
    samples["transparent_png"] = (image_bytes, len(image_bytes))

    # Deterministic random pixels make a valid 4K PNG larger than 5 MB.
    width, height = 4096, 3072
    pixels = random.Random(16).randbytes(width * height * 3)
    large = Image.frombytes("RGB", (width, height), pixels)
    buffer = io.BytesIO()
    large.save(buffer, format="PNG")
    large_bytes = buffer.getvalue()
    actual_size = len(large_bytes)
    assert actual_size > 5 * 1024 * 1024, f"4K sample is only {actual_size} bytes"
    samples["large_4k_png"] = (large_bytes, actual_size)
    return samples


def _check_valid_image(name: str, image_bytes: bytes, input_size: int) -> None:
    with Image.open(io.BytesIO(image_bytes)) as opened:
        oriented = ImageOps.exif_transpose(opened)
        oriented.load()
        original = oriented.convert("RGBA")

    logo = Image.open(processor.WATERMARK_PATH).convert("RGBA")
    widths = []
    for target_width in TARGET_WIDTHS:
        resized = processor.resize_keep_ratio(original, target_width)
        expected_width = min(target_width, original.width)
        assert resized.width == expected_width, (name, target_width, resized.size)
        assert abs(resized.width / resized.height - original.width / original.height) < 0.01

        marked = processor.apply_watermark(resized, logo)
        diff = ImageChops.difference(marked.convert("RGB"), resized.convert("RGB"))
        assert diff.getbbox() is not None, f"{name}: watermark did not change the image"

        webp = processor.convert_to_webp(marked)
        with Image.open(io.BytesIO(webp)) as decoded:
            assert decoded.format == "WEBP", f"{name}: output is not WebP"
            assert decoded.size == resized.size, (name, decoded.size, resized.size)
            if name == "transparent_png":
                assert decoded.mode == "RGBA" and decoded.getchannel("A").getextrema()[0] < 255
        widths.append(resized.width)

    print(f"PASS {name}: {input_size:,} input bytes, output widths {widths}")


class _FakeS3:
    def get_object(self, **kwargs):
        return {"Body": io.BytesIO(b"this is not a valid image")}

    def put_object(self, **kwargs):
        raise AssertionError("Corrupt input must not upload an output")


class _FakeTable:
    def __init__(self):
        self.statuses = []

    def update_item(self, **kwargs):
        values = kwargs["ExpressionAttributeValues"]
        self.statuses.append(values[":status"])


class _FakeDynamo:
    def __init__(self):
        self.table = _FakeTable()

    def Table(self, name):
        return self.table


def _check_corrupt_file() -> None:
    table = _FakeDynamo()
    event = {
        "Records": [
            {
                "eventSource": "aws:sqs",
                "messageId": "corrupt-image-message",
                "body": json.dumps(
                    {"imageId": "img-corrupt", "originalKey": "uploads/img-corrupt.jpg"}
                ),
            }
        ]
    }

    # Silence the expected error log from the Lambda while testing its failure path.
    logging.disable(logging.CRITICAL)
    try:
        from unittest.mock import patch

        with patch.object(processor, "s3_client", _FakeS3()), patch.object(
            processor, "dynamodb", _FakeDynamoProxy(table)
        ):
            result = processor.lambda_handler(event, None)
    finally:
        logging.disable(logging.NOTSET)

    assert result == {"batchItemFailures": [{"itemIdentifier": "corrupt-image-message"}]}
    assert table.table.statuses == ["PROCESSING", "FAILED"], table.table.statuses
    print("PASS corrupt image: status FAILED and SQS message returned for retry")


def _check_s3_sqs_parsing() -> None:
    s3_event = {
        "Records": [
            {
                "eventSource": "aws:s3",
                "s3": {
                    "bucket": {"name": "source-bucket"},
                    "object": {"key": "uploads%2Fimg-a%2Bname.jpg"},
                },
            }
        ]
    }
    direct_jobs = processor.parse_sqs_s3_event(s3_event)
    assert direct_jobs == [
        {"key": "uploads/img-a+name.jpg", "bucket": "source-bucket"}
    ], direct_jobs

    sqs_event = {
        "Records": [
            {"eventSource": "aws:sqs", "body": json.dumps(s3_event)}
        ]
    }
    wrapped_jobs = processor.parse_sqs_s3_event(sqs_event)
    assert wrapped_jobs == direct_jobs, wrapped_jobs
    print("PASS direct S3 and SQS-wrapped S3 events, including URL-decoded key")


class _FakeDynamoProxy:
    def __init__(self, table):
        self.table = table

    def Table(self, name):
        return self.table.table


def main() -> None:
    assert processor.WATERMARK_PATH.is_file(), (
        f"Place watermark.png beside lambda_function.py: {processor.WATERMARK_PATH}"
    )
    samples = _make_samples()
    for name, (image_bytes, input_size) in samples.items():
        _check_valid_image(name, image_bytes, input_size)
    _check_s3_sqs_parsing()
    _check_corrupt_file()
    print("All local image-processor checks passed. No AWS resources were used.")


if __name__ == "__main__":
    main()
