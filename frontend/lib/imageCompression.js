/**
 * Client-side image compression helper to stay safely under Vercel's ~4.5 MB
 * request body limit and the backend's 4 MB upload limit.
 */

const ALLOWED_TYPES = new Set([
  "image/jpeg",
  "image/jpg",
  "image/png",
  "image/webp",
]);

const TARGET_MAX_BYTES = 3.5 * 1024 * 1024;
const HARD_MAX_BYTES = 4 * 1024 * 1024;
const PASSTHROUGH_MAX_BYTES = 1.5 * 1024 * 1024;

function loadImageElement(file) {
  return new Promise((resolve, reject) => {
    const objectUrl = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(objectUrl);
      resolve(img);
    };
    img.onerror = () => {
      URL.revokeObjectURL(objectUrl);
      reject(new Error("Could not read image file. Please select a valid JPG, PNG, or WEBP photo."));
    };
    img.src = objectUrl;
  });
}

function canvasToBlob(canvas, mimeType, quality) {
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => {
        if (blob) {
          resolve(blob);
        } else {
          reject(new Error("Image compression failed in browser canvas."));
        }
      },
      mimeType,
      quality
    );
  });
}

/**
 * Validate and compress an image File on the client before upload.
 * @param {File} file
 * @returns {Promise<File>}
 */
export async function compressImageFile(file) {
  if (!file) {
    throw new Error("No image file selected.");
  }

  const mime = (file.type || "").toLowerCase().trim();
  if (!ALLOWED_TYPES.has(mime)) {
    throw new Error("Unsupported file format. Please choose a JPG, PNG, or WEBP image.");
  }

  const img = await loadImageElement(file);
  const origWidth = img.naturalWidth || img.width;
  const origHeight = img.naturalHeight || img.height;

  // Fast path: already small and reasonably sized
  if (file.size <= PASSTHROUGH_MAX_BYTES && Math.max(origWidth, origHeight) <= 1600) {
    return file;
  }

  const outputMime = mime === "image/webp" ? "image/webp" : "image/jpeg";
  const outputExt = outputMime === "image/webp" ? ".webp" : ".jpg";
  const baseName = (file.name || "photo").replace(/\.[^.]+$/, "");

  const attempts = [
    { maxDim: 1600, quality: 0.88 },
    { maxDim: 1600, quality: 0.76 },
    { maxDim: 1280, quality: 0.72 },
    { maxDim: 1024, quality: 0.62 },
  ];

  let lastBlob = null;
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    throw new Error("Browser canvas is unavailable for image compression.");
  }

  for (const { maxDim, quality } of attempts) {
    const scale = Math.min(1, maxDim / Math.max(origWidth, origHeight));
    const width = Math.max(1, Math.round(origWidth * scale));
    const height = Math.max(1, Math.round(origHeight * scale));

    canvas.width = width;
    canvas.height = height;
    ctx.clearRect(0, 0, width, height);
    ctx.drawImage(img, 0, 0, width, height);

    const blob = await canvasToBlob(canvas, outputMime, quality);
    lastBlob = blob;

    if (blob.size <= TARGET_MAX_BYTES) {
      return new File([blob], `${baseName}${outputExt}`, {
        type: outputMime,
        lastModified: Date.now(),
      });
    }
  }

  if (lastBlob && lastBlob.size <= HARD_MAX_BYTES) {
    return new File([lastBlob], `${baseName}${outputExt}`, {
      type: outputMime,
      lastModified: Date.now(),
    });
  }

  throw new Error("Image is still larger than 4 MB after compression. Please choose a smaller photo.");
}
