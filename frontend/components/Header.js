"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { useCart } from "@/context/CartContext";

export default function Header() {
  const router = useRouter();
  const { user, isAuthenticated, logout } = useAuth();
  const { cart } = useCart();
  const [searchQuery, setSearchQuery] = useState("");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [userDropdownOpen, setUserDropdownOpen] = useState(false);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      router.push(`/products?search=${encodeURIComponent(searchQuery.trim())}`);
    } else {
      router.push("/products");
    }
  };

  return (
    <header className="sticky top-0 z-50 glass-nav border-b border-stone-200/80 transition-all">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16 sm:h-20 gap-3">
          
          {/* 1. BRAND LOGO */}
          <Link
            href="/"
            className="flex items-center gap-2 group flex-shrink-0"
            id="brand-logo-link"
          >
            <div className="w-9 h-9 sm:w-10 sm:h-10 rounded-xl bg-stone-900 text-amber-400 flex items-center justify-center font-bold text-lg shadow-sm group-hover:scale-105 transition-transform">
              ✦
            </div>
            <div className="flex flex-col">
              <span className="font-extrabold tracking-tight text-lg sm:text-xl text-stone-900 leading-none">
                TRYON<span className="text-amber-600 font-light ml-0.5">STUDIO</span>
              </span>
              <span className="text-[10px] tracking-widest text-stone-600 font-medium uppercase mt-0.5">
                Virtual Fitting Room
              </span>
            </div>
          </Link>

          {/* 2. NAVIGATION LINKS (DESKTOP) */}
          <nav className="hidden lg:flex items-center gap-6 text-sm font-semibold text-stone-600">
            <Link href="/products" className="hover:text-stone-900 transition-colors">
              Collection
            </Link>
            <Link href="/products?category=upper_body" className="hover:text-stone-900 transition-colors">
              Tops
            </Link>
            <Link href="/products?category=lower_body" className="hover:text-stone-900 transition-colors">
              Pants
            </Link>
            <Link href="/products?category=dress" className="hover:text-stone-900 transition-colors">
              Dresses
            </Link>
          </nav>

          {/* 3. SEARCH BOX (DESKTOP / TABLET) */}
          <form
            onSubmit={handleSearchSubmit}
            className="hidden md:flex flex-1 max-w-xs lg:max-w-sm mx-2 lg:mx-4 relative"
            id="header-search-form"
          >
            <div className="relative w-full">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search garments..."
                className="w-full pl-9 pr-4 py-2 text-xs sm:text-sm bg-stone-100 hover:bg-stone-150 focus:bg-white text-stone-800 placeholder-stone-600 rounded-full border border-stone-200 focus:border-stone-900 focus:outline-none focus:ring-2 focus:ring-stone-900/10 transition-all"
                id="search-input-desktop"
              />
              <svg
                className="w-4 h-4 text-stone-600 absolute left-3 top-2.5 pointer-events-none"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="2"
                  d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
                />
              </svg>
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => setSearchQuery("")}
                  className="absolute right-3 top-2 text-stone-600 hover:text-stone-700 text-xs bg-stone-200 rounded-full w-4 h-4 flex items-center justify-center"
                >
                  ✕
                </button>
              )}
            </div>
          </form>

          {/* 4. RIGHT NAVIGATION ACTIONS */}
          <div className="flex items-center gap-2 sm:gap-4">
            
            {/* CART ICON WITH DYNAMIC BADGE */}
            <Link
              href="/cart"
              className="relative p-2 text-stone-700 hover:text-stone-950 hover:bg-stone-100/80 rounded-full transition-colors"
              title="Shopping Bag"
              id="header-cart-btn"
            >
              <svg
                className="w-6 h-6"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="1.8"
                  d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z"
                />
              </svg>
              {cart.total_items > 0 ? (
                <span className="absolute top-1 right-1 bg-amber-600 text-white text-[10px] font-bold w-4 h-4 rounded-full flex items-center justify-center animate-in zoom-in">
                  {cart.total_items}
                </span>
              ) : (
                <span className="absolute top-1.5 right-1.5 bg-stone-300 text-stone-700 text-[9px] font-semibold w-3.5 h-3.5 rounded-full flex items-center justify-center">
                  0
                </span>
              )}
            </Link>

            {/* AUTHENTICATION: LOGIN BUTTON OR USER'S NAME */}
            {isAuthenticated && user ? (
              <div className="relative">
                <button
                  onClick={() => setUserDropdownOpen(!userDropdownOpen)}
                  className="flex items-center gap-2 pl-2 pr-3 py-1.5 rounded-full hover:bg-stone-100 border border-stone-200 text-sm font-medium text-stone-800 transition-colors"
                  id="user-profile-menu-btn"
                >
                  <div className="w-7 h-7 rounded-full bg-stone-900 text-white text-xs font-semibold flex items-center justify-center">
                    {user.name ? user.name.charAt(0).toUpperCase() : "U"}
                  </div>
                  <span className="max-w-[100px] sm:max-w-[140px] truncate font-semibold text-stone-900">
                    {user.name}
                  </span>
                  <svg
                    className={`w-3.5 h-3.5 text-stone-600 transition-transform ${
                      userDropdownOpen ? "rotate-180" : ""
                    }`}
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth="2"
                      d="M19 9l-7 7-7-7"
                    />
                  </svg>
                </button>

                {/* USER DROPDOWN MENU */}
                {userDropdownOpen && (
                  <>
                    <div
                      className="fixed inset-0 z-40"
                      onClick={() => setUserDropdownOpen(false)}
                    />
                    <div className="absolute right-0 mt-2 w-56 bg-white rounded-2xl shadow-xl border border-stone-100 py-2 z-50 animate-in fade-in slide-in-from-top-2 duration-150">
                      <div className="px-4 py-2 border-b border-stone-100">
                        <p className="text-xs text-stone-600 font-medium">Signed in as</p>
                        <p className="text-sm font-bold text-stone-900 truncate">
                          {user.email}
                        </p>
                      </div>
                      <Link
                        href="/profile"
                        onClick={() => setUserDropdownOpen(false)}
                        className="flex items-center gap-2.5 px-4 py-2.5 text-sm text-stone-700 hover:bg-stone-50 hover:text-stone-900"
                        id="user-menu-profile-link"
                      >
                        <svg className="w-4 h-4 text-stone-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
                        </svg>
                        Fit Profile & Photos
                      </Link>
                      <Link
                        href="/orders"
                        onClick={() => setUserDropdownOpen(false)}
                        className="flex items-center gap-2.5 px-4 py-2.5 text-sm text-stone-700 hover:bg-stone-50 hover:text-stone-900"
                        id="user-menu-orders-link"
                      >
                        <svg className="w-4 h-4 text-stone-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
                        </svg>
                        Order History
                      </Link>
                      <button
                        onClick={() => {
                          setUserDropdownOpen(false);
                          logout();
                        }}
                        className="w-full text-left flex items-center gap-2.5 px-4 py-2.5 text-sm text-red-600 hover:bg-red-50 transition-colors"
                        id="user-menu-logout-btn"
                      >
                        <svg className="w-4 h-4 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
                        </svg>
                        Sign Out
                      </button>
                    </div>
                  </>
                )}
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <Link
                  href="/login"
                  className="px-3 sm:px-4 py-1.5 sm:py-2 text-xs sm:text-sm font-semibold text-stone-700 hover:text-stone-900 hover:bg-stone-100 rounded-full transition-colors"
                  id="header-login-btn"
                >
                  Log In
                </Link>
                <Link
                  href="/register"
                  className="hidden sm:inline-flex px-3.5 py-1.5 sm:py-2 text-xs sm:text-sm font-semibold text-white bg-stone-900 hover:bg-stone-800 rounded-full shadow-sm hover:shadow transition-all"
                  id="header-register-btn"
                >
                  Sign Up
                </Link>
              </div>
            )}

            {/* MOBILE MENU TOGGLE BUTTON */}
            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="md:hidden p-2 text-stone-600 hover:text-stone-900 hover:bg-stone-100 rounded-lg"
              aria-label="Toggle Navigation Menu"
              id="mobile-menu-toggle-btn"
            >
              <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                {mobileMenuOpen ? (
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                ) : (
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 6h16M4 12h16M4 18h16" />
                )}
              </svg>
            </button>
          </div>
        </div>

        {/* 5. MOBILE SEARCH BAR & EXPANDED MENU */}
        <div className={`md:hidden pb-3 transition-all ${mobileMenuOpen ? "block" : "hidden"}`}>
          <form onSubmit={handleSearchSubmit} className="relative mt-2">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search garments..."
              className="w-full pl-10 pr-4 py-2 text-sm bg-stone-100 text-stone-900 placeholder-stone-600 rounded-full border border-stone-200 focus:outline-none focus:ring-2 focus:ring-stone-900/20"
              id="search-input-mobile"
            />
            <svg
              className="w-4 h-4 text-stone-600 absolute left-3.5 top-3 pointer-events-none"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
          </form>

          <div className="flex flex-col gap-1 mt-3 pt-2 border-t border-stone-200 text-sm font-semibold text-stone-700">
            <Link href="/products" className="py-2 px-3 hover:bg-stone-100 rounded-xl">
              All Collection
            </Link>
            <Link href="/products?category=upper_body" className="py-2 px-3 hover:bg-stone-100 rounded-xl">
              Tops & Blazers
            </Link>
            <Link href="/products?category=lower_body" className="py-2 px-3 hover:bg-stone-100 rounded-xl">
              Pants & Denim
            </Link>
            <Link href="/products?category=dress" className="py-2 px-3 hover:bg-stone-100 rounded-xl">
              Dresses
            </Link>
            {isAuthenticated && (
              <Link href="/orders" className="py-2 px-3 hover:bg-stone-100 rounded-xl">
                My Orders
              </Link>
            )}
          </div>

          {!isAuthenticated && (
            <div className="flex gap-2 mt-3 pt-3 border-t border-stone-200">
              <Link
                href="/login"
                className="flex-1 py-2 text-center text-sm font-semibold text-stone-700 bg-stone-100 hover:bg-stone-200 rounded-xl"
              >
                Log In
              </Link>
              <Link
                href="/register"
                className="flex-1 py-2 text-center text-sm font-semibold text-white bg-stone-900 hover:bg-stone-800 rounded-xl"
              >
                Sign Up
              </Link>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
