"use client";

import React, { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { api, getToken, API_BASE_URL } from "@/lib/api";
import { compressImageFile } from "@/lib/imageCompression";

export default function ProfilePage() {
  const router = useRouter();
  const { user, isAuthenticated, loading: authLoading, refreshUser } = useAuth();

  // Profile Form State
  const [profile, setProfile] = useState(null);
  const [heightCm, setHeightCm] = useState("");
  const [chestCm, setChestCm] = useState("");
  const [waistCm, setWaistCm] = useState("");
  const [hipsCm, setHipsCm] = useState("");
  const [shoulderCm, setShoulderCm] = useState("");
  const [photoConsent, setPhotoConsent] = useState(false);

  // Blob URLs for private photos (loaded with Bearer token)
  const [photoBlobs, setPhotoBlobs] = useState({ 1: null, 2: null, 3: null });
  const [uploadingSlot, setUploadingSlot] = useState(null);

  // UI state
  const [pageLoading, setPageLoading] = useState(true);
  const [savingMeasurements, setSavingMeasurements] = useState(false);
  const [deletingPhotos, setDeletingPhotos] = useState(false);
  const [feedbackMessage, setFeedbackMessage] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);

  const fileInputRef1 = useRef(null);
  const fileInputRef2 = useRef(null);
  const fileInputRef3 = useRef(null);

  // Helper to load private image with Bearer token and convert to blob URL
  const loadPhotoBlob = async (slot) => {
    const token = getToken();
    if (!token) return;

    try {
      const response = await fetch(`${API_BASE_URL}/profile/photo/${slot}`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (response.ok) {
        const blob = await response.blob();
        const blobUrl = URL.createObjectURL(blob);
        setPhotoBlobs((prev) => {
          if (prev[slot]) URL.revokeObjectURL(prev[slot]); // Clean up old blob URL
          return { ...prev, [slot]: blobUrl };
        });
      } else {
        setPhotoBlobs((prev) => ({ ...prev, [slot]: null }));
      }
    } catch (err) {
      console.warn(`Could not load private photo for slot ${slot}:`, err);
    }
  };

  // Fetch profile on mount
  useEffect(() => {
    async function loadProfile() {
      if (!isAuthenticated) return;
      setPageLoading(true);
      setErrorMessage(null);

      try {
        const data = await api.get("/profile");
        setProfile(data);
        setHeightCm(data.height_cm ?? "");
        setChestCm(data.chest_cm ?? "");
        setWaistCm(data.waist_cm ?? "");
        setHipsCm(data.hips_cm ?? "");
        setShoulderCm(data.shoulder_cm ?? "");
        setPhotoConsent(data.photo_consent ?? false);

        // Load existing private photos as blob URLs
        if (data.photo_1) loadPhotoBlob(1);
        if (data.photo_2) loadPhotoBlob(2);
        if (data.photo_3) loadPhotoBlob(3);
      } catch (err) {
        console.error("Failed to load profile:", err);
        setErrorMessage(err.message || "Failed to load profile details.");
      } finally {
        setPageLoading(false);
      }
    }

    if (!authLoading && isAuthenticated) {
      loadProfile();
    }
  }, [authLoading, isAuthenticated]);

  // Save Measurements
  const handleSaveMeasurements = async (e) => {
    e.preventDefault();
    setSavingMeasurements(true);
    setFeedbackMessage(null);
    setErrorMessage(null);

    try {
      const updated = await api.put("/profile", {
        height_cm: heightCm !== "" ? parseFloat(heightCm) : null,
        chest_cm: chestCm !== "" ? parseFloat(chestCm) : null,
        waist_cm: waistCm !== "" ? parseFloat(waistCm) : null,
        hips_cm: hipsCm !== "" ? parseFloat(hipsCm) : null,
        shoulder_cm: shoulderCm !== "" ? parseFloat(shoulderCm) : null,
        photo_consent: photoConsent,
      });

      setProfile(updated);
      await refreshUser();
      setFeedbackMessage("✓ Body measurements updated successfully!");
      setTimeout(() => setFeedbackMessage(null), 4000);
    } catch (err) {
      setErrorMessage(err.message || "Failed to save measurements.");
    } finally {
      setSavingMeasurements(false);
    }
  };

  // Toggle Consent Checkbox
  const handleConsentToggle = async (e) => {
    const isChecked = e.target.checked;
    setPhotoConsent(isChecked);
    try {
      await api.put("/profile", { photo_consent: isChecked });
      if (profile) setProfile({ ...profile, photo_consent: isChecked });
    } catch (err) {
      console.warn("Failed to sync photo consent:", err);
    }
  };

  // Upload Photo to a Slot (1, 2, or 3)
  const handlePhotoUpload = async (slot, file) => {
    if (!file) return;

    if (!photoConsent) {
      setErrorMessage("Please check the consent box below before uploading photos.");
      return;
    }

    // Ensure photo_consent is saved on backend first
    try {
      await api.put("/profile", { photo_consent: true });
    } catch (err) {
      console.warn("Could not save consent prior to photo upload:", err);
    }

    setUploadingSlot(slot);
    setErrorMessage(null);
    setFeedbackMessage(null);

    try {
      const preparedFile = await compressImageFile(file);
      const formData = new FormData();
      formData.append("file", preparedFile);

      const token = getToken();
      const res = await fetch(`${API_BASE_URL}/profile/photo?slot=${slot}`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
        body: formData,
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Failed to upload photo.");
      }

      setProfile(data);
      // Reload updated private photo as a fresh blob URL
      await loadPhotoBlob(slot);
      await refreshUser();

      setFeedbackMessage(`✓ Photo slot ${slot} uploaded successfully!`);
      setTimeout(() => setFeedbackMessage(null), 4000);
    } catch (err) {
      setErrorMessage(err.message || "Photo upload failed.");
    } finally {
      setUploadingSlot(null);
    }
  };

  // Delete All User Photos
  const handleDeletePhotos = async () => {
    if (!confirm("Are you sure you want to delete all your private body photos from the server?")) {
      return;
    }

    setDeletingPhotos(true);
    setErrorMessage(null);
    setFeedbackMessage(null);

    try {
      await api.delete("/profile/photos");

      // Revoke all local blob URLs
      Object.values(photoBlobs).forEach((url) => {
        if (url) URL.revokeObjectURL(url);
      });
      setPhotoBlobs({ 1: null, 2: null, 3: null });

      // Update state
      if (profile) {
        setProfile({ ...profile, photo_1: null, photo_2: null, photo_3: null });
      }
      await refreshUser();

      setFeedbackMessage("✓ All private body photos have been deleted from the server.");
      setTimeout(() => setFeedbackMessage(null), 4000);
    } catch (err) {
      setErrorMessage(err.message || "Failed to delete photos.");
    } finally {
      setDeletingPhotos(false);
    }
  };

  // Guard: Login required
  if (!authLoading && !isAuthenticated) {
    return (
      <div className="max-w-md mx-auto my-20 p-8 sm:p-10 text-center bg-white rounded-3xl border border-stone-200 shadow-sm">
        <div className="w-14 h-14 rounded-2xl bg-stone-100 flex items-center justify-center mx-auto text-2xl mb-4">
          🔒
        </div>
        <h1 className="text-2xl font-extrabold text-stone-900 mb-2">Private Fit Profile</h1>
        <p className="text-sm text-stone-500 mb-8">
          Please log in to manage your private body measurements and virtual trial room photos.
        </p>
        <Link
          href="/login?redirect=/profile"
          className="w-full inline-block py-3.5 px-6 rounded-full bg-stone-900 hover:bg-stone-800 text-white font-bold text-sm shadow-md transition-all"
        >
          Sign In
        </Link>
      </div>
    );
  }

  const hasPhoto1 = Boolean(profile?.photo_1);

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-16 w-full">
      
      {/* 1. DYNAMIC PROFILE BANNER */}
      {!pageLoading && !hasPhoto1 && (
        <div
          className="mb-8 p-5 sm:p-6 rounded-3xl bg-amber-500/10 border border-amber-500/30 text-amber-950 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 shadow-sm animate-in fade-in"
          id="profile-incomplete-banner"
        >
          <div className="flex items-center gap-3.5">
            <div className="w-10 h-10 rounded-2xl bg-amber-500/20 text-amber-800 flex items-center justify-center font-bold text-lg flex-shrink-0">
              ✦
            </div>
            <div>
              <h2 className="font-extrabold text-stone-900 text-base">
                Complete your profile to use the AI Trial Room
              </h2>
              <p className="text-xs sm:text-sm text-amber-900/80 mt-0.5">
                Upload your primary full-body photo below so our virtual trial room model can drape authentic clothing onto your figure.
              </p>
            </div>
          </div>
          <a
            href="#photos-section"
            className="px-4 py-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white font-bold text-xs shadow-sm transition-all whitespace-nowrap flex-shrink-0"
          >
            Upload Photo ↓
          </a>
        </div>
      )}

      {!pageLoading && hasPhoto1 && (
        <div
          className="mb-8 p-4 sm:p-5 rounded-3xl bg-emerald-50 border border-emerald-200 text-emerald-950 flex items-center justify-between gap-4 shadow-sm animate-in fade-in"
          id="profile-ready-banner"
        >
          <div className="flex items-center gap-3">
            <span className="w-8 h-8 rounded-full bg-emerald-100 text-emerald-700 font-bold flex items-center justify-center text-sm">
              ✓
            </span>
            <div>
              <p className="font-bold text-emerald-950 text-sm">Profile Ready for AI Try-On</p>
              <p className="text-xs text-emerald-800/80">Your full-body photo is saved securely. You can now try on any garment in the catalog.</p>
            </div>
          </div>
          <Link
            href="/products"
            className="px-4 py-2 rounded-xl bg-stone-900 hover:bg-stone-800 text-white font-bold text-xs shadow-sm transition-all whitespace-nowrap"
          >
            Browse Garments →
          </Link>
        </div>
      )}

      {/* PAGE HEADER */}
      <div className="mb-8 pb-4 border-b border-stone-200">
        <h1 className="text-3xl font-extrabold tracking-tight text-stone-900">
          Personal Fit Profile
        </h1>
        <p className="text-sm text-stone-500 mt-1">
          Manage your body measurements and private fit photos for tailored size guidance and virtual try-ons.
        </p>
      </div>

      {/* FEEDBACK & ERROR ALERTS */}
      {feedbackMessage && (
        <div className="mb-6 p-4 rounded-2xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-sm font-semibold flex items-center gap-2">
          <span>{feedbackMessage}</span>
        </div>
      )}

      {errorMessage && (
        <div className="mb-6 p-4 rounded-2xl bg-red-50 border border-red-200 text-red-800 text-sm font-semibold flex items-center gap-2">
          <span>{errorMessage}</span>
        </div>
      )}

      <div className="space-y-12">
        
        {/* 2. BODY MEASUREMENTS SECTION */}
        <section className="bg-white p-6 sm:p-8 rounded-3xl border border-stone-200/90 shadow-sm">
          <div className="mb-6 pb-4 border-b border-stone-100 flex items-center justify-between">
            <div>
              <h2 className="text-lg font-bold text-stone-900 flex items-center gap-2">
                <span>📏</span> Body Measurements (cm)
              </h2>
              <p className="text-xs text-stone-500 mt-0.5">
                All measurements are optional and used solely for accurate size chart matching.
              </p>
            </div>
          </div>

          <form onSubmit={handleSaveMeasurements} className="space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
              
              {/* Height */}
              <div className="bg-stone-50/70 p-4 rounded-2xl border border-stone-200/60">
                <label className="block text-xs font-bold uppercase tracking-wider text-stone-800 mb-1">
                  Height (cm)
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={heightCm}
                  onChange={(e) => setHeightCm(e.target.value)}
                  placeholder="e.g. 175"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-stone-200 text-sm font-semibold text-stone-900 focus:outline-none focus:ring-2 focus:ring-stone-900/10"
                  id="input-height"
                />
                <p className="mt-2 text-[11px] text-stone-500 leading-relaxed">
                  Stand barefoot against a flat wall, measuring from floor to the crown of your head.
                </p>
              </div>

              {/* Chest */}
              <div className="bg-stone-50/70 p-4 rounded-2xl border border-stone-200/60">
                <label className="block text-xs font-bold uppercase tracking-wider text-stone-800 mb-1">
                  Chest / Bust (cm)
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={chestCm}
                  onChange={(e) => setChestCm(e.target.value)}
                  placeholder="e.g. 96"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-stone-200 text-sm font-semibold text-stone-900 focus:outline-none focus:ring-2 focus:ring-stone-900/10"
                  id="input-chest"
                />
                <p className="mt-2 text-[11px] text-stone-500 leading-relaxed">
                  Measure around the fullest part of your chest, keeping tape level across your back.
                </p>
              </div>

              {/* Waist */}
              <div className="bg-stone-50/70 p-4 rounded-2xl border border-stone-200/60">
                <label className="block text-xs font-bold uppercase tracking-wider text-stone-800 mb-1">
                  Waist (cm)
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={waistCm}
                  onChange={(e) => setWaistCm(e.target.value)}
                  placeholder="e.g. 80"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-stone-200 text-sm font-semibold text-stone-900 focus:outline-none focus:ring-2 focus:ring-stone-900/10"
                  id="input-waist"
                />
                <p className="mt-2 text-[11px] text-stone-500 leading-relaxed">
                  Measure around your natural waistline, just above the belly button.
                </p>
              </div>

              {/* Hips */}
              <div className="bg-stone-50/70 p-4 rounded-2xl border border-stone-200/60">
                <label className="block text-xs font-bold uppercase tracking-wider text-stone-800 mb-1">
                  Hips (cm)
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={hipsCm}
                  onChange={(e) => setHipsCm(e.target.value)}
                  placeholder="e.g. 102"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-stone-200 text-sm font-semibold text-stone-900 focus:outline-none focus:ring-2 focus:ring-stone-900/10"
                  id="input-hips"
                />
                <p className="mt-2 text-[11px] text-stone-500 leading-relaxed">
                  Measure around the fullest part of your hips with feet placed together.
                </p>
              </div>

              {/* Shoulder */}
              <div className="bg-stone-50/70 p-4 rounded-2xl border border-stone-200/60">
                <label className="block text-xs font-bold uppercase tracking-wider text-stone-800 mb-1">
                  Shoulder Width (cm)
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={shoulderCm}
                  onChange={(e) => setShoulderCm(e.target.value)}
                  placeholder="e.g. 44"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-stone-200 text-sm font-semibold text-stone-900 focus:outline-none focus:ring-2 focus:ring-stone-900/10"
                  id="input-shoulder"
                />
                <p className="mt-2 text-[11px] text-stone-500 leading-relaxed">
                  Measure across your upper back from the tip of one shoulder bone to the other.
                </p>
              </div>

            </div>

            <div className="flex justify-end pt-2">
              <button
                type="submit"
                disabled={savingMeasurements}
                className="py-3 px-6 rounded-2xl bg-stone-900 hover:bg-stone-800 text-white text-xs font-bold shadow-sm transition-all flex items-center gap-2 disabled:opacity-50"
                id="save-measurements-btn"
              >
                {savingMeasurements ? "Saving..." : "Save Measurements"}
              </button>
            </div>
          </form>
        </section>

        {/* 3. PHOTO SECTION & TIPS */}
        <section id="photos-section" className="bg-white p-6 sm:p-8 rounded-3xl border border-stone-200/90 shadow-sm space-y-8">
          <div className="pb-4 border-b border-stone-100 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <h2 className="text-lg font-bold text-stone-900 flex items-center gap-2">
                <span>📸</span> Private Body Photos
              </h2>
              <p className="text-xs text-stone-500 mt-0.5">
                Slot 1 is required for the AI trial room. Slots 2 &amp; 3 are optional. Loaded privately via secure tokens.
              </p>
            </div>

            {/* DELETE ALL PHOTOS BUTTON */}
            {(profile?.photo_1 || profile?.photo_2 || profile?.photo_3) && (
              <button
                type="button"
                onClick={handleDeletePhotos}
                disabled={deletingPhotos}
                className="py-2 px-4 rounded-xl bg-red-50 hover:bg-red-100 text-red-700 border border-red-200 text-xs font-bold transition-all flex items-center gap-1.5 self-start sm:self-auto"
                id="delete-photos-btn"
              >
                {deletingPhotos ? "Deleting..." : "🗑️ Delete my photos"}
              </button>
            )}
          </div>

          {/* BEST PRACTICE TIPS */}
          <div className="p-5 rounded-2xl bg-stone-50 border border-stone-200/70">
            <h3 className="text-xs font-bold uppercase tracking-wider text-stone-800 mb-3 flex items-center gap-1.5">
              <span>💡</span> Tips for best virtual try-on results:
            </h3>
            <ul className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs text-stone-600">
              <li className="flex items-start gap-2">
                <span className="text-amber-700 font-bold">•</span>
                <span><strong>Stand straight</strong> facing the camera with arms slightly parted.</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-amber-700 font-bold">•</span>
                <span><strong>Plain background:</strong> Use a clean, solid, well-lit neutral wall.</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-amber-700 font-bold">•</span>
                <span><strong>Fitted clothes:</strong> Wear a snug t-shirt and fitted pants or leggings.</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-amber-700 font-bold">•</span>
                <span><strong>Full body visible:</strong> Ensure your entire frame is captured from head to toe.</span>
              </li>
            </ul>
          </div>

          {/* REQUIRED CONSENT CHECKBOX */}
          <div className="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/30">
            <label className="flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={photoConsent}
                onChange={handleConsentToggle}
                className="mt-0.5 w-4 h-4 rounded border-stone-300 text-stone-900 focus:ring-stone-900 cursor-pointer"
                id="photo-consent-checkbox"
              />
              <span className="text-xs text-stone-800 leading-relaxed font-medium">
                <strong className="font-bold text-stone-950">Required Consent:</strong> I agree that my uploaded body photos are stored securely, used solely for virtual try-on inference, and can be viewed or deleted by me at any time.
              </span>
            </label>
          </div>

          {/* PHOTO SLOTS GRID */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            
            {/* SLOT 1 (REQUIRED) */}
            <div className="border border-stone-200 rounded-2xl p-4 bg-stone-50/50 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-stone-900">
                    Slot 1 (Required)
                  </span>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-800">
                    Primary Fit Photo
                  </span>
                </div>
                <p className="text-[11px] text-stone-500 mb-4">
                  Full body front view, head to toe.
                </p>

                {/* Preview Box */}
                <div className="aspect-[3/4] bg-white rounded-xl border border-dashed border-stone-300 overflow-hidden relative flex items-center justify-center">
                  {photoBlobs[1] ? (
                    <img
                      src={photoBlobs[1]}
                      alt="Primary Fit Photo Preview"
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <div className="text-center p-4 text-stone-400">
                      <div className="text-3xl mb-1">🧍</div>
                      <span className="text-xs font-semibold">No photo uploaded</span>
                    </div>
                  )}

                  {uploadingSlot === 1 && (
                    <div className="absolute inset-0 bg-stone-900/60 backdrop-blur-xs flex items-center justify-center text-white text-xs font-bold">
                      Uploading...
                    </div>
                  )}
                </div>
              </div>

              <div className="mt-4">
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  ref={fileInputRef1}
                  onChange={(e) => handlePhotoUpload(1, e.target.files?.[0])}
                  className="hidden"
                  id="file-input-slot-1"
                />
                <button
                  type="button"
                  onClick={() => fileInputRef1.current?.click()}
                  disabled={uploadingSlot === 1}
                  className="w-full py-2.5 px-3 rounded-xl bg-stone-900 hover:bg-stone-800 text-white font-bold text-xs shadow-sm transition-all text-center block disabled:opacity-50"
                  id="upload-slot-1-btn"
                >
                  {photoBlobs[1] ? "Replace Photo 1" : "Upload Full-Body Photo"}
                </button>
              </div>
            </div>

            {/* SLOT 2 (OPTIONAL) */}
            <div className="border border-stone-200 rounded-2xl p-4 bg-stone-50/50 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-stone-900">
                    Slot 2 (Optional)
                  </span>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-stone-200 text-stone-700">
                    Side / Alternate
                  </span>
                </div>
                <p className="text-[11px] text-stone-500 mb-4">
                  Profile or alternate standing angle.
                </p>

                {/* Preview Box */}
                <div className="aspect-[3/4] bg-white rounded-xl border border-dashed border-stone-300 overflow-hidden relative flex items-center justify-center">
                  {photoBlobs[2] ? (
                    <img
                      src={photoBlobs[2]}
                      alt="Side View Preview"
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <div className="text-center p-4 text-stone-400">
                      <div className="text-3xl mb-1">🧍</div>
                      <span className="text-xs font-semibold">Optional</span>
                    </div>
                  )}

                  {uploadingSlot === 2 && (
                    <div className="absolute inset-0 bg-stone-900/60 backdrop-blur-xs flex items-center justify-center text-white text-xs font-bold">
                      Uploading...
                    </div>
                  )}
                </div>
              </div>

              <div className="mt-4">
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  ref={fileInputRef2}
                  onChange={(e) => handlePhotoUpload(2, e.target.files?.[0])}
                  className="hidden"
                  id="file-input-slot-2"
                />
                <button
                  type="button"
                  onClick={() => fileInputRef2.current?.click()}
                  disabled={uploadingSlot === 2}
                  className="w-full py-2.5 px-3 rounded-xl bg-stone-200 hover:bg-stone-300 text-stone-900 font-bold text-xs transition-all text-center block disabled:opacity-50"
                  id="upload-slot-2-btn"
                >
                  {photoBlobs[2] ? "Replace Photo 2" : "Upload Slot 2"}
                </button>
              </div>
            </div>

            {/* SLOT 3 (OPTIONAL) */}
            <div className="border border-stone-200 rounded-2xl p-4 bg-stone-50/50 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-stone-900">
                    Slot 3 (Optional)
                  </span>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-stone-200 text-stone-700">
                    Back / Close-up
                  </span>
                </div>
                <p className="text-[11px] text-stone-500 mb-4">
                  Back fit or upper body close-up.
                </p>

                {/* Preview Box */}
                <div className="aspect-[3/4] bg-white rounded-xl border border-dashed border-stone-300 overflow-hidden relative flex items-center justify-center">
                  {photoBlobs[3] ? (
                    <img
                      src={photoBlobs[3]}
                      alt="Back View Preview"
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <div className="text-center p-4 text-stone-400">
                      <div className="text-3xl mb-1">🧍</div>
                      <span className="text-xs font-semibold">Optional</span>
                    </div>
                  )}

                  {uploadingSlot === 3 && (
                    <div className="absolute inset-0 bg-stone-900/60 backdrop-blur-xs flex items-center justify-center text-white text-xs font-bold">
                      Uploading...
                    </div>
                  )}
                </div>
              </div>

              <div className="mt-4">
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  ref={fileInputRef3}
                  onChange={(e) => handlePhotoUpload(3, e.target.files?.[0])}
                  className="hidden"
                  id="file-input-slot-3"
                />
                <button
                  type="button"
                  onClick={() => fileInputRef3.current?.click()}
                  disabled={uploadingSlot === 3}
                  className="w-full py-2.5 px-3 rounded-xl bg-stone-200 hover:bg-stone-300 text-stone-900 font-bold text-xs transition-all text-center block disabled:opacity-50"
                  id="upload-slot-3-btn"
                >
                  {photoBlobs[3] ? "Replace Photo 3" : "Upload Slot 3"}
                </button>
              </div>
            </div>

          </div>

          {/* PRIVACY FOOTER NOTE */}
          <div className="pt-4 border-t border-stone-100 flex items-center gap-2 text-xs text-stone-500">
            <span>🔒</span>
            <span>All photos are stored privately under your authenticated account and are never served publicly.</span>
          </div>
        </section>

      </div>
    </div>
  );
}
