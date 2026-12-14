"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";

export default function OrdersPage() {
  const { isAuthenticated } = useAuth();
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    async function fetchOrders() {
      if (!isAuthenticated) return;
      setLoading(true);
      setError(null);
      try {
        const data = await api.get("/orders");
        setOrders(data);
      } catch (err) {
        console.error("Could not fetch orders:", err);
        setError("Unable to load order history. Please verify your connection.");
      } finally {
        setLoading(false);
      }
    }

    fetchOrders();
  }, [isAuthenticated]);

  if (!isAuthenticated) {
    return (
      <div className="max-w-md mx-auto my-20 p-8 text-center bg-white rounded-3xl border border-stone-200">
        <div className="w-14 h-14 rounded-2xl bg-stone-100 flex items-center justify-center mx-auto text-2xl mb-4">
          📦
        </div>
        <h1 className="text-2xl font-extrabold text-stone-900 mb-2">Order History</h1>
        <p className="text-sm text-stone-500 mb-6">
          Please log in to view your past purchases and track order receipts.
        </p>
        <Link
          href="/login?redirect=/orders"
          className="inline-block py-3 px-6 rounded-full bg-stone-900 hover:bg-stone-800 text-white font-bold text-sm shadow-sm transition-all"
        >
          Sign In
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-16 w-full">
      <div className="mb-8 pb-4 border-b border-stone-200">
        <h1 className="text-3xl font-extrabold tracking-tight text-stone-900">
          Order History
        </h1>
        <p className="text-sm text-stone-500 mt-1">
          Review your past garment purchases and simulated order deliveries.
        </p>
      </div>

      {loading ? (
        <div className="space-y-6 animate-pulse">
          {[1, 2].map((i) => (
            <div key={i} className="bg-white rounded-3xl p-6 border border-stone-200 h-48" />
          ))}
        </div>
      ) : error ? (
        <div className="p-8 text-center bg-red-50 border border-red-200 rounded-2xl text-red-700 max-w-md mx-auto">
          <p className="font-bold text-sm">{error}</p>
        </div>
      ) : orders.length === 0 ? (
        <div className="p-16 text-center bg-white rounded-3xl border border-stone-200 max-w-lg mx-auto">
          <div className="w-16 h-16 rounded-full bg-stone-100 flex items-center justify-center mx-auto text-3xl mb-4">
            📦
          </div>
          <h2 className="text-xl font-bold text-stone-900">No orders yet</h2>
          <p className="text-sm text-stone-500 mt-2 mb-8">
            You haven&apos;t placed any orders yet. Try on clothes and check out anytime!
          </p>
          <Link
            href="/products"
            className="px-8 py-3.5 rounded-full bg-stone-900 hover:bg-stone-800 text-white font-bold text-sm shadow-md transition-all inline-block"
          >
            Start Shopping
          </Link>
        </div>
      ) : (
        <div className="space-y-8">
          {orders.map((order) => {
            const formattedDate = new Date(order.created_at).toLocaleDateString("en-US", {
              month: "short",
              day: "numeric",
              year: "numeric",
              hour: "2-digit",
              minute: "2-digit",
            });

            return (
              <div
                key={order.id}
                className="bg-white rounded-3xl border border-stone-200/90 shadow-sm overflow-hidden"
                id={`order-card-${order.id}`}
              >
                {/* Order Header */}
                <div className="p-6 bg-stone-50/70 border-b border-stone-200/80 flex flex-wrap items-center justify-between gap-4">
                  <div className="flex flex-wrap items-center gap-4 sm:gap-6 text-xs">
                    <div>
                      <p className="text-stone-400 font-semibold uppercase tracking-wider">Order Placed</p>
                      <p className="font-bold text-stone-800 mt-0.5">{formattedDate}</p>
                    </div>
                    <div>
                      <p className="text-stone-400 font-semibold uppercase tracking-wider">Total Amount</p>
                      <p className="font-extrabold text-stone-900 mt-0.5">${order.total_amount.toFixed(2)}</p>
                    </div>
                    <div>
                      <p className="text-stone-400 font-semibold uppercase tracking-wider">Shipped To</p>
                      <p className="font-bold text-stone-800 mt-0.5">{order.shipping_address?.full_name || "Customer"}</p>
                    </div>
                  </div>

                  <div className="flex items-center gap-3">
                    <span className="px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-emerald-100 text-emerald-800 border border-emerald-200">
                      ✓ {order.status}
                    </span>
                    <span className="text-xs text-stone-600 font-mono">
                      #{order.id}
                    </span>
                  </div>
                </div>

                {/* Items in this Order */}
                <div className="p-6 divide-y divide-stone-100">
                  {order.items?.map((item) => (
                    <div key={item.id} className="py-4 first:pt-0 last:pb-0 flex items-center gap-4 sm:gap-6">
                      <div className="w-16 h-20 sm:w-20 sm:h-24 bg-stone-100 rounded-xl overflow-hidden flex-shrink-0">
                        <img
                          src={item.product_image}
                          alt={item.product_name}
                          className="w-full h-full object-cover"
                        />
                      </div>

                      <div className="flex-1 min-w-0">
                        <Link
                          href={`/products/${item.product_id}`}
                          className="font-bold text-stone-900 text-sm sm:text-base hover:text-amber-800 transition-colors truncate block"
                        >
                          {item.product_name}
                        </Link>
                        <p className="text-xs text-stone-500 mt-1">
                          Size: <strong className="text-stone-800">{item.size}</strong> • Quantity: {item.quantity}
                        </p>
                        <p className="text-xs text-stone-600 mt-1">
                          ${item.price.toFixed(2)} each
                        </p>
                      </div>

                      <div className="text-right">
                        <p className="font-extrabold text-stone-900 text-sm sm:text-base">
                          ${item.line_total.toFixed(2)}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>

                {/* Shipping Destination Footer */}
                <div className="px-6 py-3 bg-stone-50/40 border-t border-stone-100 text-xs text-stone-500">
                  📍 Destination: {order.shipping_address?.address_line}, {order.shipping_address?.city} {order.shipping_address?.postal_code}, {order.shipping_address?.country}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
