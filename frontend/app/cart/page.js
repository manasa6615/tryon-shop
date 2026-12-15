"use client";

import React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useCart } from "@/context/CartContext";

export default function CartPage() {
  const router = useRouter();
  const { isAuthenticated } = useAuth();
  const { cart, loading, updateQuantity, removeItem } = useCart();

  if (!isAuthenticated) {
    return (
      <div className="max-w-md mx-auto my-20 p-8 sm:p-10 text-center bg-white rounded-3xl border border-stone-200 shadow-sm">
        <div className="w-14 h-14 rounded-2xl bg-stone-100 flex items-center justify-center mx-auto text-2xl mb-4">
          🛍️
        </div>
        <h1 className="text-2xl font-extrabold text-stone-900 mb-2">Your Shopping Bag</h1>
        <p className="text-sm text-stone-500 mb-8">
          Please log in to view items in your shopping bag and proceed to checkout.
        </p>
        <Link
          href="/login?redirect=/cart"
          className="w-full inline-block py-3.5 px-6 rounded-full bg-stone-900 hover:bg-stone-800 text-white font-bold text-sm shadow-md transition-all"
        >
          Sign In to View Bag
        </Link>
      </div>
    );
  }

  const items = cart?.items || [];
  const subtotal = cart?.subtotal || 0;
  const shipping = 0; // Complimentary shipping
  const estimatedTax = cart?.tax_amount ?? round(subtotal * 0.08, 2); // 8% tax
  const total = cart?.total ?? round(subtotal + shipping + estimatedTax, 2);

  function round(num, decimals) {
    return Number(Math.round(num + "e" + decimals) + "e-" + decimals);
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-16 w-full">
      <div className="mb-8 pb-4 border-b border-stone-200">
        <h1 className="text-3xl font-extrabold tracking-tight text-stone-900">
          Shopping Bag
        </h1>
        <p className="text-sm text-stone-500 mt-1">
          {items.length} {items.length === 1 ? "garment" : "garments"} in your bag
        </p>
      </div>

      {loading && items.length === 0 ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 animate-pulse">
          <div className="lg:col-span-2 space-y-4">
            {[1, 2].map((i) => (
              <div key={i} className="h-32 bg-stone-200 rounded-2xl" />
            ))}
          </div>
          <div className="h-64 bg-stone-200 rounded-3xl" />
        </div>
      ) : items.length === 0 ? (
        <div className="p-16 text-center bg-white rounded-3xl border border-stone-200 max-w-lg mx-auto">
          <div className="w-16 h-16 rounded-full bg-stone-100 flex items-center justify-center mx-auto text-3xl mb-4">
            🛍️
          </div>
          <h2 className="text-xl font-bold text-stone-900">Your shopping bag is empty</h2>
          <p className="text-sm text-stone-500 mt-2 mb-8">
            Explore our collection of authentic apparel and try them on virtually.
          </p>
          <Link
            href="/products"
            className="px-8 py-3.5 rounded-full bg-stone-900 hover:bg-stone-800 text-white font-bold text-sm shadow-md transition-all inline-block"
          >
            Explore Collection
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 lg:gap-12">
          
          {/* ITEMS LIST */}
          <div className="lg:col-span-2 space-y-4">
            {items.map((item) => (
              <div
                key={item.id}
                className="bg-white p-4 sm:p-6 rounded-2xl border border-stone-200/90 shadow-sm flex gap-4 sm:gap-6 items-center"
                id={`cart-item-${item.id}`}
              >
                {/* Product Image */}
                <div className="w-20 h-26 sm:w-24 sm:h-32 bg-stone-100 rounded-xl overflow-hidden flex-shrink-0">
                  <img
                    src={item.product_image}
                    alt={item.product_name}
                    className="w-full h-full object-cover"
                  />
                </div>

                {/* Details */}
                <div className="flex-1 flex flex-col justify-between h-full">
                  <div>
                    <div className="flex justify-between items-start gap-2">
                      <Link
                        href={`/products/${item.product_id}`}
                        className="font-bold text-stone-900 text-sm sm:text-base hover:text-amber-800 transition-colors line-clamp-1"
                      >
                        {item.product_name}
                      </Link>
                      <span className="font-extrabold text-stone-900 text-sm sm:text-base">
                        ${item.line_total.toFixed(2)}
                      </span>
                    </div>

                    <div className="mt-1 flex items-center gap-3 text-xs text-stone-500">
                      <span>
                        Size: <strong className="text-stone-800 font-semibold">{item.size}</strong>
                      </span>
                      <span>•</span>
                      <span>${item.price.toFixed(2)} each</span>
                    </div>
                  </div>

                  {/* Quantity Stepper & Remove */}
                  <div className="mt-4 flex items-center justify-between">
                    <div className="flex items-center border border-stone-200 rounded-xl bg-stone-50">
                      <button
                        onClick={() => updateQuantity(item.id, item.quantity - 1)}
                        className="px-2.5 py-1 text-stone-600 hover:text-stone-900 font-bold text-sm"
                        title="Decrease"
                      >
                        −
                      </button>
                      <span className="px-3 py-1 text-xs font-bold text-stone-900 min-w-[28px] text-center">
                        {item.quantity}
                      </span>
                      <button
                        onClick={() => updateQuantity(item.id, item.quantity + 1)}
                        className="px-2.5 py-1 text-stone-600 hover:text-stone-900 font-bold text-sm"
                        title="Increase"
                      >
                        +
                      </button>
                    </div>

                    <button
                      onClick={() => removeItem(item.id)}
                      className="text-xs text-stone-600 hover:text-red-700 font-semibold transition-colors"
                    >
                      Remove
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* ORDER SUMMARY */}
          <div className="lg:col-span-1">
            <div className="bg-white p-6 sm:p-8 rounded-3xl border border-stone-200 shadow-sm space-y-6 sticky top-28">
              <h2 className="text-lg font-bold text-stone-900 pb-4 border-b border-stone-100">
                Order Summary
              </h2>

              <div className="space-y-3 text-sm text-stone-600">
                <div className="flex justify-between">
                  <span>Subtotal</span>
                  <span className="font-semibold text-stone-900">${subtotal.toFixed(2)}</span>
                </div>
                <div className="flex justify-between">
                  <span>Shipping</span>
                  <span className="font-semibold text-emerald-700">Free (Complimentary)</span>
                </div>
                <div className="flex justify-between">
                  <span>Estimated Tax</span>
                  <span className="font-semibold text-stone-900">${estimatedTax.toFixed(2)}</span>
                </div>
                <div className="pt-3 border-t border-stone-100 flex justify-between text-base font-extrabold text-stone-900">
                  <span>Total</span>
                  <span>${total.toFixed(2)}</span>
                </div>
              </div>

              <button
                type="button"
                onClick={() => router.push("/checkout")}
                className="w-full py-4 px-6 rounded-2xl bg-stone-900 hover:bg-stone-800 text-white font-bold text-sm shadow-md active:scale-[0.99] transition-all text-center block"
                id="proceed-to-checkout-btn"
              >
                Proceed to Checkout →
              </button>

              <div className="text-[11px] text-stone-600 text-center space-y-1">
                <p>🔒 Secure checkout flow with real order tracking</p>
                <p>No payment required for this demo build</p>
              </div>
            </div>
          </div>

        </div>
      )}
    </div>
  );
}
