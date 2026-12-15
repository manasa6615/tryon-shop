from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from auth import get_current_user
from db import CartItem, Order, OrderItem, Product, User, WishlistItem, get_db

TAX_RATE = Decimal("0.08")


def round_currency(value: float | Decimal) -> float:
    """Round currency values to 2 decimal places using standard half-up rounding."""
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def calculate_order_totals(subtotal: float | Decimal) -> tuple[float, float, float]:
    """Compute (subtotal, tax_amount, total_amount) consistently across cart and checkout."""
    sub = round_currency(subtotal)
    tax = round_currency(Decimal(str(sub)) * TAX_RATE)
    total = round_currency(Decimal(str(sub)) + Decimal(str(tax)))
    return sub, tax, total

# -----------------------------------------------------------------------------
# Routers Setup
# -----------------------------------------------------------------------------
cart_router = APIRouter(prefix="/cart", tags=["Cart"])
wishlist_router = APIRouter(prefix="/wishlist", tags=["Wishlist"])
orders_router = APIRouter(prefix="/orders", tags=["Orders & Checkout"])


# -----------------------------------------------------------------------------
# Pydantic Schemas
# -----------------------------------------------------------------------------
class CartItemAddRequest(BaseModel):
    product_id: int
    size: str
    quantity: int = Field(default=1, ge=1, le=50)


class CartItemUpdateRequest(BaseModel):
    quantity: int = Field(ge=0, le=50)


class CartItemResponse(BaseModel):
    id: int
    product_id: int
    product_name: str
    product_image: str
    price: float
    size: str
    quantity: int
    line_total: float

    class Config:
        from_attributes = True


class CartSummaryResponse(BaseModel):
    items: List[CartItemResponse]
    total_items: int
    subtotal: float
    tax_amount: float = 0.0
    total: float = 0.0


class ShippingAddressRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    address_line: str = Field(..., min_length=5, max_length=200)
    city: str = Field(..., min_length=2, max_length=100)
    postal_code: str = Field(..., min_length=2, max_length=20)
    country: str = Field(default="United States", max_length=100)
    phone: Optional[str] = Field(None, max_length=30)


class OrderItemResponse(BaseModel):
    id: int
    product_id: Optional[int]
    product_name: str
    product_image: str
    size: str
    price: float
    quantity: int
    line_total: float

    class Config:
        from_attributes = True


class OrderResponse(BaseModel):
    id: int
    subtotal: float = 0.0
    tax_amount: float = 0.0
    total_amount: float
    status: str
    shipping_address: Dict[str, Any]
    created_at: datetime
    items: List[OrderItemResponse]

    class Config:
        from_attributes = True


# -----------------------------------------------------------------------------
# 1. Cart Endpoints
# -----------------------------------------------------------------------------
@cart_router.get("", response_model=CartSummaryResponse)
def get_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieve all items in the authenticated user's cart along with subtotal.
    """
    cart_items = (
        db.query(CartItem)
        .filter(CartItem.user_id == current_user.id)
        .order_by(CartItem.created_at.desc())
        .all()
    )

    items_response = []
    subtotal = 0.0
    total_items = 0

    for item in cart_items:
        prod = item.product
        price = prod.price if prod else 0.0
        line_total = round(price * item.quantity, 2)
        subtotal += line_total
        total_items += item.quantity

        items_response.append(
            CartItemResponse(
                id=item.id,
                product_id=item.product_id,
                product_name=prod.name if prod else "Unknown Product",
                product_image=prod.image_url if prod else "",
                price=price,
                size=item.size,
                quantity=item.quantity,
                line_total=line_total,
            )
        )

    sub, tax_amount, total = calculate_order_totals(subtotal)

    return CartSummaryResponse(
        items=items_response,
        total_items=total_items,
        subtotal=sub,
        tax_amount=tax_amount,
        total=total,
    )


@cart_router.post("", response_model=CartSummaryResponse, status_code=status.HTTP_201_CREATED)
def add_to_cart(
    request: CartItemAddRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Add a garment to the cart. If the same product and size already exists in the cart,
    increments the quantity.
    """
    product = db.query(Product).filter(Product.id == request.product_id).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {request.product_id} not found.",
        )

    # Validate size against product sizes list
    if request.size not in (product.sizes or []):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Size '{request.size}' is not valid for this product. Available sizes: {product.sizes}",
        )

    # Check for existing item with identical size
    existing = (
        db.query(CartItem)
        .filter(
            CartItem.user_id == current_user.id,
            CartItem.product_id == request.product_id,
            CartItem.size == request.size,
        )
        .first()
    )

    if existing:
        existing.quantity += request.quantity
    else:
        new_item = CartItem(
            user_id=current_user.id,
            product_id=request.product_id,
            size=request.size,
            quantity=request.quantity,
        )
        db.add(new_item)

    db.commit()
    return get_cart(current_user=current_user, db=db)


@cart_router.put("/{item_id}", response_model=CartSummaryResponse)
def update_cart_item(
    item_id: int,
    request: CartItemUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update item quantity in cart. If quantity is 0, removes the item.
    """
    item = (
        db.query(CartItem)
        .filter(CartItem.id == item_id, CartItem.user_id == current_user.id)
        .first()
    )
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found.",
        )

    if request.quantity <= 0:
        db.delete(item)
    else:
        item.quantity = request.quantity

    db.commit()
    return get_cart(current_user=current_user, db=db)


@cart_router.delete("/{item_id}", response_model=CartSummaryResponse)
def remove_cart_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Remove a specific item from the cart.
    """
    item = (
        db.query(CartItem)
        .filter(CartItem.id == item_id, CartItem.user_id == current_user.id)
        .first()
    )
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found.",
        )

    db.delete(item)
    db.commit()
    return get_cart(current_user=current_user, db=db)


@cart_router.delete("", response_model=Dict[str, str])
def clear_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Clear all items in the user's cart.
    """
    db.query(CartItem).filter(CartItem.user_id == current_user.id).delete()
    db.commit()
    return {"message": "Cart cleared successfully."}


# -----------------------------------------------------------------------------
# 2. Wishlist Endpoints
# -----------------------------------------------------------------------------
@wishlist_router.get("")
def get_wishlist(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get all wishlist items for the authenticated user.
    """
    items = (
        db.query(WishlistItem)
        .filter(WishlistItem.user_id == current_user.id)
        .order_by(WishlistItem.created_at.desc())
        .all()
    )

    results = []
    for item in items:
        prod = item.product
        if prod:
            results.append({
                "id": item.id,
                "product_id": prod.id,
                "name": prod.name,
                "category": prod.category,
                "price": prod.price,
                "image_url": prod.image_url,
                "sizes": prod.sizes,
            })
    return results


@wishlist_router.post("/{product_id}")
def toggle_wishlist(
    product_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Toggle a product into or out of the user's wishlist.
    """
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found.",
        )

    existing = (
        db.query(WishlistItem)
        .filter(
            WishlistItem.user_id == current_user.id,
            WishlistItem.product_id == product_id,
        )
        .first()
    )

    if existing:
        db.delete(existing)
        db.commit()
        return {"in_wishlist": False, "message": "Removed from wishlist."}
    else:
        new_item = WishlistItem(user_id=current_user.id, product_id=product_id)
        db.add(new_item)
        db.commit()
        return {"in_wishlist": True, "message": "Added to wishlist."}


# -----------------------------------------------------------------------------
# 3. Orders & Checkout Endpoints
# -----------------------------------------------------------------------------
@orders_router.post("/checkout", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def checkout(
    shipping: ShippingAddressRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Mock checkout: creates an order from current cart items, snapshots item prices,
    clears the cart, and marks order as completed.
    """
    cart_items = (
        db.query(CartItem)
        .filter(CartItem.user_id == current_user.id)
        .all()
    )

    if not cart_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your shopping cart is empty. Add products before checking out.",
        )

    # Calculate subtotal, 8% tax, and total consistently with frontend
    subtotal = 0.0
    order_items_to_create = []

    for c_item in cart_items:
        prod = c_item.product
        price = prod.price if prod else 0.0
        line_total = round_currency(price * c_item.quantity)
        subtotal += line_total

        order_items_to_create.append(
            OrderItem(
                product_id=c_item.product_id,
                product_name=prod.name if prod else "Apparel Garment",
                product_image=prod.image_url if prod else "",
                size=c_item.size,
                price=price,
                quantity=c_item.quantity,
            )
        )

    sub, tax_amount, total_amount = calculate_order_totals(subtotal)

    # Create Order
    new_order = Order(
        user_id=current_user.id,
        total_amount=total_amount,
        status="confirmed",
        shipping_address=shipping.model_dump(),
        items=order_items_to_create,
    )
    db.add(new_order)

    # Clear Cart
    db.query(CartItem).filter(CartItem.user_id == current_user.id).delete()

    db.commit()
    db.refresh(new_order)

    # Format response
    response_items = [
        OrderItemResponse(
            id=oi.id,
            product_id=oi.product_id,
            product_name=oi.product_name,
            product_image=oi.product_image,
            size=oi.size,
            price=oi.price,
            quantity=oi.quantity,
            line_total=round_currency(oi.price * oi.quantity),
        )
        for oi in new_order.items
    ]

    return OrderResponse(
        id=new_order.id,
        subtotal=sub,
        tax_amount=tax_amount,
        total_amount=new_order.total_amount,
        status=new_order.status,
        shipping_address=new_order.shipping_address,
        created_at=new_order.created_at,
        items=response_items,
    )


def _serialize_order(order: Order) -> OrderResponse:
    """Serialize an Order ORM instance with computed subtotal and tax breakdown."""
    items = [
        OrderItemResponse(
            id=oi.id,
            product_id=oi.product_id,
            product_name=oi.product_name,
            product_image=oi.product_image,
            size=oi.size,
            price=oi.price,
            quantity=oi.quantity,
            line_total=round_currency(oi.price * oi.quantity),
        )
        for oi in order.items
    ]
    subtotal = round_currency(sum(item.line_total for item in items))
    tax_amount = round_currency(max(order.total_amount - subtotal, 0.0))
    return OrderResponse(
        id=order.id,
        subtotal=subtotal,
        tax_amount=tax_amount,
        total_amount=order.total_amount,
        status=order.status,
        shipping_address=order.shipping_address,
        created_at=order.created_at,
        items=items,
    )


@orders_router.get("", response_model=List[OrderResponse])
def get_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns order history for the authenticated user, newest first.
    """
    orders = (
        db.query(Order)
        .filter(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )

    return [_serialize_order(order) for order in orders]


@orders_router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get detailed breakdown of a specific order (owner only).
    """
    order = (
        db.query(Order)
        .filter(Order.id == order_id, Order.user_id == current_user.id)
        .first()
    )
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order #{order_id} not found.",
        )

    return _serialize_order(order)
