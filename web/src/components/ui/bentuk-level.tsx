import type { RiskLevel } from "@/api/tipe";

const WARNA: Record<RiskLevel, string> = {
  kritis: "#c62828",
  tinggi: "#e8590c",
  sedang: "#e0a100",
  rendah: "#2f8f4e",
};
const WARNA_BELUM = "#8c97a4";

interface Props {
  /** null berarti belum dinilai. */
  level: RiskLevel | null;
  ukuran?: number;
  /** Bentuk putih dengan tanda berwarna, untuk dipasang di atas latar berwarna level. */
  terbalik?: boolean;
}

/**
 * Bentuk penanda level (Tahap 9), sama dengan aplikasi mobile: segi delapan Kritis, segitiga Tinggi, belah ketupat
 * Sedang, lingkaran centang Rendah, dan lingkaran putus-putus untuk yang belum dinilai. Bentuknya berbeda supaya level
 * bisa dikenali tanpa bergantung pada warna (WCAG 1.4.1). Hanya hiasan: teks level selalu ada di sebelahnya.
 */
export function BentukLevel({ level, ukuran = 14, terbalik = false }: Props) {
  const warna = level ? WARNA[level] : WARNA_BELUM;
  const latar = terbalik ? "#fff" : warna;
  const tanda = terbalik ? warna : "#fff";
  return (
    <svg
      width={ukuran}
      height={ukuran}
      viewBox="0 0 16 16"
      aria-hidden="true"
      focusable="false"
      className="shrink-0"
      data-level={level ?? "belum"}
    >
      {level === "kritis" ? (
        <>
          <path d="M5 1h6l4 4v6l-4 4H5l-4-4V5z" fill={latar} />
          <path d="M8 4.2v4.6" stroke={tanda} strokeWidth="2" strokeLinecap="round" />
          <circle cx="8" cy="11.6" r="1.1" fill={tanda} />
        </>
      ) : null}
      {level === "tinggi" ? (
        <>
          <path d="M8 1.2 15.3 14.6H.7z" fill={latar} stroke={latar} strokeLinejoin="round" />
          <path d="M8 6v4" stroke={tanda} strokeWidth="1.9" strokeLinecap="round" />
          <circle cx="8" cy="12.3" r="1" fill={tanda} />
        </>
      ) : null}
      {level === "sedang" ? (
        <>
          <path d="M8 .8 15.2 8 8 15.2.8 8z" fill={latar} />
          <path d="M5.3 8h5.4" stroke={tanda} strokeWidth="1.9" strokeLinecap="round" />
        </>
      ) : null}
      {level === "rendah" ? (
        <>
          <circle cx="8" cy="8" r="7.2" fill={latar} />
          <path
            d="m4.9 8.2 2.1 2.1 4.1-4.4"
            stroke={tanda}
            strokeWidth="1.8"
            fill="none"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </>
      ) : null}
      {level === null ? (
        <circle cx="8" cy="8" r="6.4" fill="none" stroke={warna} strokeWidth="1.8" strokeDasharray="2.6 2" />
      ) : null}
    </svg>
  );
}
