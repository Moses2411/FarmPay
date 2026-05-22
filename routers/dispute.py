"""
routers/disputes.py
Buyer raises a dispute with image evidence after delivery.
Admin resolves via /admin/dispute/{id}/resolve.
"""

import os
import shutil
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session
from PIL import Image


from authentication.OAuth2 import get_current_user
from db.database import get_db
from db.model import Dispute, DisputeImage, Order, User
from db.schemas import CreateDisputeResponse
from services.disease_detector import analyze_image
from services.cloudinary_service import upload_image_to_cloudinary

router = APIRouter(prefix="/disputes", tags=["Disputes"])

UPLOAD_DIR = "uploads/disputes"
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}
MAX_FILE_SIZE = 5 * 1024 * 1024


def _has_camera_exif(file_path: str) -> bool:
    """Check if image has EXIF data typical of a real camera capture."""
    try:
        img = Image.open(file_path)
        exif = img.getexif()
        if not exif:
            return False
        camera_tags = {0x010F, 0x0110, 0x9003, 0x0131, 0x8298, 0x8825}
        found = any(tag in exif for tag in camera_tags)
        img.close()
        return found
    except Exception:
        return False


def _validate_image(image: UploadFile) -> str:
    """Save image, validate EXIF, return file path."""
    if not image.filename:
        raise HTTPException(400, "Invalid filename")

    file_ext = image.filename.split(".")[-1].lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"File type not allowed. Use: {ALLOWED_EXTENSIONS}")

    image.file.seek(0, 2)
    size = image.file.tell()
    image.file.seek(0)

    if size > MAX_FILE_SIZE:
        raise HTTPException(400, "File too large. Max 5MB")

    file_name = f"{uuid.uuid4()}.{file_ext}"
    file_path = os.path.join(UPLOAD_DIR, file_name)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(image.file, buffer)

    if not _has_camera_exif(file_path):
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(400, "Image must be taken with your camera. Gallery uploads and screenshots are not allowed.")

    return file_path


@router.post("/create", response_model=CreateDisputeResponse)
def create_dispute(
    order_id: str = Form(...),
    reason: str = Form(...),
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "buyer":
        raise HTTPException(403, "Only buyers can raise disputes")

    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(404, "Order not found")

    if order.buyer_id != current_user.id:
        raise HTTPException(403, "Not your order")

    if order.delivery_status not in ["in_transit", "delivered", "assigned"]:
        raise HTTPException(400, "Order has not been dispatched yet")

    if db.query(Dispute).filter(Dispute.order_id == order.id).first():
        raise HTTPException(400, "A dispute already exists for this order")

    file_path = _validate_image(image)

    dispute = Dispute(
        order_id=order.id,
        buyer_id=current_user.id,
        reason=reason,
        status="pending",
    )
    db.add(dispute)
    db.commit()
    db.refresh(dispute)

    result = analyze_image(file_path)

    image.file.seek(0)
    try:
        cloudinary_url = upload_image_to_cloudinary(image)
    except Exception:
        cloudinary_url = file_path

    db.add(DisputeImage(
        dispute_id=dispute.id,
        image_url=cloudinary_url,
        disease_detected=not result.get("is_healthy", True),
        disease_name=result.get("name"),
    ))

    if os.path.exists(file_path):
        os.remove(file_path)

    order.delivery_status = "disputed"
    db.commit()

    return {"message": "Dispute submitted successfully", "dispute_id": dispute.id}