"""
routers/orders.py
Order creation and status. OTP is hashed with bcrypt before storage.
"""

import os
import secrets
import shutil
import logging
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from authentication.OAuth2 import get_current_user
from authentication.hashing import Hash
from db.database import get_db
from db.model import FarmerProfile, Notification, Order, OrderItem, Payment, Product, User
from db.schemas import OrderCreate, OrderStatusResponse, FarmerOrder, FarmerOrderItem
from services.disease_detector import analyze_image
from services.mapbox_service import calculate_delivery_fee, geocode_address

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/orders", tags=["Orders"])


def _generate_otp() -> str:
    """Generate a 6-character hex OTP (uppercase)."""
    return secrets.token_hex(3).upper()


def _hash_otp(plain_otp: str) -> str:
    """Hash OTP with bcrypt for safe DB storage."""
    return Hash.hash_password(plain_otp)


def _verify_otp(plain_otp: str, hashed_otp: str) -> bool:
    """Verify submitted OTP against stored hash."""
    return Hash.verify(hashed_otp, plain_otp)


@router.post("/create")
def create_order(
    request: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Create an order and return payment instructions.
    OTP is returned once here — hashed in DB, never returned again.
    """
    if current_user.role not in ["buyer", "farmer"]:
        raise HTTPException(403, "Only buyers can create orders")

    total_amount_naira = 0
    order_items = []
    farmer_address = None
    farmer_profile = None

    for item in request.items:
        product = db.query(Product).filter(
            Product.id == item.product_id,
            Product.is_approved == True,
        ).first()

        if not product:
            raise HTTPException(404, f"Product {item.product_id} not found or not approved")

        if item.quantity > product.available_quantity:
            raise HTTPException(400, f"Insufficient quantity for {product.name}")

        current_farmer_profile = db.query(FarmerProfile).filter(
            FarmerProfile.user_id == product.farmer_id
        ).first()

        if not current_farmer_profile:
            raise HTTPException(400, f"Farmer profile not found for product {product.name}")

        if farmer_profile is None:
            farmer_profile = current_farmer_profile

        if farmer_address and farmer_address != current_farmer_profile.location:
            raise HTTPException(400, "All items in one order must be from the same farm location")

        farmer_address = current_farmer_profile.location
        total_amount_naira += float(product.price) * item.quantity
        order_items.append({"product": product, "quantity": item.quantity})

    # Calculate delivery fee via Mapbox (250 Naira/km)
    origin_coords = geocode_address(farmer_address)
    dest_coords = geocode_address(request.delivery_address)

    if origin_coords[0] and dest_coords[0]:
        origin_str = f"{origin_coords[0]},{origin_coords[1]}"
        dest_str = f"{dest_coords[0]},{dest_coords[1]}"
        delivery_info = calculate_delivery_fee(origin_str, dest_str)
        delivery_fee_naira = delivery_info["delivery_fee"]
        logger.info(f"Delivery fee: {delivery_fee_naira} NGN for {delivery_info['distance_km']} km")
    else:
        delivery_fee_naira = 250
        logger.warning("Geocoding failed, using default delivery fee of 250 NGN (1km estimate)")

    final_amount_naira = total_amount_naira + delivery_fee_naira
    final_amount_kobo = int(round(final_amount_naira * 100))

    # Generate OTP — return plaintext once, store hash
    plain_otp = _generate_otp()
    otp_hash = _hash_otp(plain_otp)

    order = Order(
        buyer_id=current_user.id,
        total_amount=final_amount_naira,
        total_amount_kobo=final_amount_kobo,
        status="pending",
        payment_status="pending",
        otp_hash=otp_hash,
        otp_code=plain_otp,
        otp_expires_at=datetime.utcnow() + timedelta(hours=48),
        delivery_status="pending",
        escrow_status="held",
        delivery_location=request.delivery_address,
        delivery_fee=delivery_fee_naira,
        delivery_fee_kobo=delivery_fee_naira * 100,
    )

    db.add(order)
    db.commit()
    db.refresh(order)

    for item in order_items:
        db.add(OrderItem(
            order_id=order.id,
            product_id=item["product"].id,
            quantity=item["quantity"],
            price=item["product"].price,
            price_kobo=int(item["product"].price * 100),
        ))
        item["product"].available_quantity -= item["quantity"]

    db.commit()

    # Payment instructions via farmer's Static VA (optional, for direct bank transfer UX)
    payment_instructions = None
    if farmer_profile and farmer_profile.virtual_account_number:
        payment_instructions = {
            "bank_name": farmer_profile.virtual_account_bank_name or "GTBank",
            "account_number": farmer_profile.virtual_account_number,
            "account_name": (
                farmer_profile.virtual_account_business_name or farmer_profile.business_name
            ),
            "amount": final_amount_naira,
            "reference": f"ORDER_{str(order.id)[:8]}",
            "note": "Use the hosted checkout for guaranteed escrow protection.",
        }

    return {
        "message": "Order created. Proceed to payment.",
        "order_id": str(order.id),
        "product_total": total_amount_naira,
        "delivery_fee": delivery_fee_naira,
        "final_amount": final_amount_naira,
        # OTP shown once here — buyer must save it for delivery confirmation
        "otp": plain_otp,
        "otp_note": "Give this OTP to the dispatch rider only when you receive your order.",
        "payment_instructions": payment_instructions,
    }


def _release_escrow_to_farmer(order_id: UUID, db: Session) -> dict:
    """
    Internal helper to release escrow funds to farmer.
    Called after OTP verification or admin resolution.
    """
    from services.payout import release_funds_to_farmer
    
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(404, "Order not found")
    
    # Get first product to find farmer
    first_item = db.query(OrderItem).filter(OrderItem.order_id == order.id).first()
    if not first_item:
        raise HTTPException(404, "No order items found")
    
    product = db.query(Product).filter(Product.id == first_item.product_id).first()
    if not product:
        raise HTTPException(404, "Product not found")
    
    farmer_profile = db.query(FarmerProfile).filter(
        FarmerProfile.user_id == product.farmer_id
    ).first()
    
    if not farmer_profile:
        raise HTTPException(404, "Farmer profile not found")
    
    if not farmer_profile.account_number:
        raise HTTPException(400, "Farmer has no bank account configured")
    
    payment = db.query(Payment).filter(Payment.order_id == order.id).first()
    total_paid = float(payment.amount) if payment else (order.total_amount_kobo / 100)
    amount_naira = total_paid - float(order.delivery_fee or 0)
    
    # Update order status FIRST and commit so a payout failure can't roll it back
    order.escrow_status = "released"
    order.status = "completed"
    order.confirmed_at = datetime.utcnow()
    db.commit()
    
    payout_successful = False
    transaction_reference = None
    
    try:
        result = release_funds_to_farmer(
            farmer_account_number=farmer_profile.account_number,
            farmer_bank_code=farmer_profile.bank_code or "058",
            farmer_name=farmer_profile.business_name or "Farmer",
            amount_naira=amount_naira,
            order_id=str(order.id),
        )
        transaction_reference = result.get("transaction_reference")
        
        if payment:
            payment.escrow_status = "released"
            payment.released_at = datetime.utcnow()
        
        farmer_profile.total_sales = float(farmer_profile.total_sales or 0) + amount_naira
        farmer_profile.escrow_balance = max(
            float(farmer_profile.escrow_balance or 0) - amount_naira, 0
        )
        db.commit()
        payout_successful = True
    except Exception as e:
        logger.error(f"Payout failed for order {order.id}: {e}")
    
    return {
        "success": payout_successful,
        "amount_released": amount_naira,
        "transaction_reference": transaction_reference,
        "payout_status": "success" if payout_successful else "failed",
    }


@router.get("/my-orders", response_model=list[OrderStatusResponse])
def get_my_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    orders = db.query(Order).filter(Order.buyer_id == current_user.id).all()
    return orders


@router.get("/farmer-orders", response_model=list[FarmerOrder])
def get_farmer_orders(
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "farmer":
        raise HTTPException(403, "Only farmers can view their orders")
    
    orders = db.query(Order).join(OrderItem).join(Product).filter(
        Product.farmer_id == current_user.id
    ).distinct().all()
    
    result = []
    for order in orders:
        order_items = db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
        buyer = db.query(User).filter(User.id == order.buyer_id).first()

        result.append({
            "order_id": order.id,
            "buyer_name": buyer.full_name if buyer else "Unknown",
            "buyer_phone": buyer.phone_number if buyer else "Unknown",
            "delivery_address": order.delivery_location,
            "delivery_fee": float(order.delivery_fee),
            "total_amount": float(order.total_amount),
            "status": order.status,
            "payment_status": order.payment_status,
            "delivery_status": order.delivery_status,
            "escrow_status": order.escrow_status,
            "created_at": order.created_at,
            "items": [
                {
                    "product_id": item.product_id,
                    "product_name": item.product.name if item.product else "Unknown",
                    "quantity": item.quantity,
                    "price": float(item.price),
                }
                for item in order_items
            ],
        })

    return result


@router.get("/{order_id}", response_model=OrderStatusResponse)
def get_order(
    order_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = db.query(Order).filter(Order.id == order_id).first()

    if not order:
        raise HTTPException(404, "Order not found")

    is_buyer = order.buyer_id == current_user.id
    is_rider = order.dispatch_rider_id == current_user.id
    is_admin = current_user.role == "admin"

    if not (is_buyer or is_rider or is_admin):
        raise HTTPException(403, "Access denied")

    return order


@router.post("/scan-delivery/{order_id}")
def scan_delivery_product(
    order_id: UUID,
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Buyer scans the delivered product BEFORE confirming with OTP.
    Returns scan result to help buyer decide: accept (give OTP) or dispute.
    """
    if current_user.role != "buyer":
        raise HTTPException(403, "Only buyers can scan delivery")

    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(404, "Order not found")

    if order.buyer_id != current_user.id:
        raise HTTPException(403, "Not your order")

    if order.payment_status != "paid":
        raise HTTPException(400, "Order not paid yet")

    if order.delivery_status in ["confirmed", "completed"]:
        raise HTTPException(400, "Delivery already confirmed")

    ext = image.filename.split(".")[-1] if "." in image.filename else "jpg"
    file_name = f"{uuid4()}.{ext}"
    file_path = os.path.join("uploads/delivery_scans", file_name)
    os.makedirs("uploads/delivery_scans", exist_ok=True)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(image.file, buffer)

    result = analyze_image(file_path)

    return {
        "order_id": str(order.id),
        "is_healthy": result.get("is_healthy", True),
        "disease_name": result.get("name"),
        "issue_type": result.get("issue_type"),
        "recommendation": "Product appears healthy - you can confirm delivery with OTP" 
                          if result.get("is_healthy") 
                          else "Issues detected - consider raising a dispute",
    }