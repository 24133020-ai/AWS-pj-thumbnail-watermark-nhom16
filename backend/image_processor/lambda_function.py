"""S3 image processor for the group's ``processImage`` Lambda.

The handler accepts direct S3 notifications and S3 notifications wrapped in
SQS messages. It also accepts the small custom SQS payload documented by the
team (``imageId`` + ``originalKey``).
"""

from __future__ import annotations

import io
import json
import logging
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import unquote_plus

import boto3
from PIL import Image, ImageOps


logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3_client = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")

SOURCE_BUCKET = os.environ.get("SOURCE_BUCKET", "img-proc-source-nhom16-2026-v2")
OUTPUT_BUCKET = os.environ.get("OUTPUT_BUCKET", "img-proc-output-nhom16-2026-v2")
TABLE_NAME = os.environ.get("TABLE_NAME", "ImagesMetadata")
WATERMARK_PATH = Path(os.environ.get("WATERMARK_PATH", Path(__file__).with_name("watermark.png")))
WEBP_QUALITY = int(os.environ.get("WEBP_QUALITY", "82"))
WATERMARK_OPACITY = float(os.environ.get("WATERMARK_OPACITY", "0.5"))
WATERMARK_WIDTH_RATIO = float(os.environ.get("WATERMARK_WIDTH_RATIO", "0.15"))
WATERMARK_MARGIN = int(os.environ.get("WATERMARK_MARGIN", "20"))

VARIANTS = {
    "thumb": (300, "thumbKey", "thumbSize"),
    "medium": (800, "mediumKey", "mediumSize"),
    "hd": (1920, "hdKey", "hdSize"),
}


def resize_keep_ratio(image: Image.Image, target_width: int) -> Image.Image:
    """Resize to at most ``target_width`` pixels wide without changing ratio."""
    if target_width <= 0:
        raise ValueError("target_width must be positive")
    new_width = min(target_width, image.width)
    new_height = max(1, round(image.height * new_width / image.width))
    if (new_width, new_height) == image.size:
        return image.copy()
    return image.resize((new_width, new_height), Image.Resampling.LANCZOS)


def apply_watermark(image: Image.Image, logo: Image.Image) -> Image.Image:
    """Composite a transparent logo at bottom right with the configured opacity."""
    if not 0 < WATERMARK_OPACITY <= 1:
        raise ValueError("WATERMARK_OPACITY must be greater than 0 and at most 1")
    if not 0 < WATERMARK_WIDTH_RATIO <= 1:
        raise ValueError("WATERMARK_WIDTH_RATIO must be greater than 0 and at most 1")

    base = image.convert("RGBA")
    mark = logo.convert("RGBA")
    scale = min(
        (base.width * WATERMARK_WIDTH_RATIO) / mark.width,
        base.height / mark.height,
    )
    mark_width = max(1, round(mark.width * scale))
    mark_height = max(1, round(mark.height * scale))
    mark = mark.resize((mark_width, mark_height), Image.Resampling.LANCZOS)

    alpha = mark.getchannel("A").point(lambda value: round(value * WATERMARK_OPACITY))
    mark.putalpha(alpha)

    margin_x = min(WATERMARK_MARGIN, max(0, (base.width - mark.width) // 2))
    margin_y = min(WATERMARK_MARGIN, max(0, (base.height - mark.height) // 2))
    position = (base.width - mark.width - margin_x, base.height - mark.height - margin_y)
    base.alpha_composite(mark, dest=position)
    return base


def convert_to_webp(image: Image.Image, quality: int = WEBP_QUALITY) -> bytes:
    """Encode an image as WebP and return the bytes for an S3 upload."""
    if not 1 <= quality <= 100:
        raise ValueError("WEBP_QUALITY must be between 1 and 100")
    output = io.BytesIO()
    image.save(output, format="WEBP", quality=quality, method=4)
    return output.getvalue()


def _decode_s3_key(key: str) -> str:
    # S3 event keys encode spaces as '+', so unquote_plus is required here.
    return unquote_plus(key)


def parse_sqs_s3_event(
    payload: dict[str, Any], event_bucket: str | None = None
) -> list[dict[str, str]]:
    """Extract image jobs from an S3 event or the team's custom SQS payload."""
    jobs: list[dict[str, str]] = []
    records = payload.get("Records")

    if isinstance(records, list):
        for record in records:
            if not isinstance(record, dict):
                continue
            nested_body = record.get("body")
            if nested_body is not None:
                try:
                    body = nested_body if isinstance(nested_body, dict) else json.loads(nested_body)
                except (json.JSONDecodeError, TypeError) as exc:
                    raise ValueError("SQS message body must contain valid JSON") from exc
                jobs.extend(parse_sqs_s3_event(body, event_bucket))
                continue

            s3_info = record.get("s3") or {}
            object_info = s3_info.get("object") or {}
            raw_key = object_info.get("key")
            bucket_name = (s3_info.get("bucket") or {}).get("name") or event_bucket
            if raw_key and bucket_name:
                jobs.append({"key": _decode_s3_key(raw_key), "bucket": bucket_name})

    # Also accept a custom SQS message body: {imageId, originalKey, fileName}.
    raw_key = payload.get("originalKey")
    if raw_key:
        jobs.append(
            {
                "key": _decode_s3_key(str(raw_key)),
                "bucket": event_bucket or SOURCE_BUCKET,
                **({"imageId": str(payload["imageId"])} if payload.get("imageId") else {}),
            }
        )
    return jobs


def _image_id_for_job(job: dict[str, str]) -> str:
    image_id = job.get("imageId")
    if image_id:
        return image_id
    if not job["key"].startswith("uploads/"):
        raise ValueError(f"Unexpected source object key: {job['key']}")
    image_id = Path(job["key"]).stem
    if not image_id:
        raise ValueError(f"Could not derive imageId from S3 key: {job['key']}")
    return image_id


def _set_status(table, image_id: str, status: str) -> None:
    table.update_item(
        Key={"imageId": image_id},
        UpdateExpression="SET #status = :status REMOVE processingError",
        ExpressionAttributeNames={"#status": "status"},
        ExpressionAttributeValues={":status": status},
        ConditionExpression="attribute_exists(imageId)",
    )


def _mark_failed(table, image_id: str, reason: str) -> None:
    """Record failure when possible, without hiding the original processing error."""
    try:
        table.update_item(
            Key={"imageId": image_id},
            UpdateExpression="SET #status = :status, processingError = :error",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={":status": "FAILED", ":error": reason[:1000]},
            ConditionExpression="attribute_exists(imageId)",
        )
    except Exception:
        logger.exception("Could not mark image %s as FAILED", image_id)


def _process_job(job: dict[str, str]) -> dict[str, Any]:
    image_id = _image_id_for_job(job)
    source_bucket = job.get("bucket") or SOURCE_BUCKET
    source_key = job["key"]
    table = dynamodb.Table(TABLE_NAME)
    started_at = time.perf_counter()
    try:
        if not source_key.startswith("uploads/"):
            raise ValueError(f"Ignoring object outside uploads/: {source_key}")
        if not WATERMARK_PATH.is_file():
            raise FileNotFoundError(f"Watermark PNG is missing: {WATERMARK_PATH}")
        _set_status(table, image_id, "PROCESSING")

        source_response = s3_client.get_object(Bucket=source_bucket, Key=source_key)
        source_bytes = source_response["Body"].read()
        with Image.open(io.BytesIO(source_bytes)) as opened_image:
            oriented_image = ImageOps.exif_transpose(opened_image)
            oriented_image.load()
            original = oriented_image.convert("RGBA")

        with Image.open(WATERMARK_PATH) as opened_logo:
            logo = opened_logo.convert("RGBA")

        results: dict[str, Any] = {}
        for name, (target_width, key_field, size_field) in VARIANTS.items():
            resized = resize_keep_ratio(original, target_width)
            watermarked = apply_watermark(resized, logo)
            webp_bytes = convert_to_webp(watermarked)
            output_key = f"processed/{image_id}/{name}.webp"
            s3_client.put_object(
                Bucket=OUTPUT_BUCKET,
                Key=output_key,
                Body=webp_bytes,
                ContentType="image/webp",
            )
            results[key_field] = output_key
            results[size_field] = len(webp_bytes)

        results["processingTimeMs"] = round((time.perf_counter() - started_at) * 1000)
        update_values: dict[str, Any] = {":status": "COMPLETED"}
        assignments = ["#status = :status"]
        names = {"#status": "status"}
        for index, (field, value) in enumerate(results.items()):
            token = f":value{index}"
            assignments.append(f"{field} = {token}")
            update_values[token] = value
        table.update_item(
            Key={"imageId": image_id},
            UpdateExpression="SET " + ", ".join(assignments) + " REMOVE processingError",
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=update_values,
            ConditionExpression="attribute_exists(imageId)",
        )
        logger.info("Image %s processed successfully: %s", image_id, results)
        return {"imageId": image_id, **results}
    except Exception as exc:
        _mark_failed(table, image_id, str(exc))
        logger.exception("Image processing failed for %s", image_id)
        raise


def _process_payload(payload: dict[str, Any], event_bucket: str | None = None) -> list[dict[str, Any]]:
    if payload.get("Event") == "s3:TestEvent":
        logger.info("Ignoring s3:TestEvent notification")
        return []
    jobs = [job for job in parse_sqs_s3_event(payload, event_bucket) if not job["key"].endswith("/")]
    if not jobs:
        logger.info("No image object jobs found in event; skipping")
        return []
    return [_process_job(job) for job in jobs]


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Process S3 or SQS events; return per-message failures for SQS retries."""
    records = event.get("Records") or []
    sqs_records = [
        record
        for record in records
        if isinstance(record, dict)
        and (record.get("eventSource") == "aws:sqs" or "body" in record)
    ]

    if sqs_records:
        failures = []
        for record in sqs_records:
            message_id = record.get("messageId")
            try:
                body = record.get("body")
                payload = body if isinstance(body, dict) else json.loads(body or "{}")
                _process_payload(payload)
            except Exception:
                logger.exception("SQS message processing failed: %s", message_id)
                if message_id:
                    failures.append({"itemIdentifier": message_id})
        return {"batchItemFailures": failures}

    processed = _process_payload(event)
    return {"processed": processed}
