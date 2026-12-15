"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";

const CartContext = createContext({
  cart: { items: [], total_items: 0, subtotal: 0, tax_amount: 0, total: 0 },
  loading: false,
  refreshCart: () => {},
  addToCart: async () => {},
  updateQuantity: async () => {},
  removeItem: async () => {},
  clearCart: async () => {},
});

export function CartProvider({ children }) {
  const { isAuthenticated } = useAuth();
  const [cart, setCart] = useState({ items: [], total_items: 0, subtotal: 0, tax_amount: 0, total: 0 });
  const [loading, setLoading] = useState(false);

  const refreshCart = useCallback(async () => {
    if (!isAuthenticated) {
      setCart({ items: [], total_items: 0, subtotal: 0, tax_amount: 0, total: 0 });
      return;
    }
    setLoading(true);
    try {
      const data = await api.get("/cart");
      setCart(data);
    } catch (err) {
      console.warn("Could not fetch cart:", err.message);
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    let active = true;

    Promise.resolve().then(() => {
      if (!active) return;
      refreshCart();
    });

    return () => {
      active = false;
    };
  }, [refreshCart]);

  const addToCart = async (productId, size, quantity = 1) => {
    const data = await api.post("/cart", {
      product_id: productId,
      size,
      quantity,
    });
    setCart(data);
    return data;
  };

  const updateQuantity = async (itemId, newQuantity) => {
    const data = await api.put(`/cart/${itemId}`, { quantity: newQuantity });
    setCart(data);
    return data;
  };

  const removeItem = async (itemId) => {
    const data = await api.delete(`/cart/${itemId}`);
    setCart(data);
    return data;
  };

  const clearCart = async () => {
    await api.delete("/cart");
    setCart({ items: [], total_items: 0, subtotal: 0, tax_amount: 0, total: 0 });
  };

  return (
    <CartContext.Provider
      value={{
        cart,
        loading,
        refreshCart,
        addToCart,
        updateQuantity,
        removeItem,
        clearCart,
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

export const useCart = () => useContext(CartContext);
