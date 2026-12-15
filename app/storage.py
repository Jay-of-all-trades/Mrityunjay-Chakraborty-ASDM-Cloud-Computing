"""File storage: S3 when S3_BUCKET is set, local disk otherwise (dev)."""
import os
import uuid
from urllib.parse import quote

import boto3
from flask import current_app, redirect, send_from_directory


def use_s3():
    return bool(current_app.config["S3_BUCKET"])


def aws_client(service):
    # Credentials come from the instance/task IAM role on AWS, or your local AWS profile
    return boto3.client(service, region_name=current_app.config["AWS_REGION"])


def _local_dir():
    path = os.path.join(current_app.instance_path, "uploads")
    os.makedirs(path, exist_ok=True)
    return path


def save(file_storage, safe_name):
    """Store an upload. Returns (storage_key, size_in_bytes)."""
    ext = os.path.splitext(safe_name)[1].lower()
    key = f"resources/{uuid.uuid4().hex}{ext}"

    stream = file_storage.stream
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)

    if use_s3():
        extra = {"ServerSideEncryption": "AES256"}
        if file_storage.mimetype:
            extra["ContentType"] = file_storage.mimetype
        aws_client("s3").upload_fileobj(stream, current_app.config["S3_BUCKET"], key, ExtraArgs=extra)
    else:
        path = os.path.join(_local_dir(), key.replace("/", "_"))
        file_storage.save(path)
    return key, size


def download_response(resource):
    if use_s3():
        disposition = f"attachment; filename*=UTF-8''{quote(resource.original_name)}"
        url = aws_client("s3").generate_presigned_url(
            "get_object",
            Params={
                "Bucket": current_app.config["S3_BUCKET"],
                "Key": resource.storage_key,
                "ResponseContentDisposition": disposition,
            },
            ExpiresIn=60,
        )
        return redirect(url)
    return send_from_directory(
        _local_dir(), resource.storage_key.replace("/", "_"),
        as_attachment=True, download_name=resource.original_name,
    )


def delete(key):
    try:
        if use_s3():
            aws_client("s3").delete_object(Bucket=current_app.config["S3_BUCKET"], Key=key)
        else:
            path = os.path.join(_local_dir(), key.replace("/", "_"))
            if os.path.exists(path):
                os.remove(path)
    except Exception:
        current_app.logger.warning("Could not delete %s", key, exc_info=True)
