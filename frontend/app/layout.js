import "./globals.css";
import Header from "@/components/Header";
import { AuthProvider } from "@/context/AuthContext";
import { CartProvider } from "@/context/CartContext";

export const metadata = {
  title: "TryOn Studio - Virtual AI Fitting Room & Apparel Store",
  description:
    "Experience real apparel with AI-powered virtual try-on. Upload your photo and preview tailored clothing fits before you buy.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col bg-stone-50 text-stone-900 font-sans selection:bg-stone-900 selection:text-white">
        <AuthProvider>
          <CartProvider>
            <Header />
            <main className="flex-1 flex flex-col">{children}</main>
            <footer className="border-t border-stone-200/80 bg-white py-8 text-center text-xs text-stone-600">
              <div className="max-w-7xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-4">
                <p>© 2026 TryOn Studio. Real clothes with AI-assisted fitting.</p>
                <div className="flex items-center gap-6">
                  <span className="inline-flex items-center gap-1.5 text-stone-600">
                    <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                    Privacy First: Your body photos are strictly private
                  </span>
                </div>
              </div>
            </footer>
          </CartProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
