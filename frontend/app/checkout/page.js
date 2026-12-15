"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useCart } from "@/context/CartContext";
import { api } from "@/lib/api";

export default function CheckoutPage() {
  const router = useRouter();
  const { user, isAuthenticated } = useAuth();
  const { cart, refreshCart } = useCart();

  const [fullName, setFullName] = useState(user?.name || "");
  const [addressLine, setAddressLine] = useState("");
  const [city, setCity] = useState("");
  const [postalCode, setPostalCode] = useState("");
  const [country, setCountry] = useState("United States");
  const [phone, setPhone] = useState("");

  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [orderComplete, setOrderComplete] = useState(null);

  if (!isAuthenticated) {
    return (
      <div className="max-w-md mx-auto my-20 p-8 text-center bg-white rounded-3xl border border-stone-200">
        <p className="text-sm text-stone-600 mb-4">Please log in to proceed with checkout.</p>
        <Link
          href="/login?redirect=/checkout"
          className="px-6 py-3 rounded-full bg-stone-900 text-white font-bold text-sm"
        >
          Sign In
        </Link>
      </div>
    );
  }

  const items = cart?.items || [];
  const subtotal = cart?.subtotal || 0;
  const shipping = 0;
  const tax = cart?.tax_amount ?? Number(Math.round(subtotal * 0.08 + "e2") + "e-2");
  const total = cart?.total ?? Number(Math.round(subtotal + shipping + tax + "e2") + "e-2");

  const handleSubmitOrder = async (e) => {
    e.preventDefault();
    setErrorMessage("");

    if (!addressLine.trim() || !city.trim() || !postalCode.trim() || !fullName.trim()) {
      setErrorMessage("Please fill out all required shipping address fields.");
      return;
    }

    if (items.length === 0) {
      setErrorMessage("Your shopping bag is empty. Please add items before checking out.");
      return;
    }

    setLoading(true);

    try {
      const orderData = await api.post("/orders/checkout", {
        full_name: fullName.trim(),
        address_line: addressLine.trim(),
        city: city.trim(),
        postal_code: postalCode.trim(),
        country: country.trim(),
        phone: phone.trim() || null,
      });

      // Clear local cart context state
      await refreshCart();
      setOrderComplete(orderData);
    } catch (err) {
      setErrorMessage(err.message || "Failed to process checkout. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  // SUCCESS CONFIRMATION VIEW
  if (orderComplete) {
    return (
      <div className="max-w-2xl mx-auto my-16 px-4">
        <div className="bg-white p-8 sm:p-12 rounded-3xl border border-stone-200 shadow-sm text-center">
          <div className="w-16 h-16 rounded-full bg-emerald-50 text-emerald-600 flex items-center justify-center mx-auto text-3xl mb-4 font-bold">
            ✓
          </div>
          <span className="text-xs font-bold uppercase tracking-widest text-emerald-700">
            Order Confirmed
          </span>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-stone-900 mt-1 mb-2">
            Thank you for your purchase!
          </h1>
          <p className="text-sm text-stone-500 mb-6">
            Your order <strong className="text-stone-900">#{orderComplete.id}</strong> has been registered successfully.
          </p>

          <div className="p-4 bg-stone-50 rounded-2xl text-xs text-stone-600 text-left mb-8 border border-stone-200/80 space-y-1">
            <p>
              <strong className="text-stone-900">Shipping to:</strong> {orderComplete.shipping_address.full_name}
            </p>
            <p>{orderComplete.shipping_address.address_line}, {orderComplete.shipping_address.city} {orderComplete.shipping_address.postal_code}</p>
            <p><strong className="text-stone-900">Total:</strong> ${orderComplete.total_amount.toFixed(2)} (Mock Payment Accepted)</p>
          </div>

          <div className="flex flex-col sm:flex-row gap-3">
            <Link
              href="/orders"
              className="flex-1 py-3.5 px-6 rounded-2xl bg-stone-900 hover:bg-stone-800 text-white font-bold text-sm shadow-sm transition-all"
            >
              View Order History
            </Link>
            <Link
              href="/products"
              className="flex-1 py-3.5 px-6 rounded-2xl bg-stone-100 hover:bg-stone-200 text-stone-900 font-bold text-sm transition-all"
            >
              Continue Shopping
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-16 w-full">
      <div className="mb-8 pb-4 border-b border-stone-200">
        <h1 className="text-3xl font-extrabold tracking-tight text-stone-900">
          Checkout
        </h1>
        <p className="text-sm text-stone-500 mt-1">
          Complete shipping details for your order.
        </p>
      </div>

      {errorMessage && (
        <div className="mb-6 p-4 rounded-2xl bg-red-50 border border-red-200 text-red-700 text-sm">
          {errorMessage}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 lg:gap-12">
        
        {/* SHIPPING FORM */}
        <div className="lg:col-span-2">
          <form onSubmit={handleSubmitOrder} className="bg-white p-6 sm:p-8 rounded-3xl border border-stone-200 shadow-sm space-y-6">
            <h2 className="text-lg font-bold text-stone-900 pb-3 border-b border-stone-100 flex items-center gap-2">
              <span>📍</span> Shipping Address
            </h2>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="sm:col-span-2">
                <label className="block text-xs font-bold uppercase tracking-wider text-stone-700 mb-1.5">
                  Full Name *
                </label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Jane Doe"
                  className="w-full px-4 py-2.5 bg-stone-50 border border-stone-200 rounded-xl text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-stone-900/10 text-stone-900"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="block text-xs font-bold uppercase tracking-wider text-stone-700 mb-1.5">
                  Street Address *
                </label>
                <input
                  type="text"
                  required
                  value={addressLine}
                  onChange={(e) => setAddressLine(e.target.value)}
                  placeholder="123 Fifth Avenue, Apt 4B"
                  className="w-full px-4 py-2.5 bg-stone-50 border border-stone-200 rounded-xl text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-stone-900/10 text-stone-900"
                />
              </div>

              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-stone-700 mb-1.5">
                  City *
                </label>
                <input
                  type="text"
                  required
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="New York"
                  className="w-full px-4 py-2.5 bg-stone-50 border border-stone-200 rounded-xl text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-stone-900/10 text-stone-900"
                />
              </div>

              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-stone-700 mb-1.5">
                  Postal / ZIP Code *
                </label>
                <input
                  type="text"
                  required
                  value={postalCode}
                  onChange={(e) => setPostalCode(e.target.value)}
                  placeholder="10001"
                  className="w-full px-4 py-2.5 bg-stone-50 border border-stone-200 rounded-xl text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-stone-900/10 text-stone-900"
                />
              </div>

              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-stone-700 mb-1.5">
                  Country
                </label>
                <input
                  type="text"
                  value={country}
                  onChange={(e) => setCountry(e.target.value)}
                  className="w-full px-4 py-2.5 bg-stone-50 border border-stone-200 rounded-xl text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-stone-900/10 text-stone-900"
                />
              </div>

              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-stone-700 mb-1.5">
                  Phone (Optional)
                </label>
                <input
                  type="tel"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+1 (555) 000-0000"
                  className="w-full px-4 py-2.5 bg-stone-50 border border-stone-200 rounded-xl text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-stone-900/10 text-stone-900"
                />
              </div>
            </div>

            {/* MOCK PAYMENT NOTICE */}
            <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1">
              <p className="font-bold">💳 Mock Checkout Simulation</p>
              <p>No credit card or real payment is needed. Clicking &quot;Place Order&quot; creates an authentic record in your backend database.</p>
            </div>

            <button
              type="submit"
              disabled={loading || items.length === 0}
              className="w-full py-4 px-6 rounded-2xl bg-stone-900 hover:bg-stone-800 text-white font-bold text-sm shadow-md active:scale-[0.99] transition-all flex items-center justify-center gap-2 disabled:opacity-50"
              id="place-order-submit-btn"
            >
              {loading ? (
                <>
                  <svg className="animate-spin h-4 w-4 text-white" viewBox="0 0 24 24" fill="none">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
                  </svg>
                  Processing Order...
                </>
              ) : (
                `Place Order (${total.toFixed(2)})`
              )}
            </button>
          </form>
        </div>

        {/* ORDER SUMMARY PREVIEW */}
        <div className="lg:col-span-1">
          <div className="bg-white p-6 sm:p-8 rounded-3xl border border-stone-200 shadow-sm space-y-6">
            <h2 className="text-lg font-bold text-stone-900 pb-3 border-b border-stone-100">
              Items in Bag ({items.length})
            </h2>

            <div className="space-y-3 max-h-72 overflow-y-auto pr-1">
              {items.map((it) => (
                <div key={it.id} className="flex items-center gap-3 text-xs">
                  <div className="w-12 h-14 bg-stone-100 rounded-lg overflow-hidden flex-shrink-0">
                    <img src={it.product_image} alt={it.product_name} className="w-full h-full object-cover" />
                  </div>
                  <div className="flex-1 truncate">
                    <p className="font-bold text-stone-900 truncate">{it.product_name}</p>
                    <p className="text-stone-500">Size: {it.size} • Qty: {it.quantity}</p>
                  </div>
                  <span className="font-bold text-stone-900">${it.line_total.toFixed(2)}</span>
                </div>
              ))}
            </div>

            <div className="pt-4 border-t border-stone-100 space-y-2 text-xs text-stone-600">
              <div className="flex justify-between">
                <span>Subtotal</span>
                <span className="font-bold text-stone-900">${subtotal.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span>Shipping</span>
                <span className="font-bold text-emerald-700">Free</span>
              </div>
              <div className="flex justify-between">
                <span>Estimated Tax</span>
                <span className="font-bold text-stone-900">${tax.toFixed(2)}</span>
              </div>
              <div className="pt-2 border-t border-stone-100 flex justify-between text-sm font-extrabold text-stone-900">
                <span>Total Due</span>
                <span>${total.toFixed(2)}</span>
              </div>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}
