import base64
import json
import os
import uuid
from datetime import datetime, timezone

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

s3_client = boto3.client("s3", config=Config(signature_version="s3v4"))
dynamodb = boto3.resource("dynamodb")

SOURCE_BUCKET = os.environ["SOURCE_BUCKET"]
TABLE_NAME = os.environ.get("TABLE_NAME", "ImagesMetadata")
MAX_FILE_SIZE = int(os.environ.get("MAX_FILE_SIZE", 10 * 1024 * 1024))  # 10 MB
PRESIGNED_PUT_EXPIRES = int(os.environ.get("PRESIGNED_PUT_EXPIRES", 300))

ALLOWED_MIME_TO_EXTS = {
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"},
    "image/webp": {".webp"},
}


def _response(status_code: int, body: dict) -> dict:
    """Build an API Gateway HTTP API JSON response."""
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _parse_body(event: dict) -> dict:
    """Parse JSON request body from API Gateway v1/v2 event."""
    raw = event.get("body")
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    return json.loads(raw or "{}")


def lambda_handler(event, context):
    """Validate upload metadata, record PENDING item in DynamoDB, and return a Pre-signed PUT URL."""
    try:
        body = _parse_body(event)
    except (ValueError, TypeError):
        return _response(400, {"error": "Invalid JSON body"})

    file_name = os.path.basename((body.get("fileName") or "").strip())
    content_type = (body.get("contentType") or "").strip().lower()
    raw_file_size = body.get("fileSize")

    if not file_name:
        return _response(400, {"error": "fileName is required"})

    if content_type not in ALLOWED_MIME_TO_EXTS:
        return _response(
            400,
            {"error": "Unsupported contentType. Allowed: image/jpeg, image/png, image/webp"},
        )

    _, ext = os.path.splitext(file_name.lower())
    if ext not in ALLOWED_MIME_TO_EXTS[content_type]:
        return _response(
            400,
            {"error": f"File extension '{ext}' does not match contentType '{content_type}'"},
        )

    if isinstance(raw_file_size, bool):
        return _response(400, {"error": "fileSize must be a valid integer"})

    try:
        file_size = int(raw_file_size)
    except (TypeError, ValueError):
        return _response(400, {"error": "fileSize must be a valid integer"})

    if file_size <= 0 or file_size > MAX_FILE_SIZE:
        return _response(
            400,
            {"error": f"fileSize must be between 1 byte and {MAX_FILE_SIZE} bytes"},
        )

    image_id = f"img-{uuid.uuid4().hex[:8]}"
    original_key = f"uploads/{image_id}{ext}"
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    try:
        table = dynamodb.Table(TABLE_NAME)
        table.put_item(
            Item={
                "imageId": image_id,
                "fileName": file_name,
                "status": "PENDING",
                "createdAt": created_at,
                "originalKey": original_key,
                "originalSize": file_size,
            }
        )

        upload_url = s3_client.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": SOURCE_BUCKET,
                "Key": original_key,
                "ContentType": content_type,
            },
            ExpiresIn=PRESIGNED_PUT_EXPIRES,
        )
    except ClientError as exc:
        print(f"AWS error in getUploadUrl: {exc}")
        return _response(500, {"error": "Failed to generate upload URL"})

    return _response(
        200,
        {
            "imageId": image_id,
            "uploadUrl": upload_url,
            "originalKey": original_key,
        },
    )
