// The warm tile that carries the upload glyph in the header and the
// update toast: one component so both places share the same drawing.
// public/icon.svg (and every app icon generated from it) is this exact
// tile and glyph, so the mark in the UI and the OS icon match.
export function BrandMark({ size = 36 }: { size?: number }) {
  return (
    <span
      className="brand-mark"
      style={{ width: size, height: size, borderRadius: Math.round(size * 0.3) }}
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 24 24"
        width={Math.round(size * 0.53)}
        height={Math.round(size * 0.53)}
        aria-hidden="true"
      >
        <path d="M12 16V4m0 0 5 5m-5-5-5 5" />
        <path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" />
      </svg>
    </span>
  );
}
