import os
from urllib.parse import quote_plus

def _database_url():
    url = os.environ.get("DATABASE_URL")
    if url:
        return url.replace("postgres://", "postgresql://", 1) if url.startswith("postgres://") else url
    # Set automatically when a database is added inside the Elastic Beanstalk console
    if os.environ.get("RDS_HOSTNAME"):
        return "postgresql://{u}:{p}@{h}:{port}/{db}".format(
            u=quote_plus(os.environ.get("RDS_USERNAME", "")),
            p=quote_plus(os.environ.get("RDS_PASSWORD", "")),
            h=os.environ["RDS_HOSTNAME"],
            port=os.environ.get("RDS_PORT", "5432"),
            db=os.environ.get("RDS_DB_NAME", "ebdb"),
        )
    return "sqlite:///fms.db"


_db = _database_url()


def _flag(name, default="0"):
    return os.environ.get(name, default).lower() in ("1", "true", "yes", "on")


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = _db
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Storage: S3 when a bucket is set, otherwise local disk (dev only)
    S3_BUCKET = os.environ.get("S3_BUCKET", "")
    AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")
    CW_EC2_INSTANCE_ID = os.environ.get("CW_EC2_INSTANCE_ID", "")

    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", "50")) * 1024 * 1024
    ALLOWED_EXTENSIONS = {
        "pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "csv", "txt", "md",
        "zip", "png", "jpg", "jpeg", "mp4", "mp3", "ipynb",
    }

    ALLOW_REGISTRATION = _flag("ALLOW_REGISTRATION", "1")
    TRUST_PROXY = _flag("TRUST_PROXY")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _flag("SESSION_COOKIE_SECURE")
