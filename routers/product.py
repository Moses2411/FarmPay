from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.orm import Session
from typing import List
import shutil
import os
import uuid
from uuid import UUID
from PIL import Image

from db.database import get_db
from db.model import Product, ProductImage, ScanResult, User, FarmerProfile
from db.schemas import ProductResponse, ProductImageSchema, ProductImageScanResult
from authentication.OAuth2 import get_current_user
from services.disease_detector import analyze_image, get_supported, SUPPORTED_CROPS
from services.cloudinary_service import upload_image_to_cloudinary

router = APIRouter(prefix="/products", tags=["Products"])

UPLOAD_DIR = "/var/data/uploads" if os.path.exists("/var/data") else "uploads"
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
        # Check for common camera EXIF tags: Make, Model, DateTime, Software
        camera_tags = {0x010F, 0x0110, 0x9003, 0x0131, 0x8298, 0x8825}
        found = any(tag in exif for tag in camera_tags)
        img.close()
        return found
    except Exception:
        return False


def _save_image_locally(image: UploadFile, upload_dir: str):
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
    file_path = os.path.join(upload_dir, file_name)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(image.file, buffer)

    return file_path, file_name


@router.post("/upload")
def upload_product(
    name: str = Form(...),
    description: str = Form(None),
    price: float = Form(...),
    available_quantity: int = Form(...),
    unit: str = Form(...),
    crop_type: str = Form("auto"),
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "farmer":
        raise HTTPException(403, "Only farmers can upload products")

    valid = db.query(FarmerProfile).filter(FarmerProfile.user_id == current_user.id).first()
    if not valid:
        raise HTTPException(403, "You dont yet have a market place profile")

    if crop_type != "auto":
        if crop_type.lower() not in SUPPORTED_CROPS:
            raise HTTPException(
                400,
                f"Crop not supported. Allowed: {', '.join(SUPPORTED_CROPS)}"
            )

    product = Product(
        farmer_id=current_user.id,
        name=name,
        description=description,
        price=price,
        available_quantity=available_quantity,
        unit=unit,
        scan_status="pending",
        is_approved=False,
    )
    db.add(product)
    db.commit()
    db.refresh(product)

    try:
        file_path, file_name = _save_image_locally(image, UPLOAD_DIR)
    except HTTPException:
        db.delete(product)
        db.commit()
        raise

    if not _has_camera_exif(file_path):
        if os.path.exists(file_path):
            os.remove(file_path)
        db.delete(product)
        db.commit()
        raise HTTPException(400, "Image must be taken with your camera. Gallery uploads and screenshots are not allowed.")

    image.file.seek(0)
    try:
        cloudinary_url = upload_image_to_cloudinary(image)
    except Exception:
        if os.path.exists(file_path):
            os.remove(file_path)
        db.delete(product)
        db.commit()
        raise HTTPException(500, "Failed to upload image to Cloudinary")

    product_image = ProductImage(
        product_id=product.id,
        image_url=cloudinary_url,
    )
    db.add(product_image)
    db.commit()
    db.refresh(product_image)

    result = analyze_image(file_path, crop_type)

    if os.path.exists(file_path):
        os.remove(file_path)

    scan = ScanResult(
        image_id=product_image.id,
        disease_detected=not result["is_healthy"],
        disease_name=result["name"],
        status="scanned",
    )
    db.add(scan)

    product.scan_status = "scanned"
    product.is_approved = True
    db.commit()
    db.refresh(product)

    return {
        "message": "Product uploaded successfully",
        "scan_status": product.scan_status,
        "is_approved": product.is_approved,
        "product_id": str(product.id),
        "image_url": product_image.image_url,
        "crop_type": result.get("crop_type"),
        "issue_type": result.get("issue_type"),
        "name": result.get("name"),
        "treatment": result.get("treatment"),
    }


@router.get("/all", response_model=List[ProductResponse])
def get_verified_products(db: Session = Depends(get_db)):
    from sqlalchemy.orm import joinedload
    return db.query(Product).options(
        joinedload(Product.images).joinedload(ProductImage.scan_result),
        joinedload(Product.farmer).joinedload(User.farmer_profile)
    ).filter(
        Product.scan_status == "scanned",
        Product.is_approved == True,
    ).all()


@router.get("/specific/{product_id}")
def get_single_product(product_id: UUID, db: Session = Depends(get_db)):
    product = db.query(Product).filter(
        Product.id == product_id,
        Product.is_approved == True,
    ).first()
    if not product:
        raise HTTPException(404, "Product not found")
    return product


@router.delete("/{product_id}")
def delete_product(
    product_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(404, "Product not found")
    if product.farmer_id != current_user.id:
        raise HTTPException(403, "Not authorized")
    if product.order_items:
        raise HTTPException(400, "Ordered item cannot be deleted")

    for img in product.images:
        img_path = os.path.join(UPLOAD_DIR, os.path.basename(img.image_url))
        if os.path.exists(img_path):
            os.remove(img_path)

    db.delete(product)
    db.commit()
    return {"message": "Product deleted successfully"}


@router.get("/my-products", response_model=List[ProductResponse])
def get_my_products(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Product).filter(Product.farmer_id == current_user.id).all()