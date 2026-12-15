"use client";

import React, { useState, useEffect, Suspense } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useCart } from "@/context/CartContext";
import { api } from "@/lib/api";
import TryOnModal from "@/components/TryOnModal";

function ProductDetailContent() {
  const params = useParams();
  const router = useRouter();
  const productId = params?.id;

  const { isAuthenticated } = useAuth();
  const { addToCart } = useCart();

  const [product, setProduct] = useState(null);
  const [selectedSize, setSelectedSize] = useState("");
  const [loading, setLoading] = useState(true);
  const [addingToCart, setAddingToCart] = useState(false);
  const [addedSuccess, setAddedSuccess] = useState(false);
  const [error, setError] = useState(null);
  const [showSizeGuide, setShowSizeGuide] = useState(false);
  const [tryonModalOpen, setTryonModalOpen] = useState(false);
  const [inWishlist, setInWishlist] = useState(false);
  const [activeImageIndex, setActiveImageIndex] = useState(0);

  // Size recommendation state
  const [recommendation, setRecommendation] = useState(null);
  const [loadingRec, setLoadingRec] = useState(false);

  useEffect(() => {
    async function fetchProductAndRecommendation() {
      if (!productId) return;
      setLoading(true);
      setError(null);
      try {
        const data = await api.get(`/products/${productId}`);
        setProduct(data);
        let initialSize = data.sizes && data.sizes.length > 0 ? data.sizes[0] : "";

        // If authenticated, fetch personalized size recommendation and wishlist status
        if (isAuthenticated) {
          setLoadingRec(true);
          const [recResult, wishlistResult] = await Promise.allSettled([
            api.get(`/products/${productId}/recommended-size`),
            api.get("/wishlist"),
          ]);

          if (recResult.status === "fulfilled") {
            const recData = recResult.value;
            setRecommendation(recData);
            if (recData?.recommended_size) {
              // Pre-select the recommended size!
              initialSize = recData.recommended_size;
            }
          } else {
            console.warn("Could not load size recommendation:", recResult.reason);
          }

          if (wishlistResult.status === "fulfilled" && Array.isArray(wishlistResult.value)) {
            const pidNum = Number(productId);
            setInWishlist(wishlistResult.value.some((item) => Number(item.product_id) === pidNum));
          } else if (wishlistResult.status === "rejected") {
            console.warn("Could not load wishlist status:", wishlistResult.reason);
          }

          setLoadingRec(false);
        } else {
          setInWishlist(false);
        }

        setSelectedSize(initialSize);
      } catch (err) {
        console.error("Failed to load product:", err);
        setError(err.message || "Product not found or unavailable.");
      } finally {
        setLoading(false);
      }
    }

    fetchProductAndRecommendation();
  }, [productId, isAuthenticated]);

  const handleAddToCart = async () => {
    if (!isAuthenticated) {
      router.push(`/login?redirect=/products/${productId}`);
      return;
    }

    if (!selectedSize) {
      alert("Please select a size first.");
      return;
    }

    setAddingToCart(true);
    setAddedSuccess(false);

    try {
      await addToCart(product.id, selectedSize, 1);
      setAddedSuccess(true);
      setTimeout(() => setAddedSuccess(false), 3000);
    } catch (err) {
      alert(err.message || "Failed to add to cart.");
    } finally {
      setAddingToCart(false);
    }
  };

  const handleToggleWishlist = async () => {
    if (!isAuthenticated) {
      router.push(`/login?redirect=/products/${productId}`);
      return;
    }
    try {
      const res = await api.post(`/wishlist/${productId}`);
      setInWishlist(res.in_wishlist);
    } catch (err) {
      console.warn("Wishlist toggle error:", err);
    }
  };

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 w-full animate-pulse">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-12">
          <div className="aspect-[3/4] bg-stone-200 rounded-3xl" />
          <div className="space-y-6">
            <div className="h-6 bg-stone-200 rounded w-1/4" />
            <div className="h-10 bg-stone-200 rounded w-3/4" />
            <div className="h-8 bg-stone-200 rounded w-1/3" />
            <div className="h-24 bg-stone-200 rounded w-full" />
            <div className="h-12 bg-stone-200 rounded-2xl w-full" />
          </div>
        </div>
      </div>
    );
  }

  if (error || !product) {
    return (
      <div className="max-w-xl mx-auto my-20 p-8 text-center bg-white rounded-3xl border border-stone-200 shadow-sm">
        <div className="w-12 h-12 rounded-full bg-red-50 text-red-600 flex items-center justify-center mx-auto text-xl mb-3">
          ✕
        </div>
        <h2 className="text-xl font-bold text-stone-900 mb-2">Product Not Found</h2>
        <p className="text-sm text-stone-500 mb-6">{error || "This item may have been removed or is unavailable."}</p>
        <Link
          href="/products"
          className="inline-flex px-6 py-3 rounded-full bg-stone-900 text-white text-sm font-semibold hover:bg-stone-800 transition-all"
        >
          Back to Collection
        </Link>
      </div>
    );
  }

  const galleryImages = [product.image_url, product.image_url];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-16 w-full">
      {/* BREADCRUMB */}
      <nav className="text-xs text-stone-600 mb-8 flex items-center gap-2">
        <Link href="/" className="hover:text-stone-900">Home</Link>
        <span>/</span>
        <Link href="/products" className="hover:text-stone-900">Collection</Link>
        <span>/</span>
        <span className="text-stone-900 font-semibold truncate max-w-xs">{product.name}</span>
      </nav>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-12 lg:gap-16">
        {/* 1. IMAGE GALLERY */}
        <div className="space-y-4">
          <div className="relative aspect-[3/4] bg-stone-100 rounded-3xl overflow-hidden shadow-sm border border-stone-200">
            <img
              src={galleryImages[activeImageIndex]}
              alt={product.name}
              className="w-full h-full object-cover"
            />
            <span className="absolute top-4 left-4 px-3 py-1.5 rounded-full text-xs font-bold uppercase tracking-wider bg-white/95 backdrop-blur-sm text-stone-900 shadow-sm">
              {product.category.replace("_", " ")}
            </span>
            <button
              onClick={handleToggleWishlist}
              className="absolute top-4 right-4 p-3 rounded-full bg-white/90 backdrop-blur-sm hover:bg-white text-stone-800 shadow-sm transition-all"
              title="Save to Wishlist"
              id="wishlist-toggle-btn"
            >
              <svg
                className={`w-5 h-5 ${inWishlist ? "fill-red-500 text-red-500" : "fill-none text-stone-700"}`}
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth="2"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z"
                />
              </svg>
            </button>
          </div>

          <div className="flex gap-3">
            {galleryImages.map((img, idx) => (
              <button
                key={idx}
                onClick={() => setActiveImageIndex(idx)}
                className={`w-20 h-24 rounded-xl overflow-hidden border-2 transition-all ${
                  activeImageIndex === idx ? "border-stone-900 shadow-sm" : "border-transparent opacity-70 hover:opacity-100"
                }`}
              >
                <img src={img} alt={`View ${idx + 1}`} className="w-full h-full object-cover" />
              </button>
            ))}
          </div>
        </div>

        {/* 2. PRODUCT DETAILS & ACTIONS */}
        <div className="flex flex-col justify-between space-y-8">
          <div>
            <div className="inline-block px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-amber-50 text-amber-800 border border-amber-200 mb-3">
              ✦ Real Flat-Lay Garment
            </div>

            <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-stone-900">
              {product.name}
            </h1>

            <div className="mt-4 flex items-baseline gap-4">
              <span className="text-3xl font-extrabold text-stone-900">
                ${product.price.toFixed(2)}
              </span>
              <span className="text-xs text-emerald-700 font-semibold bg-emerald-50 px-2.5 py-1 rounded-full border border-emerald-200">
                In Stock & Ready for Virtual Try-On
              </span>
            </div>

            <p className="mt-6 text-sm sm:text-base text-stone-600 leading-relaxed font-normal">
              {product.description}
            </p>

            {/* SIZE SELECTOR & PERSONALIZED RECOMMENDATION */}
            <div className="mt-8 pt-6 border-t border-stone-200 space-y-3">
              
              {/* RECOMMENDED SIZE BANNER */}
              {isAuthenticated && recommendation?.recommended_size ? (
                <div className="p-3.5 bg-amber-500/10 border border-amber-500/30 rounded-2xl flex items-start gap-3">
                  <div className="w-6 h-6 rounded-lg bg-amber-500/20 text-amber-900 font-bold flex items-center justify-center text-xs flex-shrink-0 mt-0.5">
                    ✦
                  </div>
                  <div className="text-xs flex-1">
                    <p className="font-extrabold text-stone-900 text-sm">
                      Recommended size: <span className="text-amber-800 underline decoration-2">{recommendation.recommended_size}</span>
                    </p>
                    <p className="text-stone-600 mt-0.5 font-medium">
                      {recommendation.confidence_note}
                    </p>
                    <p className="text-[11px] text-stone-500 mt-1 italic border-t border-amber-200/50 pt-1">
                      ℹ️ Size recommendation is calculated from your physical tape measurements. The AI fitting room shows overall look &amp; drape, not exact tailored fit.
                    </p>
                  </div>
                </div>
              ) : isAuthenticated && recommendation?.has_measurements === false ? (
                <div className="p-3 bg-stone-100 rounded-2xl flex items-center justify-between text-xs text-stone-600 border border-stone-200/80">
                  <span>Want your exact size recommendation?</span>
                  <Link
                    href="/profile"
                    className="font-bold underline text-stone-900 hover:text-amber-800 ml-2"
                  >
                    Add measurements in Fit Profile →
                  </Link>
                </div>
              ) : !isAuthenticated ? (
                <div className="p-3 bg-stone-50 rounded-2xl flex items-center justify-between text-xs text-stone-600 border border-stone-200/80">
                  <span>Sign in to view personalized size recommendations</span>
                  <Link
                    href={`/login?redirect=/products/${productId}`}
                    className="font-bold underline text-stone-900 hover:text-amber-800 ml-2"
                  >
                    Log In →
                  </Link>
                </div>
              ) : null}

              <div className="flex items-center justify-between pt-2">
                <span className="text-xs font-bold uppercase tracking-wider text-stone-900">
                  Select Size
                </span>
                <button
                  type="button"
                  onClick={() => setShowSizeGuide(!showSizeGuide)}
                  className="text-xs font-bold text-amber-800 hover:text-amber-900 underline flex items-center gap-1"
                  id="size-guide-toggle-btn"
                >
                  <span>📏</span> Size &amp; Measurement Guide
                </button>
              </div>

              <div className="flex gap-2 flex-wrap">
                {product.sizes?.map((sz) => (
                  <button
                    key={sz}
                    onClick={() => setSelectedSize(sz)}
                    className={`min-w-[50px] py-2.5 px-4 rounded-xl text-sm font-bold border transition-all ${
                      selectedSize === sz
                        ? "bg-stone-900 text-white border-stone-900 shadow-sm"
                        : "bg-white text-stone-800 border-stone-200 hover:border-stone-400"
                    }`}
                    id={`size-btn-${sz}`}
                  >
                    {sz}
                  </button>
                ))}
              </div>

              {showSizeGuide && product.size_chart && (
                <div className="mt-4 p-4 rounded-2xl bg-stone-100 border border-stone-200 text-xs animate-in fade-in duration-150">
                  <p className="font-bold text-stone-900 mb-2">Size Measurements (Centimeters)</p>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse">
                      <thead>
                        <tr className="border-b border-stone-200 text-stone-500 font-semibold">
                          <th className="py-1.5 px-2">Size</th>
                          <th className="py-1.5 px-2">Chest (cm)</th>
                          <th className="py-1.5 px-2">Waist (cm)</th>
                          <th className="py-1.5 px-2">Hips (cm)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(product.size_chart).map(([sz, meas]) => (
                          <tr
                            key={sz}
                            className={`border-b border-stone-200/60 ${
                              selectedSize === sz ? "bg-amber-100/70 font-bold text-stone-900" : "text-stone-700"
                            }`}
                          >
                            <td className="py-1.5 px-2 font-bold">{sz}</td>
                            <td className="py-1.5 px-2">{meas.chest}</td>
                            <td className="py-1.5 px-2">{meas.waist}</td>
                            <td className="py-1.5 px-2">{meas.hips}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>

            {/* ACTION BUTTONS */}
            <div className="mt-8 space-y-3">
              <button
                type="button"
                onClick={handleAddToCart}
                disabled={addingToCart}
                className="w-full py-4 px-6 rounded-2xl bg-stone-900 hover:bg-stone-800 text-white font-bold text-sm shadow-md active:scale-[0.99] transition-all flex items-center justify-center gap-2 disabled:opacity-50"
                id="add-to-cart-btn"
              >
                {addingToCart ? (
                  <>
                    <svg className="animate-spin h-4 w-4 text-white" viewBox="0 0 24 24" fill="none">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
                    </svg>
                    Adding to Bag...
                  </>
                ) : addedSuccess ? (
                  <>✓ Added to Shopping Bag ({selectedSize})</>
                ) : (
                  <>Add to Bag — ${(product.price).toFixed(2)}</>
                )}
              </button>

              <button
                type="button"
                onClick={() => setTryonModalOpen(true)}
                className="w-full py-4 px-6 rounded-2xl bg-gradient-to-r from-stone-800 to-stone-900 hover:from-stone-700 hover:to-stone-800 text-amber-300 font-bold text-sm border border-stone-700 shadow-sm transition-all flex items-center justify-center gap-2"
                id="tryon-placeholder-btn"
              >
                <span>✦</span> Try On in Virtual Fitting Room
              </button>

              {addedSuccess && (
                <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl text-xs flex items-center justify-between">
                  <span>Item successfully added to your shopping bag!</span>
                  <Link href="/cart" className="font-bold underline">
                    View Bag →
                  </Link>
                </div>
              )}
            </div>
          </div>

          <div className="pt-6 border-t border-stone-200 grid grid-cols-2 gap-4 text-xs text-stone-500">
            <div>
              <p className="font-bold text-stone-800">🚚 Complimentary Shipping</p>
              <p className="mt-0.5">On orders with our mock checkout</p>
            </div>
            <div>
              <p className="font-bold text-stone-800">🔒 Private AI Try-On</p>
              <p className="mt-0.5">Your body photos are strictly private</p>
            </div>
          </div>
        </div>
      </div>

      {/* VIRTUAL TRY-ON MODAL */}
      <TryOnModal
        isOpen={tryonModalOpen}
        onClose={() => setTryonModalOpen(false)}
        product={product}
        selectedSize={selectedSize}
      />
    </div>
  );
}

export default function ProductDetailPage() {
  return (
    <Suspense fallback={<div className="max-w-7xl mx-auto p-16 text-center text-sm text-stone-500 font-medium">Loading garment details...</div>}>
      <ProductDetailContent />
    </Suspense>
  );
}
