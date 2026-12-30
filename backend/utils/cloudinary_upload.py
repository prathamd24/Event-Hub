"""
cloudinary_upload.py
--------------------
Cloudinary file upload helper — plug-and-play file storage.

SETUP:
  1. pip install cloudinary  (already in requirements.txt)
  2. Set these environment variables in your .env / Render dashboard:
       CLOUDINARY_CLOUD_NAME=your_cloud_name
       CLOUDINARY_API_KEY=your_api_key
       CLOUDINARY_API_SECRET=your_api_secret
  3. Change use_cloudinary() to return True when you're ready to go live.

MIGRATION FROM LOCAL FILES:
  - Existing local file URLs in the DB look like: /uploads/filename.jpg
  - After migrating, they will look like: https://res.cloudinary.com/...
  - Run the migration script: python migrate_files_to_cloudinary.py
"""

import os
import cloudinary
import cloudinary.uploader

# ── Configuration ────────────────────────────────────────────────────────────
CLOUDINARY_CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")
CLOUDINARY_API_KEY    = os.environ.get("CLOUDINARY_API_KEY")
CLOUDINARY_API_SECRET = os.environ.get("CLOUDINARY_API_SECRET")

_cloudinary_configured = False


def _configure():
    global _cloudinary_configured
    if _cloudinary_configured:
        return
    if CLOUDINARY_CLOUD_NAME and CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET:
        cloudinary.config(
            cloud_name=CLOUDINARY_CLOUD_NAME,
            api_key=CLOUDINARY_API_KEY,
            api_secret=CLOUDINARY_API_SECRET,
            secure=True,
        )
        _cloudinary_configured = True


def use_cloudinary() -> bool:
    """Returns True if Cloudinary keys are configured in the environment."""
    return bool(CLOUDINARY_CLOUD_NAME and CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET)


# ── Folder mapping: logical folder → Cloudinary folder ──────────────────────
FOLDER_MAP = {
    "profile_pics":        "eventhub/profiles",
    "payment_screenshots": "eventhub/payments",
    "payments":            "eventhub/payments",
    "event_photos":        "eventhub/events",
    "event_guests":        "eventhub/events/guests",
    "event_judges":        "eventhub/events/judges",
    "club_logos":          "eventhub/clubs",
    "logos":               "eventhub/logos",
    "covers":              "eventhub/covers",
    "banners":             "eventhub/banners",
    "club_photos":         "eventhub/clubs",
    "gallery":             "eventhub/gallery",
    "college_photos":      "eventhub/colleges",
    "college_gallery":     "eventhub/colleges",
    "qr_codes":            "eventhub/qr",
    "payment_qr":          "eventhub/qr",
}

PRIVATE_FOLDERS = {"payment_screenshots", "payments"}


def upload_to_cloudinary(file_or_path, folder: str = "eventhub/uploads", is_private: bool = False) -> str | None:
    """
    Upload a file object or local path to Cloudinary.
    - Public uploads return a secure HTTPS URL.
    - Private uploads (payment proofs) use delivery type='authenticated' and
      return 'private:<public_id>' so callers must fetch via our auth-gated endpoint.
    """
    _configure()
    if not use_cloudinary():
        return None  # Cloudinary not configured — fall back to local storage

    cloud_folder = FOLDER_MAP.get(folder, folder)
    delivery_type = "authenticated" if (is_private or folder in PRIVATE_FOLDERS) else "upload"

    try:
        result = cloudinary.uploader.upload(
            file_or_path,
            folder=cloud_folder,
            resource_type="image",
            type=delivery_type,
            allowed_formats=["jpg", "jpeg", "png", "webp", "gif"],
            max_bytes=5 * 1024 * 1024,     # 5MB server-side limit
            use_filename=False,             # always generate a unique name
            unique_filename=True,
            overwrite=False,
            timeout=15,
        )
        if delivery_type == "authenticated":
            public_id = result.get("public_id")
            return f"private:{public_id}" if public_id else None
        return result.get("secure_url")
    except Exception as e:
        from utils.logging_utils import logger
        logger.error("cloudinary_upload_failed", error=str(e), folder=cloud_folder)
        return None


def get_signed_private_url(ref: str, expires_seconds: int = 300) -> str | None:
    """Generate a short-lived signed URL for an authenticated Cloudinary asset."""
    _configure()
    if not use_cloudinary() or not ref or not ref.startswith("private:"):
        return None
    public_id = ref.removeprefix("private:")
    try:
        import time
        from cloudinary.utils import cloudinary_url
        url, _ = cloudinary_url(
            public_id,
            resource_type="image",
            type="authenticated",
            sign_url=True,
            secure=True,
            expires_at=int(time.time()) + expires_seconds,
        )
        return url
    except Exception as e:
        from utils.logging_utils import logger
        logger.error("cloudinary_sign_failed", error=str(e))
        return None


def delete_from_cloudinary(public_id: str) -> bool:
    """Delete a file from Cloudinary by its public_id."""
    _configure()
    if not use_cloudinary():
        return False
    try:
        result = cloudinary.uploader.destroy(public_id)
        return result.get("result") == "ok"
    except Exception as e:
        print(f"[Cloudinary] Delete failed: {e}")
        return False


def get_optimized_cloudinary_url(url: str, width: int | None = None) -> str:
    """
    Transform a Cloudinary URL to serve WebP/AVIF automatically at display size
    while keeping the original untouched in Cloudinary.
    """
    if not url or "res.cloudinary.com" not in url or "/upload/" not in url:
        return url
    transforms = ["f_auto", "q_auto"]
    if width and width > 0:
        transforms.append(f"w_{int(width)}",)
        transforms.append("c_limit")
    return url.replace("/upload/", f"/upload/{','.join(transforms)}/", 1)


def smart_upload(file, folder: str, is_private: bool = False) -> str | None:
    """
    Upload via Cloudinary (persistent storage) when configured.
    Falls back to local disk in development/testing, returning an auth-gated
    URL for private folders (payment proofs).
    """
    private = is_private or folder in PRIVATE_FOLDERS
    if use_cloudinary():
        return upload_to_cloudinary(file, folder=folder, is_private=private)
    from utils.file_upload import save_file
    if os.environ.get("FLASK_ENV") not in ("development", "testing"):
        from utils.logging_utils import logger
        logger.warning("persistent_storage_not_configured_using_local_disk", folder=folder)
    local_url = save_file(file, folder)
    if local_url and private:
        # Never return a public /uploads/ URL for payment proofs.
        filename = local_url.rsplit("/", 1)[-1]
        return f"/api/files/payment-proof/{folder}/{filename}"
    return local_url
