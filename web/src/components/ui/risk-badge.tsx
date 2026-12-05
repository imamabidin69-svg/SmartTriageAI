import type { RiskLevel } from "@/api/tipe";
import { LABEL_LEVEL } from "@/lib/label";
import { BentukLevel } from "./bentuk-level";

// Hanya Kritis yang berlatar merah penuh. Level lain cukup bentuk kecil berwarna dan teks tebal. Bentuknya berbeda per
// level (Tahap 9), jadi level tetap terbaca tanpa mengandalkan warna (sama dengan aplikasi mobile).
export function RiskBadge({ level }: { level: RiskLevel }) {
  const kritis = level === "kritis";
  return (
    <span
      className={`inline-flex items-center gap-1.5 text-sm font-bold ${
        kritis ? "rounded bg-kritis px-2 py-0.5 text-white" : "text-teks"
      }`}
    >
      <BentukLevel level={level} ukuran={kritis ? 13 : 15} terbalik={kritis} />
      {LABEL_LEVEL[level]}
    </span>
  );
}
