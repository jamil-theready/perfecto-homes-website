"use client";

import { useState } from "react";

/**
 * Build descriptive alt text from the image filename.
 *
 * Every gallery image used to share one string ("<title> - photo 3"), which
 * carries no meaning for screen readers and nothing for image search. Our file
 * naming already describes the subject, so read it back out: strip the leading
 * or trailing index and the repeated listing slug, then say what the photo is
 * and where it is.
 *
 *   01-courtyard.jpg                          -> "Courtyard at Siete Cuartones 352, Cusco, Peru"
 *   casona-...-courtyard-arcade-corner-01.jpg -> "Courtyard arcade corner at Casona Saphi 635, Cusco, Peru"
 *
 * Falls back to the plain title when a filename has nothing descriptive in it.
 */
function altFor(src: string, title: string, slug?: string, city?: string): string {
  const file = src.split("/").pop() ?? "";
  let base = file.replace(/\.[a-z0-9]+$/i, "").replace(/^\d+[-_]/, "").replace(/[-_]\d+$/, "");
  if (slug && base.startsWith(`${slug}-`)) base = base.slice(slug.length + 1);
  const words = base.replace(/[-_]+/g, " ").trim();
  const place = city ? `${title}, ${city}` : title;
  if (!words || /^\d+$/.test(words)) return place;
  return `${words.charAt(0).toUpperCase()}${words.slice(1)} at ${place}`;
}

export default function ImageGallery({
  images,
  title,
  youtubeVideo,
  localVideo,
  videoPoster,
  galleryNotice,
  slug,
  city,
}: {
  images: string[];
  title: string;
  youtubeVideo?: string;
  localVideo?: string;
  videoPoster?: string;
  galleryNotice?: string;
  slug?: string;
  city?: string;
}) {
  const [lightboxOpen, setLightboxOpen] = useState(false);
  const [currentIndex, setCurrentIndex] = useState(0);

  const hasYoutube = Boolean(youtubeVideo);
  const hasLocalVideo = Boolean(localVideo) && !hasYoutube;
  const hasVideo = hasYoutube || hasLocalVideo;

  if (images.length === 0 && !hasVideo) return null;

  // Build media array: video first if exists, then images
  const mediaCount = images.length + (hasVideo ? 1 : 0);
  const videoIndex = hasVideo ? 0 : -1;

  const mainImage = images[0];
  const thumbs = images.slice(1, hasVideo ? 4 : 5);
  const remaining = mediaCount - 1 - thumbs.length;
  const poster = videoPoster || mainImage;

  return (
    <>
      {/* Gallery Grid */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-6">
        {galleryNotice && <p className="mb-3 text-xs sm:text-sm text-medium-gray">{galleryNotice}</p>}
        <div className="relative grid grid-cols-1 md:grid-cols-4 md:grid-rows-2 gap-2 rounded-2xl overflow-hidden md:h-[60vh]">
          {/* Main Slot: Video or Image */}
          {hasVideo ? (
            <div
              className="md:col-span-2 md:row-span-2 aspect-[4/3] md:aspect-auto bg-dark relative cursor-pointer group"
              onClick={() => { setCurrentIndex(0); setLightboxOpen(true); }}
            >
              <img
                src={hasYoutube ? `https://img.youtube.com/vi/${youtubeVideo}/maxresdefault.jpg` : poster}
                alt={`Video tour of ${title}`}
                className="w-full h-full object-cover opacity-90 group-hover:opacity-100 transition-opacity"
              />
              <div className="absolute inset-0 flex items-center justify-center">
                <div className="w-16 h-16 rounded-full bg-white/90 flex items-center justify-center shadow-lg group-hover:scale-110 transition-transform">
                  <svg className="w-7 h-7 text-dark ml-1" fill="currentColor" viewBox="0 0 24 24">
                    <path d="M8 5v14l11-7z" />
                  </svg>
                </div>
              </div>
              <div className="absolute bottom-3 left-3 bg-black/60 text-white text-xs font-medium px-3 py-1 rounded-full">
                Video Tour
              </div>
            </div>
          ) : (
            <div
              className="md:col-span-2 md:row-span-2 aspect-[4/3] md:aspect-auto bg-gray-200 relative cursor-pointer"
              onClick={() => { setCurrentIndex(0); setLightboxOpen(true); }}
            >
              <img
                src={mainImage}
                alt={altFor(mainImage, title, slug, city)}
                className="w-full h-full object-cover"
              />
            </div>
          )}

          {/* Thumbnail Grid: first 4 images (or 3 if video took main slot + first image moves here) */}
          {(hasVideo ? images.slice(0, 4) : thumbs).map((img, i) => {
            const mediaIdx = i + 1;
            const isLast = i === (hasVideo ? 3 : thumbs.length - 1);
            const moreCount = hasVideo ? images.length - 4 : remaining;
            return (
              <div
                key={i}
                className="hidden md:block bg-gray-200 relative cursor-pointer h-full min-h-0"
                onClick={() => { setCurrentIndex(mediaIdx); setLightboxOpen(true); }}
              >
                <img
                  src={img}
                  alt={altFor(img, title, slug, city)}
                  className="w-full h-full object-cover hover:opacity-90 transition-opacity"
                />
                {isLast && moreCount > 0 && (
                  <div className="absolute inset-0 bg-black/50 flex items-center justify-center">
                    <span className="text-white text-lg font-semibold">+{moreCount} more</span>
                  </div>
                )}
              </div>
            );
          })}

          {/* Mobile: show all button */}
          {mediaCount > 1 && (
            <button
              className="md:hidden absolute bottom-4 right-4 bg-white/90 text-dark text-sm font-semibold px-4 py-2 rounded-lg shadow"
              onClick={() => { setCurrentIndex(0); setLightboxOpen(true); }}
            >
              View All {mediaCount} {hasVideo ? "Photos & Video" : "Photos"}
            </button>
          )}
        </div>
      </section>

      {/* Lightbox */}
      {lightboxOpen && (
        <div
          className="fixed inset-0 z-[200] bg-black/95 flex items-center justify-center"
          onClick={() => setLightboxOpen(false)}
        >
          {/* Close */}
          <button
            className="absolute top-4 right-4 text-white/80 hover:text-white z-10 text-2xl font-light"
            onClick={() => setLightboxOpen(false)}
            aria-label="Close gallery"
          >
            &times;
          </button>

          {/* Counter */}
          <div className="absolute top-4 left-4 text-white/60 text-sm">
            {currentIndex + 1} / {mediaCount}{currentIndex === videoIndex ? " (Video)" : ""}
          </div>

          {/* Previous */}
          {currentIndex > 0 && (
            <button
              className="absolute left-4 top-1/2 -translate-y-1/2 text-white/80 hover:text-white text-3xl font-light z-10 w-12 h-12 flex items-center justify-center"
              onClick={(e) => { e.stopPropagation(); setCurrentIndex((prev) => prev - 1); }}
              aria-label="Previous"
            >
              &lsaquo;
            </button>
          )}

          {/* Next */}
          {currentIndex < mediaCount - 1 && (
            <button
              className="absolute right-4 top-1/2 -translate-y-1/2 text-white/80 hover:text-white text-3xl font-light z-10 w-12 h-12 flex items-center justify-center"
              onClick={(e) => { e.stopPropagation(); setCurrentIndex((prev) => prev + 1); }}
              aria-label="Next"
            >
              &rsaquo;
            </button>
          )}

          {/* Content: Image or Video */}
          {currentIndex === videoIndex ? (
            <div
              className="w-[90vw] max-w-4xl aspect-video"
              onClick={(e) => e.stopPropagation()}
            >
              {hasYoutube ? (
                <iframe
                  src={`https://www.youtube.com/embed/${youtubeVideo}?autoplay=1`}
                  title="Property Video Tour"
                  allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                  allowFullScreen
                  className="w-full h-full rounded-lg"
                />
              ) : (
                <video
                  src={localVideo}
                  poster={poster}
                  controls
                  autoPlay
                  playsInline
                  className="w-full h-full rounded-lg bg-black object-contain"
                >
                  Your browser does not support this video.
                </video>
              )}
            </div>
          ) : (
            <img
              src={images[hasVideo ? currentIndex - 1 : currentIndex]}
              alt={altFor(images[hasVideo ? currentIndex - 1 : currentIndex] ?? mainImage, title, slug, city)}
              className="max-h-[85vh] max-w-[90vw] object-contain"
              onClick={(e) => e.stopPropagation()}
            />
          )}
        </div>
      )}
    </>
  );
}
