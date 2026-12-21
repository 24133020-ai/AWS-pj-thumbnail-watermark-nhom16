import json
import os
import re
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote, unquote

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

s3_client = boto3.client("s3", config=Config(signature_version="s3v4"))
dynamodb = boto3.resource("dynamodb")

SOURCE_BUCKET = os.environ["SOURCE_BUCKET"]
OUTPUT_BUCKET = os.environ["OUTPUT_BUCKET"]
TABLE_NAME = os.environ.get("TABLE_NAME", "ImagesMetadata")
USE_CLOUDFRONT = os.environ.get("USE_CLOUDFRONT", "false").strip().lower() == "true"
CLOUDFRONT_DOMAIN = os.environ.get("CLOUDFRONT_DOMAIN", "").strip().rstrip("/")
PRESIGNED_GET_EXPIRES = int(os.environ.get("PRESIGNED_GET_EXPIRES", 3600))


class DecimalEncoder(json.JSONEncoder):
    """Serialize DynamoDB Decimal values to int or float."""

    def default(self, obj):
        if isinstance(obj, Decimal):
            return int(obj) if obj % 1 == 0 else float(obj)
        return super().default(obj)


def _response(status_code: int, body: dict) -> dict:
    """Build an API Gateway HTTP API JSON response."""
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, cls=DecimalEncoder),
    }


def _build_output_url(key: str, download_name: str = "") -> str:
    """Return CloudFront URL when enabled, otherwise an S3 Pre-signed GET URL."""
    if not key:
        return ""
    if USE_CLOUDFRONT and CLOUDFRONT_DOMAIN:
        domain = CLOUDFRONT_DOMAIN.removeprefix("https://").removeprefix("http://")
        return f"https://{domain}/{key.lstrip('/')}"
    params = {"Bucket": OUTPUT_BUCKET, "Key": key}
    if download_name:
        ascii_name = re.sub(r"[^A-Za-z0-9._-]", "_", download_name)
        utf8_name = quote(download_name, safe="-._")
        params["ResponseContentDisposition"] = (
            f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{utf8_name}'
        )
    return s3_client.generate_presigned_url(
        ClientMethod="get_object",
        Params=params,
        ExpiresIn=PRESIGNED_GET_EXPIRES,
    )


def _scan_all_items(table) -> list:
    """Scan all pages of the DynamoDB metadata table."""
    items = []
    scan_kwargs = {}
    while True:
        resp = table.scan(**scan_kwargs)
        items.extend(resp.get("Items", []))
        last_key = resp.get("LastEvaluatedKey")
        if not last_key:
            break
        scan_kwargs["ExclusiveStartKey"] = last_key
    return items


def _handle_list_images(event: dict) -> dict:
    """Return sorted image metadata items with output URLs for COMPLETED items."""
    query_params = event.get("queryStringParameters") or {}
    limit = None
    limit_raw = query_params.get("limit")
    if limit_raw is not None:
        try:
            limit = int(limit_raw)
            if limit <= 0:
                return _response(400, {"error": "limit must be a positive integer"})
        except ValueError:
            return _response(400, {"error": "limit must be a valid integer"})

    status_filter = (query_params.get("status") or "").strip().upper()

    try:
        table = dynamodb.Table(TABLE_NAME)
        items = _scan_all_items(table)
    except ClientError as exc:
        print(f"DynamoDB scan error in listImages: {exc}")
        return _response(500, {"error": "Failed to fetch images"})

    if status_filter:
        items = [item for item in items if (item.get("status") or "").upper() == status_filter]

    items.sort(key=lambda item: item.get("createdAt", ""), reverse=True)
    if limit is not None:
        items = items[:limit]

    try:
        for item in items:
            if item.get("status") == "COMPLETED":
                stem = Path(item.get("fileName") or item.get("imageId", "image")).stem or item.get("imageId", "image")
                item["thumbUrl"] = _build_output_url(item.get("thumbKey", ""), f"{stem}-thumb.webp")
                item["mediumUrl"] = _build_output_url(item.get("mediumKey", ""), f"{stem}-medium.webp")
                item["hdUrl"] = _build_output_url(item.get("hdKey", ""), f"{stem}-hd.webp")
    except ClientError as exc:
        print(f"Presigned URL error in listImages: {exc}")
        return _response(500, {"error": "Failed to generate image URLs"})

    return _response(200, {"items": items})


def _delete_s3_object(bucket: str, key: str):
    """Delete an S3 object if key is present, ignoring missing objects."""
    if not key:
        return
    try:
        s3_client.delete_object(Bucket=bucket, Key=key)
    except ClientError as exc:
        print(f"Warning deleting s3://{bucket}/{key}: {exc}")


def _extract_image_id(event: dict) -> str:
    """Extract imageId from pathParameters or rawPath."""
    path_params = event.get("pathParameters") or {}
    image_id = path_params.get("imageId")
    if not image_id:
        raw_path = (event.get("rawPath") or event.get("path") or "").rstrip("/")
        if "/images/" in raw_path:
            image_id = raw_path.rsplit("/", 1)[-1]
    return unquote((image_id or "").strip())


def _handle_delete_image(event: dict) -> dict:
    """Delete image objects from Source/Output S3 buckets and metadata from DynamoDB."""
    image_id = _extract_image_id(event)
    if not image_id:
        return _response(400, {"error": "imageId is required"})

    table = dynamodb.Table(TABLE_NAME)
    try:
        resp = table.get_item(Key={"imageId": image_id})
    except ClientError as exc:
        print(f"DynamoDB get_item error in deleteImage: {exc}")
        return _response(500, {"error": "Failed to lookup image"})

    item = resp.get("Item")
    if not item:
        return _response(404, {"error": "Image not found", "imageId": image_id})

    _delete_s3_object(SOURCE_BUCKET, item.get("originalKey", ""))
    for key_field in ("thumbKey", "mediumKey", "hdKey"):
        _delete_s3_object(OUTPUT_BUCKET, item.get(key_field, ""))

    try:
        table.delete_item(Key={"imageId": image_id})
    except ClientError as exc:
        print(f"DynamoDB delete_item error in deleteImage: {exc}")
        return _response(500, {"error": "Failed to delete metadata"})

    return _response(200, {"message": "Deleted successfully", "imageId": image_id})


def lambda_handler(event, context):
    """Route GET /images and DELETE /images/{imageId} requests."""
    http_ctx = (event.get("requestContext") or {}).get("http") or {}
    method = (http_ctx.get("method") or event.get("httpMethod") or "GET").upper()

    if method == "DELETE":
        return _handle_delete_image(event)
    if method == "GET":
        return _handle_list_images(event)

    return _response(405, {"error": f"Method {method} not allowed"})