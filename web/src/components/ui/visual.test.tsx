import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { BentukLevel } from "./bentuk-level";
import { IkonMedis } from "./ikon-medis";
import { Ilustrasi } from "./ilustrasi";
import { RiskBadge } from "./risk-badge";

// Komponen visual Tahap 9: bentuk level, ikon medis, dan ilustrasi.
describe("BentukLevel", () => {
  it("bentuk berbeda untuk setiap level dan disembunyikan dari pembaca layar", () => {
    const { container } = render(
      <>
        <BentukLevel level="kritis" />
        <BentukLevel level="tinggi" />
        <BentukLevel level="sedang" />
        <BentukLevel level="rendah" />
        <BentukLevel level={null} ukuran={20} />
      </>,
    );
    const svg = [...container.querySelectorAll("svg")];
    expect(svg.map((s) => s.dataset.level)).toEqual(["kritis", "tinggi", "sedang", "rendah", "belum"]);
    for (const s of svg) expect(s).toHaveAttribute("aria-hidden", "true");
    // Segi delapan, segitiga, belah ketupat, lingkaran centang, dan lingkaran putus-putus.
    expect(svg[0]?.querySelector("path")).toHaveAttribute("d", "M5 1h6l4 4v6l-4 4H5l-4-4V5z");
    expect(svg[0]?.querySelector("path")).toHaveAttribute("fill", "#c62828");
    expect(svg[1]?.querySelector("path")).toHaveAttribute("d", "M8 1.2 15.3 14.6H.7z");
    expect(svg[2]?.querySelector("path")).toHaveAttribute("d", "M8 .8 15.2 8 8 15.2.8 8z");
    expect(svg[3]?.querySelector("circle")).toHaveAttribute("fill", "#2f8f4e");
    expect(svg[4]?.querySelector("circle")).toHaveAttribute("stroke-dasharray", "2.6 2");
    expect(svg[4]).toHaveAttribute("width", "20");
    expect(svg[0]).toHaveAttribute("width", "14");
  });

  it("terbalik: bentuk putih dengan tanda berwarna", () => {
    const { container } = render(<BentukLevel level="kritis" terbalik />);
    const [bentuk, tanda] = container.querySelectorAll("path");
    expect(bentuk).toHaveAttribute("fill", "#fff");
    expect(tanda).toHaveAttribute("stroke", "#c62828");
  });
});

describe("RiskBadge", () => {
  it("Kritis berlatar merah dengan bentuk putih, level lain memakai bentuk berwarna", () => {
    const { container } = render(
      <>
        <RiskBadge level="kritis" />
        <RiskBadge level="sedang" />
      </>,
    );
    expect(screen.getByText("Kritis")).toHaveClass("bg-kritis");
    const [kritis, sedang] = container.querySelectorAll("svg");
    expect(kritis?.dataset.level).toBe("kritis");
    expect(kritis?.querySelector("path")).toHaveAttribute("fill", "#fff");
    expect(sedang?.dataset.level).toBe("sedang");
    expect(sedang?.querySelector("path")).toHaveAttribute("fill", "#e0a100");
  });
});

describe("IkonMedis dan Ilustrasi", () => {
  it("ikon medis mengikuti warna teks dan dilewati pembaca layar", () => {
    const { container } = render(
      <>
        <IkonMedis nama="nadi" />
        <IkonMedis nama="dokter" ukuran={30} className="text-biru" />
      </>,
    );
    const [nadi, dokter] = container.querySelectorAll("svg");
    expect(nadi).toHaveAttribute("aria-hidden", "true");
    expect(nadi).toHaveAttribute("width", "24");
    expect(nadi?.querySelector("path")).toHaveAttribute("fill", "currentColor");
    expect(dokter).toHaveAttribute("width", "30");
    expect(dokter).toHaveClass("text-biru");
  });

  it("ilustrasi berupa gambar hiasan dengan tinggi mengikuti rasio aslinya", () => {
    const { container } = render(
      <>
        <Ilustrasi nama="masuk" lebar={180} />
        <Ilustrasi nama="tidak_ditemukan" lebar={200} className="mx-auto" />
        <Ilustrasi nama="avatar_eir" lebar={34} />
      </>,
    );
    const [masuk, tidakDitemukan, avatar] = container.querySelectorAll("img");
    expect(masuk).toHaveAttribute("alt", "");
    expect(masuk).toHaveAttribute("height", "115");
    expect(masuk?.getAttribute("src")).toContain("masuk");
    expect(tidakDitemukan).toHaveAttribute("height", "160");
    expect(tidakDitemukan).toHaveClass("mx-auto");
    expect(avatar).toHaveAttribute("height", "34");
    expect(avatar?.dataset.ilustrasi).toBe("avatar_eir");
  });
});
