"use client";

import React, { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";
import { useCart } from "@/context/CartContext";
import { api, getToken, API_BASE_URL } from "@/lib/api";
import { compressImageFile } from "@/lib/imageCompression";

export default function TryOnModal({ isOpen, onClose, product, selectedSize = "M" }) {
  if (!isOpen) return null;

  return (
    <TryOnModalContent
      onClose={onClose}
      product={product}
      selectedSize={selectedSize}
    />
  );
}

function TryOnModalContent({ onClose, product, selectedSize = "M" }) {
  const { isAuthenticated } = useAuth();
  const { addToCart } = useCart();

  // User photo state
  const [hasPhoto, setHasPhoto] = useState(false);
  const [checkingPhoto, setCheckingPhoto] = useState(isAuthenticated);
  const [userPhotoBlob, setUserPhotoBlob] = useState(null);

  // Try-on job state: 'idle' | 'running' | 'done' | 'failed'
  const [jobState, setJobState] = useState("idle");
  const [jobId, setJobId] = useState(null);
  const [resultImageBlob, setResultImageBlob] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");
  // debugError: short technical reason, shown only in development mode
  const [debugError, setDebugError] = useState("");
  const [addedToCartSuccess, setAddedToCartSuccess] = useState(false);

  // Custom garment upload state (optional override for catalog garment)
  const [customGarmentFile, setCustomGarmentFile] = useState(null);
  const [customGarmentPreview, setCustomGarmentPreview] = useState(null);
  const customGarmentInputRef = useRef(null);

  // Polling timer & per-attempt job tracking refs (prevents stale previous-job results)
  const pollTimerRef = useRef(null);
  const activeJobIdRef = useRef(null);
  const previousJobIdRef = useRef(null);

  // Clean up timers and custom garment preview URL on unmount
  useEffect(() => {
    return () => {
      if (pollTimerRef.current) clearInterval(pollTimerRef.current);
    };
  }, []);

  useEffect(() => {
    return () => {
      if (customGarmentPreview) URL.revokeObjectURL(customGarmentPreview);
    };
  }, [customGarmentPreview]);

  // Load user profile & photo_1 blob URL while modal is mounted
  useEffect(() => {
    if (!isAuthenticated) return;

    let active = true;
    let objectUrl = null;

    async function checkUserPhoto() {
      try {
        const profile = await api.get("/profile");
        if (!active) return;

        if (profile?.photo_1) {
          setHasPhoto(true);
          // Load private photo_1 as a blob URL
          const token = getToken();
          const res = await fetch(`${API_BASE_URL}/profile/photo/1`, {
            headers: { Authorization: `Bearer ${token}` },
          });
          if (res.ok && active) {
            const blob = await res.blob();
            objectUrl = URL.createObjectURL(blob);
            setUserPhotoBlob(objectUrl);
          }
        } else {
          setHasPhoto(false);
        }
      } catch (err) {
        console.warn("Could not verify user photo:", err);
        if (active) setHasPhoto(false);
      } finally {
        if (active) setCheckingPhoto(false);
      }
    }

    checkUserPhoto();

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [isAuthenticated]);

  // Fetch generated result image as blob URL
  const fetchResultBlob = async (id) => {
    const token = getToken();
    try {
      const res = await fetch(`${API_BASE_URL}/tryon/${id}/image`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        setResultImageBlob(url);
        setJobState("done");
      } else {
        throw new Error("Could not retrieve generated try-on image.");
      }
    } catch (err) {
      setErrorMessage(err.message || "Failed to load result image.");
      setJobState("failed");
    }
  };

  // Start polling job status every 3 seconds
  const startPolling = (id) => {
    if (pollTimerRef.current) clearInterval(pollTimerRef.current);

    pollTimerRef.current = setInterval(async () => {
      try {
        const statusData = await api.get(`/tryon/${id}`);
        if (statusData.status === "done") {
          clearInterval(pollTimerRef.current);
          pollTimerRef.current = null;
          await fetchResultBlob(id);
        } else if (statusData.status === "failed") {
          clearInterval(pollTimerRef.current);
          pollTimerRef.current = null;
          setErrorMessage(
            statusData.error ||
              "The AI trial room is currently busy with high demand. Please try again shortly."
          );
          if (statusData.debug_error) {
            setDebugError(statusData.debug_error);
          }
          setJobState("failed");
        } else if (statusData.status === "queued" || statusData.status === "running") {
          setJobState(statusData.status);
        }
      } catch (err) {
        console.warn("Polling error:", err);
      }
    }, 3000);
  };

  // Start lightweight DB-only status polling while POST /tryon stays open
  const startLatestPolling = (previousId) => {
    if (pollTimerRef.current) clearInterval(pollTimerRef.current);

    pollTimerRef.current = setInterval(async () => {
      try {
        const latest = await api.get("/tryon/latest");
        if (!latest) return;
        const isNewJob = latest.id !== previousId;
        const isActiveJob = latest.status === "queued" || latest.status === "running";
        if (!isNewJob && !isActiveJob) return;

        activeJobIdRef.current = latest.id;
        setJobId(latest.id);
        if (isActiveJob) {
          setJobState(latest.status);
        }
      } catch (err) {
        console.warn("Latest job poll error:", err);
      }
    }, 3000);
  };

  const handleCustomGarmentSelect = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    setErrorMessage("");
    try {
      const compressed = await compressImageFile(file);
      if (customGarmentPreview) URL.revokeObjectURL(customGarmentPreview);
      setCustomGarmentFile(compressed);
      setCustomGarmentPreview(URL.createObjectURL(compressed));
    } catch (err) {
      setErrorMessage(err.message || "Could not prepare custom garment image.");
    }
  };

  const clearCustomGarment = () => {
    if (customGarmentPreview) URL.revokeObjectURL(customGarmentPreview);
    setCustomGarmentFile(null);
    setCustomGarmentPreview(null);
  };

  // Generate Try-On Handler (Design A: open request up to Hobby 300s + DB poll fallback)
  const handleGenerate = async () => {
    if (!product?.id && !customGarmentFile) return;

    const prevId = activeJobIdRef.current ?? previousJobIdRef.current;
    previousJobIdRef.current = prevId;
    activeJobIdRef.current = null;

    setJobId(null);
    setJobState("queued");
    setErrorMessage("");
    setDebugError("");
    setResultImageBlob(null);
    startLatestPolling(prevId);

    try {
      let data;
      if (customGarmentFile) {
        const formData = new FormData();
        formData.append("garment_file", customGarmentFile);
        data = await api.post("/tryon", formData);
      } else {
        data = await api.post("/tryon", { product_id: product.id });
      }
      if (pollTimerRef.current) {
        clearInterval(pollTimerRef.current);
        pollTimerRef.current = null;
      }
      activeJobIdRef.current = data.job_id;
      previousJobIdRef.current = data.job_id;
      setJobId(data.job_id);

      if (data.status === "done") {
        await fetchResultBlob(data.job_id);
      } else if (data.status === "failed") {
        setErrorMessage(
          data.error ||
            "The AI trial room is currently busy with high demand. Please try again shortly."
        );
        if (data.debug_error) {
          setDebugError(data.debug_error);
        }
        setJobState("failed");
      } else {
        // Active job already running (e.g. duplicate guard) -> poll specific job_id
        setJobState(data.status === "queued" ? "queued" : "running");
        startPolling(data.job_id);
      }
    } catch (err) {
      if (pollTimerRef.current) {
        clearInterval(pollTimerRef.current);
        pollTimerRef.current = null;
      }
      // If POST connection dropped mid-flight, check DB via /tryon/latest for THIS attempt's job
      try {
        const currentAttemptJobId = activeJobIdRef.current;
        const latest = await api.get("/tryon/latest");
        const belongsToThisClick =
          latest &&
          (latest.id === currentAttemptJobId ||
            (latest.id !== prevId && (latest.status === "queued" || latest.status === "running" || latest.status === "done")));

        if (belongsToThisClick && (latest.status === "queued" || latest.status === "running")) {
          activeJobIdRef.current = latest.id;
          previousJobIdRef.current = latest.id;
          setJobId(latest.id);
          setJobState(latest.status);
          startPolling(latest.id);
          return;
        }
        if (belongsToThisClick && latest.status === "done") {
          activeJobIdRef.current = latest.id;
          previousJobIdRef.current = latest.id;
          setJobId(latest.id);
          await fetchResultBlob(latest.id);
          return;
        }
      } catch {
        // Fall through to showing error
      }
      setErrorMessage(
        err.message || "Failed to initiate try-on job. Please try again."
      );
      setJobState("failed");
    }
  };

  // Add to Bag from Result View
  const handleAddResultToCart = async () => {
    try {
      await addToCart(product.id, selectedSize || product.sizes?.[0] || "M", 1);
      setAddedToCartSuccess(true);
      setTimeout(() => setAddedToCartSuccess(false), 3000);
    } catch (err) {
      alert(err.message || "Could not add to shopping bag.");
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-stone-950/80 backdrop-blur-md animate-in fade-in duration-150">
      <div className="bg-white rounded-3xl max-w-2xl w-full shadow-2xl border border-stone-200 overflow-hidden flex flex-col max-h-[90vh]">
        
        {/* MODAL HEADER */}
        <div className="p-5 sm:p-6 border-b border-stone-100 flex items-center justify-between bg-stone-50/50">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-stone-900 text-amber-400 flex items-center justify-center font-bold text-base shadow-sm">
              ✦
            </div>
            <div>
              <h3 className="font-extrabold text-stone-900 text-base sm:text-lg">
                Virtual AI Fitting Room
              </h3>
              <p className="text-xs text-stone-500">
                {product?.name} (${product?.price?.toFixed(2)})
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="w-8 h-8 rounded-full bg-stone-100 hover:bg-stone-200 text-stone-500 hover:text-stone-900 flex items-center justify-center text-sm transition-colors"
            id="tryon-modal-close-btn"
          >
            ✕
          </button>
        </div>

        {/* MODAL BODY */}
        <div className="p-6 overflow-y-auto flex-1">
          
          {/* CASE 1: NOT LOGGED IN */}
          {!isAuthenticated ? (
            <div className="py-8 text-center max-w-md mx-auto">
              <div className="w-16 h-16 rounded-2xl bg-amber-50 text-amber-700 flex items-center justify-center mx-auto text-3xl mb-4">
                🔒
              </div>
              <h4 className="text-xl font-bold text-stone-900 mb-2">
                Sign in to use the Virtual Trial Room
              </h4>
              <p className="text-sm text-stone-500 leading-relaxed mb-6">
                Your body photos are strictly private to you. Please log in to your account to upload and preview garments on your frame.
              </p>
              <div className="flex gap-3 justify-center">
                <Link
                  href={`/login?redirect=/products/${product?.id}`}
                  className="px-6 py-3 rounded-full bg-stone-900 hover:bg-stone-800 text-white font-bold text-xs shadow-sm transition-all"
                >
                  Log In
                </Link>
                <Link
                  href="/register"
                  className="px-6 py-3 rounded-full bg-stone-100 hover:bg-stone-200 text-stone-800 font-bold text-xs transition-all"
                >
                  Create Account
                </Link>
              </div>
            </div>
          ) : checkingPhoto ? (
            /* CHECKING PHOTO SKELETON */
            <div className="py-16 text-center">
              <div className="inline-block animate-spin w-8 h-8 border-4 border-stone-900 border-t-transparent rounded-full mb-3" />
              <p className="text-xs font-semibold text-stone-500">
                Checking your private fit profile...
              </p>
            </div>
          ) : !hasPhoto ? (
            /* CASE 2: LOGGED IN BUT NO SAVED PHOTO */
            <div className="py-8 text-center max-w-md mx-auto">
              <div className="w-16 h-16 rounded-2xl bg-purple-50 text-purple-700 flex items-center justify-center mx-auto text-3xl mb-4">
                🧍
              </div>
              <h4 className="text-xl font-bold text-stone-900 mb-2">
                No full-body photo found
              </h4>
              <p className="text-sm text-stone-500 leading-relaxed mb-6">
                To try on this garment, please upload your full-body photo in your private Fit Profile first.
              </p>
              <Link
                href="/profile"
                className="inline-block px-6 py-3 rounded-full bg-stone-900 hover:bg-stone-800 text-white font-bold text-xs shadow-sm transition-all"
                id="modal-goto-profile-btn"
              >
                Go to Profile &amp; Upload Photo →
              </Link>
            </div>
          ) : jobState === "queued" || jobState === "running" ? (
            /* CASE 3: INFERENCE QUEUED OR RUNNING */
            <div className="py-12 text-center max-w-md mx-auto space-y-4">
              <div className="w-16 h-16 rounded-full bg-stone-900 text-amber-400 flex items-center justify-center mx-auto text-2xl font-bold animate-pulse">
                ✦
              </div>
              <h4 className="text-lg font-bold text-stone-900">
                {jobState === "queued" ? "Queued in AI Fitting Room..." : "Generating your virtual try-on..."}
              </h4>
              <p className="text-xs sm:text-sm text-stone-500 leading-relaxed">
                Generating, this can take up to a minute (or up to 4 minutes under heavy AI queue demand). Our AI model is warping and blending the garment onto your posture.
              </p>
              <div className="w-full bg-stone-100 rounded-full h-2 overflow-hidden mt-6">
                <div className="bg-stone-900 h-2 rounded-full animate-indeterminate" />
              </div>
            </div>
          ) : jobState === "done" && resultImageBlob ? (
            /* CASE 4: RESULT IMAGE DONE */
            <div className="space-y-6 animate-in zoom-in-95 duration-200">
              <div className="relative aspect-[3/4] max-h-[460px] mx-auto bg-stone-100 rounded-2xl overflow-hidden border border-stone-200 shadow-md">
                <img
                  src={resultImageBlob}
                  alt="Virtual Try-On Result"
                  className="w-full h-full object-contain bg-stone-950"
                  id="tryon-result-img"
                />
                <span className="absolute top-3 left-3 px-3 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider bg-stone-900/90 text-amber-300 backdrop-blur-sm shadow-sm">
                  ✦ AI Try-On Result
                </span>
              </div>

              {addedToCartSuccess && (
                <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl text-xs text-center font-bold">
                  ✓ Successfully added to your shopping bag!
                </div>
              )}

              {/* ACTION BUTTONS: Download, Try again, Add to cart */}
              <div className="flex flex-col sm:flex-row gap-3">
                <a
                  href={resultImageBlob}
                  download={`tryon_${product?.id || "out"}.png`}
                  className="flex-1 py-3 px-4 rounded-xl bg-stone-100 hover:bg-stone-200 text-stone-800 text-center text-xs font-bold transition-all flex items-center justify-center gap-1.5"
                  id="download-result-btn"
                >
                  <span>⬇</span> Download Image
                </a>

                <button
                  onClick={handleGenerate}
                  className="flex-1 py-3 px-4 rounded-xl bg-stone-200 hover:bg-stone-300 text-stone-900 text-center text-xs font-bold transition-all"
                  id="try-again-btn"
                >
                  Try Again
                </button>

                <button
                  onClick={handleAddResultToCart}
                  className="flex-1 py-3 px-4 rounded-xl bg-stone-900 hover:bg-stone-800 text-white text-center text-xs font-bold shadow-sm transition-all"
                  id="add-result-cart-btn"
                >
                  Add to Cart
                </button>
              </div>
            </div>
          ) : jobState === "failed" ? (
            /* CASE 5: INFERENCE FAILED */
            <div className="py-8 text-center max-w-md mx-auto space-y-4">
              <div className="w-14 h-14 rounded-full bg-amber-50 text-amber-700 flex items-center justify-center mx-auto text-2xl font-bold">
                ⚠️
              </div>
              <h4 className="text-lg font-bold text-stone-900">
                Try-On Unavailable
              </h4>
              <p className="text-xs sm:text-sm text-stone-600 leading-relaxed bg-amber-50/60 p-4 rounded-2xl border border-amber-200/60">
                {errorMessage ||
                  "The AI trial room is currently busy with high demand. Please try again shortly."}
              </p>

              {/* Dev-mode debug info: only visible in development, never in production */}
              {process.env.NODE_ENV === "development" && debugError && (
                <p
                  style={{
                    fontFamily: "monospace",
                    fontSize: "11px",
                    color: "#9ca3af",
                    wordBreak: "break-all",
                    textAlign: "left",
                    background: "#f9fafb",
                    border: "1px solid #e5e7eb",
                    borderRadius: "8px",
                    padding: "8px 10px",
                    marginTop: "4px",
                  }}
                >
                  <strong style={{ color: "#6b7280" }}>debug_error:</strong>{" "}
                  {debugError}
                </p>
              )}

              <div className="flex gap-3 justify-center pt-2">
                <button
                  onClick={handleGenerate}
                  className="px-6 py-2.5 rounded-full bg-stone-900 hover:bg-stone-800 text-white font-bold text-xs shadow-sm transition-all"
                  id="tryon-retry-btn"
                >
                  Retry Now
                </button>
                <button
                  onClick={onClose}
                  className="px-6 py-2.5 rounded-full bg-stone-100 hover:bg-stone-200 text-stone-800 font-bold text-xs transition-all"
                >
                  Close
                </button>
              </div>
            </div>
          ) : (
            /* CASE 6: READY TO GENERATE (SIDE-BY-SIDE PREVIEW) */
            <div className="space-y-6">
              <div className="grid grid-cols-2 gap-4">
                {/* User Fit Photo */}
                <div className="flex flex-col items-center">
                  <div className="w-full aspect-[3/4] bg-stone-100 rounded-2xl overflow-hidden border border-stone-200 relative">
                    {userPhotoBlob && (
                      <img
                        src={userPhotoBlob}
                        alt="Your Body Photo"
                        className="w-full h-full object-cover"
                      />
                    )}
                    <span className="absolute bottom-2 left-2 px-2 py-0.5 rounded text-[10px] font-bold bg-white/90 text-stone-900 shadow-xs">
                      Your Photo
                    </span>
                  </div>
                  <span className="text-[11px] text-stone-500 font-medium mt-2">
                    Primary Profile Photo
                  </span>
                </div>

                {/* Garment Photo */}
                <div className="flex flex-col items-center">
                  <div className="w-full aspect-[3/4] bg-stone-100 rounded-2xl overflow-hidden border border-stone-200 relative">
                    <img
                      src={customGarmentPreview || product?.image_url}
                      alt={customGarmentFile ? "Custom Garment" : product?.name}
                      className="w-full h-full object-cover"
                    />
                    <span className="absolute bottom-2 left-2 px-2 py-0.5 rounded text-[10px] font-bold bg-white/90 text-stone-900 shadow-xs">
                      {customGarmentFile ? "Custom Garment" : "Garment"}
                    </span>
                  </div>
                  <span className="text-[11px] text-stone-500 font-medium mt-2 truncate max-w-full">
                    {customGarmentFile ? customGarmentFile.name : product?.name}
                  </span>
                  <div className="mt-1.5 flex items-center gap-2">
                    <input
                      ref={customGarmentInputRef}
                      type="file"
                      accept="image/jpeg,image/png,image/webp"
                      onChange={handleCustomGarmentSelect}
                      className="hidden"
                      id="custom-garment-file-input"
                    />
                    <button
                      type="button"
                      onClick={() => customGarmentInputRef.current?.click()}
                      className="text-[11px] font-bold text-stone-700 hover:text-stone-900 underline"
                    >
                      {customGarmentFile ? "Change garment" : "Upload custom garment"}
                    </button>
                    {customGarmentFile && (
                      <button
                        type="button"
                        onClick={clearCustomGarment}
                        className="text-[11px] font-bold text-red-600 hover:text-red-700 underline"
                      >
                        Reset
                      </button>
                    )}
                  </div>
                </div>
              </div>

              {errorMessage && (
                <p className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2 text-center">
                  {errorMessage}
                </p>
              )}

              {/* GENERATE BUTTON */}
              <button
                type="button"
                onClick={handleGenerate}
                className="w-full py-4 px-6 rounded-2xl bg-stone-900 hover:bg-stone-800 text-amber-300 font-extrabold text-sm shadow-md active:scale-[0.99] transition-all flex items-center justify-center gap-2"
                id="generate-tryon-btn"
              >
                <span>✦</span> Generate Virtual Try-On
              </button>
            </div>
          )}

        </div>

        {/* MODAL FOOTER NOTE */}
        <div className="px-6 py-3 bg-stone-50 border-t border-stone-100 text-center">
          <p className="text-[11px] text-stone-500 font-medium">
            ✦ AI preview. Real fit may differ.
          </p>
        </div>

      </div>
    </div>
  );
}
