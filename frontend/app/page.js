"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { api } from "@/lib/api";

const CATEGORY_TILES = [
  {
    id: "upper_body",
    title: "Tops & Blazers",
    subtitle: "Tailored blazers, pure linen shirts & knitwear",
    image: "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?auto=format&fit=crop&w=800&q=80",
    href: "/products?category=upper_body",
    badge: "4 Garments",
  },
  {
    id: "lower_body",
    title: "Trousers & Denim",
    subtitle: "High-rise denim, pleated chinos & utility trousers",
    image: "https://images.unsplash.com/photo-1541099649105-f69ad21f3246?auto=format&fit=crop&w=800&q=80",
    href: "/products?category=lower_body",
    badge: "4 Garments",
  },
  {
    id: "dress",
    title: "Dresses & Evening",
    subtitle: "Silk slips, wrap midis & Grecian maxi gowns",
    image: "https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?auto=format&fit=crop&w=800&q=80",
    href: "/products?category=dress",
    badge: "4 Garments",
  },
];

export default function HomePage() {
  const [featuredProducts, setFeaturedProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    async function loadFeatured() {
      setLoading(true);
      setError(null);
      try {
        const data = await api.get("/products");
        // Take first 6 as featured items
        setFeaturedProducts(data.slice(0, 6));
      } catch (err) {
        console.error("Could not fetch featured products:", err);
        setError("Could not load products. Please check that the FastAPI server is running.");
      } finally {
        setLoading(false);
      }
    }
    loadFeatured();
  }, []);

  return (
    <div className="flex-1 w-full flex flex-col">
      
      {/* 1. HERO SECTION */}
      <section className="relative bg-stone-900 text-white overflow-hidden py-16 sm:py-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-stone-800 text-amber-400 text-xs font-bold uppercase tracking-wider mb-6 border border-stone-700">
              <span>✦</span> AI Virtual Fitting Room
            </div>
            <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight leading-tight">
              Real clothes. <br />
              <span className="text-stone-300 font-light italic">Your personal fit.</span>
            </h1>
            <p className="mt-6 text-base sm:text-xl text-stone-300 leading-relaxed font-normal max-w-2xl">
              Shop authentic garments with real product photography. See exactly how cuts, lengths, and silhouettes drape on your body before purchasing.
            </p>
            <div className="mt-8 flex flex-wrap gap-4">
              <Link
                href="/products"
                className="px-7 py-3.5 rounded-full bg-white text-stone-950 font-bold text-sm hover:bg-stone-100 shadow-md transition-all flex items-center gap-2"
                id="hero-explore-collection-btn"
              >
                Explore Collection
                <span>→</span>
              </Link>
              <Link
                href="/profile"
                className="px-7 py-3.5 rounded-full bg-stone-800 text-stone-200 font-semibold text-sm hover:bg-stone-700 border border-stone-700 transition-all"
                id="hero-setup-profile-btn"
              >
                Set Up Fit Profile
              </Link>
            </div>
          </div>
        </div>

        {/* Ambient Gradient Glow */}
        <div className="absolute top-1/2 right-10 -translate-y-1/2 w-[500px] h-[500px] bg-amber-500/10 rounded-full blur-3xl pointer-events-none" />
      </section>

      {/* 2. CATEGORY TILES SECTION */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-20 w-full">
        <div className="text-center max-w-2xl mx-auto mb-12">
          <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-stone-900">
            Curated Categories
          </h2>
          <p className="text-sm sm:text-base text-stone-500 mt-2">
            Explore authentic designs tailored for modern versatility and elegance.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 sm:gap-8">
          {CATEGORY_TILES.map((tile) => (
            <Link
              key={tile.id}
              href={tile.href}
              className="group relative h-96 sm:h-[420px] rounded-3xl overflow-hidden shadow-sm hover:shadow-xl transition-all duration-300 flex flex-col justify-end p-6 sm:p-8"
              id={`category-tile-${tile.id}`}
            >
              {/* Background Real Image with Hover Zoom */}
              <img
                src={tile.image}
                alt={tile.title}
                className="absolute inset-0 w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
              />
              {/* Dark Gradient Overlay */}
              <div className="absolute inset-0 bg-gradient-to-t from-stone-950/85 via-stone-950/35 to-transparent transition-opacity" />

              {/* Tile Content */}
              <div className="relative z-10 text-white">
                <span className="inline-block px-3 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider bg-white/20 backdrop-blur-md text-amber-300 mb-3 border border-white/20">
                  {tile.badge}
                </span>
                <h3 className="text-2xl font-bold tracking-tight mb-1 text-white group-hover:text-amber-300 transition-colors">
                  {tile.title}
                </h3>
                <p className="text-xs sm:text-sm text-stone-300 font-normal leading-relaxed mb-4">
                  {tile.subtitle}
                </p>
                <div className="inline-flex items-center gap-2 text-xs font-bold text-white group-hover:translate-x-1 transition-transform">
                  Shop Category <span>→</span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* 3. FEATURED ARRIVALS SECTION */}
      <section className="bg-stone-100/60 py-16 sm:py-20 border-y border-stone-200/80 w-full">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-10">
            <div>
              <span className="text-xs font-bold uppercase tracking-widest text-amber-700">
                Fresh Styles
              </span>
              <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-stone-900 mt-1">
                Featured Arrivals
              </h2>
            </div>
            <Link
              href="/products"
              className="text-sm font-bold text-stone-900 hover:text-amber-700 transition-colors inline-flex items-center gap-1.5"
            >
              View All 12 Products <span>→</span>
            </Link>
          </div>

          {/* Loading Skeletons */}
          {loading ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
              {[1, 2, 3].map((n) => (
                <div key={n} className="bg-white rounded-2xl p-4 border border-stone-200 animate-pulse">
                  <div className="aspect-[3/4] bg-stone-200 rounded-xl mb-4" />
                  <div className="h-4 bg-stone-200 rounded w-3/4 mb-2" />
                  <div className="h-3 bg-stone-200 rounded w-1/2" />
                </div>
              ))}
            </div>
          ) : error ? (
            <div className="p-8 text-center bg-red-50 border border-red-200 rounded-2xl text-red-700 max-w-md mx-auto">
              <p className="font-semibold text-sm">{error}</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6 sm:gap-8">
              {featuredProducts.map((product) => (
                <Link
                  key={product.id}
                  href={`/products/${product.id}`}
                  className="group bg-white rounded-3xl border border-stone-200/90 overflow-hidden hover:shadow-lg transition-all duration-200 flex flex-col"
                  id={`featured-card-${product.id}`}
                >
                  <div className="relative aspect-[3/4] bg-stone-100 overflow-hidden">
                    <img
                      src={product.image_url}
                      alt={product.name}
                      className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                    />
                    <span className="absolute top-3 left-3 px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider bg-white/90 backdrop-blur-sm text-stone-900 shadow-sm">
                      {product.category.replace("_", " ")}
                    </span>
                    <span className="absolute bottom-3 right-3 px-3 py-1 rounded-full text-xs font-extrabold bg-stone-900 text-white shadow-md">
                      ${product.price.toFixed(2)}
                    </span>
                  </div>

                  <div className="p-5 flex-1 flex flex-col justify-between">
                    <div>
                      <h3 className="font-bold text-stone-900 text-base group-hover:text-amber-800 transition-colors line-clamp-1">
                        {product.name}
                      </h3>
                      <p className="text-xs text-stone-500 mt-1.5 line-clamp-2 leading-relaxed">
                        {product.description}
                      </p>
                    </div>

                    <div className="mt-4 pt-4 border-t border-stone-100 flex items-center justify-between">
                      <div className="flex gap-1">
                        {product.sizes?.map((sz) => (
                          <span
                            key={sz}
                            className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-stone-100 text-stone-600 border border-stone-200"
                          >
                            {sz}
                          </span>
                        ))}
                      </div>
                      <span className="text-xs font-bold text-stone-900 flex items-center gap-1 group-hover:translate-x-0.5 transition-transform">
                        <span>✦</span> Try On & Details
                      </span>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* 4. VALUE PROPOSITION / TRUST BANNER */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-20 w-full">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          <div className="flex items-start gap-4 p-6 rounded-2xl bg-white border border-stone-200/80 shadow-sm">
            <div className="w-12 h-12 rounded-xl bg-amber-50 text-amber-700 flex items-center justify-center font-bold text-xl flex-shrink-0">
              👗
            </div>
            <div>
              <h3 className="font-bold text-stone-900 text-base">Real Clothing Photos</h3>
              <p className="text-xs text-stone-500 mt-1.5 leading-relaxed">
                We never generate synthetic clothes with AI. Every item is an authentic garment ready for purchase.
              </p>
            </div>
          </div>

          <div className="flex items-start gap-4 p-6 rounded-2xl bg-white border border-stone-200/80 shadow-sm">
            <div className="w-12 h-12 rounded-xl bg-purple-50 text-purple-700 flex items-center justify-center font-bold text-xl flex-shrink-0">
              ✦
            </div>
            <div>
              <h3 className="font-bold text-stone-900 text-base">Virtual Trial Room</h3>
              <p className="text-xs text-stone-500 mt-1.5 leading-relaxed">
                Preview how garments look on your real body measurements using state-of-the-art virtual fitting technology.
              </p>
            </div>
          </div>

          <div className="flex items-start gap-4 p-6 rounded-2xl bg-white border border-stone-200/80 shadow-sm">
            <div className="w-12 h-12 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center font-bold text-xl flex-shrink-0">
              🔒
            </div>
            <div>
              <h3 className="font-bold text-stone-900 text-base">Private & Secure</h3>
              <p className="text-xs text-stone-500 mt-1.5 leading-relaxed">
                Your uploaded body photos are encrypted and private to you. Only you can view or delete them at any time.
              </p>
            </div>
          </div>
        </div>
      </section>

    </div>
  );
}
