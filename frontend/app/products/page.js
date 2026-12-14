"use client";

import React, { useState, useEffect, Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";

const CATEGORIES = [
  { id: "all", label: "All Garments" },
  { id: "upper_body", label: "Tops & Blazers" },
  { id: "lower_body", label: "Pants & Denim" },
  { id: "dress", label: "Dresses" },
];

const PRICE_TIERS = [
  { id: "all", label: "All Prices", min: null, max: null },
  { id: "under50", label: "Under $50", min: 0, max: 50 },
  { id: "50to100", label: "$50 to $100", min: 50, max: 100 },
  { id: "above100", label: "$100 & Above", min: 100, max: null },
];

function ProductsCatalogContent() {
  const searchParams = useSearchParams();
  const initialCategory = searchParams.get("category") || "all";
  const initialSearch = searchParams.get("search") || "";

  const [category, setCategory] = useState(initialCategory);
  const [search, setSearch] = useState(initialSearch);
  const [priceTier, setPriceTier] = useState("all");
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Sync state if URL search query changes
  useEffect(() => {
    if (searchParams.get("category")) {
      setCategory(searchParams.get("category"));
    }
    if (searchParams.get("search") !== null) {
      setSearch(searchParams.get("search"));
    }
  }, [searchParams]);

  useEffect(() => {
    async function fetchFilteredProducts() {
      setLoading(true);
      setError(null);

      try {
        const params = new URLSearchParams();

        if (category && category !== "all") {
          params.append("category", category);
        }
        if (search && search.trim()) {
          params.append("search", search.trim());
        }

        const selectedTier = PRICE_TIERS.find((t) => t.id === priceTier);
        if (selectedTier) {
          if (selectedTier.min !== null) params.append("min_price", selectedTier.min);
          if (selectedTier.max !== null) params.append("max_price", selectedTier.max);
        }

        const endpoint = `/products${params.toString() ? `?${params.toString()}` : ""}`;
        const data = await api.get(endpoint);
        setProducts(data);
      } catch (err) {
        console.error("Failed to load products:", err);
        setError("Unable to load clothing catalog. Please ensure the backend server is reachable.");
      } finally {
        setLoading(false);
      }
    }

    fetchFilteredProducts();
  }, [category, search, priceTier]);

  const handleClearFilters = () => {
    setCategory("all");
    setSearch("");
    setPriceTier("all");
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12 w-full">
      
      {/* 1. PAGE HEADER */}
      <div className="mb-8 pb-6 border-b border-stone-200">
        <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-stone-900">
          The Apparel Collection
        </h1>
        <p className="mt-2 text-sm sm:text-base text-stone-600">
          Authentic flat-lay garment catalog with measurements and virtual try-on compatibility.
        </p>
      </div>

      {/* 2. FILTER BAR */}
      <div className="bg-white p-4 sm:p-6 rounded-2xl border border-stone-200 shadow-sm mb-8 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          
          {/* Search Input */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-stone-600 mb-1.5">
              Search Garments
            </label>
            <div className="relative">
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search linen, blazer, dress..."
                className="w-full pl-9 pr-8 py-2 text-sm bg-stone-50 border border-stone-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-stone-900/10 text-stone-900 placeholder-stone-600"
                id="filter-search-input"
              />
              <svg className="w-4 h-4 text-stone-600 absolute left-3 top-2.5 pointer-events-none" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
              </svg>
              {search && (
                <button
                  onClick={() => setSearch("")}
                  className="absolute right-2.5 top-2 text-stone-600 hover:text-stone-700 text-xs"
                >
                  ✕
                </button>
              )}
            </div>
          </div>

          {/* Category Dropdown/Selector */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-stone-600 mb-1.5">
              Category
            </label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full px-3 py-2 text-sm bg-stone-50 border border-stone-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-stone-900/10 text-stone-900"
              id="filter-category-select"
            >
              {CATEGORIES.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.label}
                </option>
              ))}
            </select>
          </div>

          {/* Price Range Dropdown */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-stone-600 mb-1.5">
              Price Range
            </label>
            <select
              value={priceTier}
              onChange={(e) => setPriceTier(e.target.value)}
              className="w-full px-3 py-2 text-sm bg-stone-50 border border-stone-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-stone-900/10 text-stone-900"
              id="filter-price-select"
            >
              {PRICE_TIERS.map((tier) => (
                <option key={tier.id} value={tier.id}>
                  {tier.label}
                </option>
              ))}
            </select>
          </div>

        </div>

        {/* Active Filters Summary & Clear Button */}
        {(category !== "all" || search !== "" || priceTier !== "all") && (
          <div className="pt-3 border-t border-stone-100 flex items-center justify-between text-xs">
            <span className="text-stone-500 font-medium">
              Filtered by:{" "}
              {category !== "all" && <strong className="text-stone-800 mr-2">{category}</strong>}
              {search && <strong className="text-stone-800 mr-2">&quot;{search}&quot;</strong>}
              {priceTier !== "all" && <strong className="text-stone-800">{priceTier}</strong>}
            </span>
            <button
              onClick={handleClearFilters}
              className="font-bold text-amber-700 hover:text-amber-800 underline"
            >
              Reset all filters
            </button>
          </div>
        )}
      </div>

      {/* 3. RESULTS STATUS */}
      <div className="flex items-center justify-between mb-6">
        <p className="text-sm font-semibold text-stone-700">
          {!loading && `${products.length} garments available`}
        </p>
      </div>

      {/* 4. PRODUCT GRID / SKELETONS */}
      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
          {[1, 2, 3, 4, 5, 6, 7, 8].map((i) => (
            <div key={i} className="bg-white rounded-2xl p-4 border border-stone-200 animate-pulse">
              <div className="aspect-[3/4] bg-stone-200 rounded-xl mb-4" />
              <div className="h-4 bg-stone-200 rounded w-3/4 mb-2" />
              <div className="h-3 bg-stone-200 rounded w-1/2 mb-4" />
              <div className="h-8 bg-stone-200 rounded-xl w-full" />
            </div>
          ))}
        </div>
      ) : error ? (
        <div className="p-8 text-center bg-red-50 border border-red-200 rounded-2xl text-red-700 max-w-md mx-auto">
          <p className="font-bold text-base mb-1">Catalog Error</p>
          <p className="text-sm">{error}</p>
        </div>
      ) : products.length === 0 ? (
        <div className="p-16 text-center bg-white rounded-3xl border border-stone-200 max-w-lg mx-auto">
          <div className="w-12 h-12 rounded-full bg-stone-100 flex items-center justify-center mx-auto text-xl mb-3">
            🔍
          </div>
          <h3 className="text-lg font-bold text-stone-900">No garments matched your filters</h3>
          <p className="text-xs text-stone-500 mt-1 mb-6">
            Try adjusting your search criteria or price filter.
          </p>
          <button
            onClick={handleClearFilters}
            className="px-5 py-2.5 rounded-full bg-stone-900 text-white text-xs font-bold hover:bg-stone-800 transition-all"
          >
            Clear All Filters
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
          {products.map((product) => (
            <Link
              key={product.id}
              href={`/products/${product.id}`}
              className="group bg-white rounded-2xl border border-stone-200/90 overflow-hidden hover:shadow-lg transition-all duration-200 flex flex-col justify-between"
              id={`product-card-${product.id}`}
            >
              <div>
                <div className="relative aspect-[3/4] bg-stone-100 overflow-hidden">
                  <img
                    src={product.image_url}
                    alt={product.name}
                    className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                    loading="lazy"
                  />
                  <span className="absolute top-3 left-3 px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider bg-white/95 backdrop-blur-sm text-stone-900 shadow-sm">
                    {product.category.replace("_", " ")}
                  </span>
                  <span className="absolute bottom-3 right-3 px-3 py-1 rounded-full text-xs font-extrabold bg-stone-900 text-white shadow-md">
                    ${product.price.toFixed(2)}
                  </span>
                </div>

                <div className="p-5">
                  <h3 className="font-bold text-stone-900 text-base leading-snug group-hover:text-amber-800 transition-colors line-clamp-1">
                    {product.name}
                  </h3>
                  <p className="text-xs text-stone-500 mt-1.5 line-clamp-2 leading-relaxed">
                    {product.description}
                  </p>

                  <div className="mt-3 flex items-center gap-1.5 flex-wrap">
                    <span className="text-[10px] uppercase font-bold text-stone-400">Sizes:</span>
                    {product.sizes?.map((sz) => (
                      <span
                        key={sz}
                        className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-stone-100 text-stone-700 border border-stone-200"
                      >
                        {sz}
                      </span>
                    ))}
                  </div>
                </div>
              </div>

              <div className="p-5 pt-0">
                <div className="w-full py-2.5 rounded-xl bg-stone-900 group-hover:bg-stone-800 text-white text-xs font-bold text-center transition-all flex items-center justify-center gap-1.5">
                  <span>✦</span> View & Try On
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

export default function ProductsPage() {
  return (
    <Suspense fallback={<div className="max-w-7xl mx-auto p-12 text-center text-sm text-stone-500 font-medium">Loading catalog...</div>}>
      <ProductsCatalogContent />
    </Suspense>
  );
}
