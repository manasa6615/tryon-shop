from datetime import datetime
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import or_

from auth import get_current_user
from db import Product, User, get_db

router = APIRouter(prefix="/products", tags=["Products"])


# -----------------------------------------------------------------------------
# Pydantic Schemas
# -----------------------------------------------------------------------------
class ProductResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    category: str
    price: float
    sizes: List[str]
    size_chart: Optional[Dict[str, Dict[str, float]]] = None
    image_url: str
    created_at: datetime

    class Config:
        from_attributes = True


class SizeRecommendationResponse(BaseModel):
    product_id: int
    recommended_size: Optional[str] = None
    confidence_note: str
    has_measurements: bool
    user_measurements: Optional[Dict[str, Optional[float]]] = None
    size_measurements: Optional[Dict[str, float]] = None


# -----------------------------------------------------------------------------
# Product Routes
# -----------------------------------------------------------------------------
@router.get("", response_model=List[ProductResponse])
def get_products(
    category: Optional[str] = Query(
        None,
        description="Filter by apparel category: upper_body, lower_body, or dress",
    ),
    search: Optional[str] = Query(
        None,
        description="Search text to match against product name or description",
    ),
    min_price: Optional[float] = Query(
        None,
        ge=0,
        description="Minimum product price filter",
    ),
    max_price: Optional[float] = Query(
        None,
        ge=0,
        description="Maximum product price filter",
    ),
    db: Session = Depends(get_db),
):
    """
    List all catalog products with optional filtering by category, search text,
    and price range. Products represent real clothing garments.
    """
    query = db.query(Product)

    # Filter by category (upper_body | lower_body | dress)
    if category:
        query = query.filter(Product.category == category.lower().strip())

    # Search filter matching product name or description (case-insensitive)
    if search:
        search_term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Product.name.ilike(search_term),
                Product.description.ilike(search_term),
            )
        )

    # Min price filter
    if min_price is not None:
        query = query.filter(Product.price >= min_price)

    # Max price filter
    if max_price is not None:
        query = query.filter(Product.price <= max_price)

    # Order by newest first
    products = query.order_by(Product.id.asc()).all()
    return products


@router.get("/{product_id}/recommended-size", response_model=SizeRecommendationResponse)
def get_recommended_size(
    product_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Compare the logged-in user's chest, waist, and hips measurements with
    the product's size_chart. Returns the closest size that is not smaller
    than the body in any measurement, plus an informative confidence note.
    """
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found.",
        )

    u_chest = current_user.chest_cm
    u_waist = current_user.waist_cm
    u_hips = current_user.hips_cm

    user_meas = {
        "chest_cm": u_chest,
        "waist_cm": u_waist,
        "hips_cm": u_hips,
    }

    # If all 3 measurements are missing, prompt user to add them in profile
    if u_chest is None and u_waist is None and u_hips is None:
        return SizeRecommendationResponse(
            product_id=product.id,
            recommended_size=None,
            confidence_note="Measurements missing in profile. Add your chest, waist, and hips in your Fit Profile to get an accurate size recommendation.",
            has_measurements=False,
            user_measurements=user_meas,
        )

    # If product does not have a size chart
    if not product.size_chart:
        default_size = product.sizes[0] if product.sizes else "M"
        return SizeRecommendationResponse(
            product_id=product.id,
            recommended_size=default_size,
            confidence_note="Standard size (no detailed measurement chart available).",
            has_measurements=True,
            user_measurements=user_meas,
        )

    # Evaluate sizes from the chart
    qualifying_sizes = []

    for sz, chart in product.size_chart.items():
        c_chest = chart.get("chest")
        c_waist = chart.get("waist")
        c_hips = chart.get("hips")

        is_smaller = False
        diff_sum = 0.0
        diff_count = 0

        # Check Chest
        if u_chest is not None and c_chest is not None:
            if c_chest < u_chest:
                is_smaller = True
            else:
                diff_sum += (c_chest - u_chest)
                diff_count += 1

        # Check Waist
        if u_waist is not None and c_waist is not None:
            if c_waist < u_waist:
                is_smaller = True
            else:
                diff_sum += (c_waist - u_waist)
                diff_count += 1

        # Check Hips
        if u_hips is not None and c_hips is not None:
            if c_hips < u_hips:
                is_smaller = True
            else:
                diff_sum += (c_hips - u_hips)
                diff_count += 1

        # Must not be smaller in any measurement
        if not is_smaller and diff_count > 0:
            qualifying_sizes.append((sz, diff_sum, diff_count, chart))

    # Determine best fit
    if qualifying_sizes:
        # Sort by smallest difference (closest size not smaller than the body)
        qualifying_sizes.sort(key=lambda x: x[1])
        best_size, diff_sum, diff_count, best_chart = qualifying_sizes[0]
        avg_diff = diff_sum / max(diff_count, 1)

        if avg_diff <= 3.0:
            confidence = f"High confidence: Tailored fit ({best_size}). Exact contour with comfortable ease."
        elif avg_diff <= 6.5:
            confidence = f"High confidence: Classic fit ({best_size}) with natural ease."
        else:
            confidence = f"Comfortable fit ({best_size}): Relaxed drape. Size down if you prefer a snug fit."

        # Add note if user missed some measurements
        missing_fields = [k for k, v in [("chest", u_chest), ("waist", u_waist), ("hips", u_hips)] if v is None]
        if missing_fields:
            confidence += f" (Tip: add {', '.join(missing_fields)} to your profile for even greater precision)"

        return SizeRecommendationResponse(
            product_id=product.id,
            recommended_size=best_size,
            confidence_note=confidence,
            has_measurements=True,
            user_measurements=user_meas,
            size_measurements=best_chart,
        )
    else:
        # User is larger than all available sizes in chart -> pick largest size with advisory note
        all_sizes = list(product.size_chart.keys())
        largest_size = all_sizes[-1] if all_sizes else "XL"
        largest_chart = product.size_chart.get(largest_size, {})

        return SizeRecommendationResponse(
            product_id=product.id,
            recommended_size=largest_size,
            confidence_note=f"Your measurements exceed standard chart bounds. {largest_size} is the largest available size and will fit close to the body.",
            has_measurements=True,
            user_measurements=user_meas,
            size_measurements=largest_chart,
        )


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(product_id: int, db: Session = Depends(get_db)):
    """
    Retrieve single product details including size options and measurements chart.
    """
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found",
        )
    return product
