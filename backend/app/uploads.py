from fastapi import HTTPException, UploadFile, status

MAX_UPLOAD_BYTES = 5 * 1024 * 1024


async def read_csv_upload(file: UploadFile) -> str:
    """Read an uploaded CSV as text, enforcing size and UTF-8 encoding."""
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "File is larger than 5 MB")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File must be UTF-8 encoded CSV") from None
