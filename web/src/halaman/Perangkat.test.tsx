import { screen, waitFor, within } from "@testing-library/react";
import { HttpResponse, http } from "msw";
import { describe, expect, it, vi } from "vitest";
import { renderRute } from "@/uji/render";
import { API, DAFTAR_PERANGKAT, problem, server } from "@/uji/server";

const SIMULATOR = DAFTAR_PERANGKAT[0];
const ESP32 = DAFTAR_PERANGKAT[1];
const KUNCI = "stp_1a2b3c4d_abcdefghijklmnopqrstuvwxyzABCDEF";

async function bukaPerangkat() {
  const hasil = renderRute("/perangkat");
  await screen.findByRole("table");
  return hasil;
}

function baris(nama: string) {
  return screen.getByRole("row", { name: new RegExp(nama) });
}

describe("Perangkat", () => {
  it("menampilkan perangkat, bed, koneksi, dan status", async () => {
    await bukaPerangkat();
    expect(baris("Simulator ICU-1")).toHaveTextContent("Simulator");
    expect(baris("Simulator ICU-1")).toHaveTextContent("Terhubung");
    expect(baris("Simulator ICU-1")).toHaveTextContent("stp_1a2b3c4d_...");
    expect(baris("ESP32 ICU-2")).toHaveTextContent("Terputus");
    expect(baris("ESP32 ICU-2")).toHaveTextContent("Terakhir");
    const cadangan = baris("Cadangan");
    expect(cadangan).toHaveTextContent("Belum dipasang");
    expect(cadangan).toHaveTextContent("Belum pernah mengirim");
    expect(cadangan).toHaveTextContent("Nonaktif");
    expect(within(cadangan).getByRole("button", { name: "Aktifkan" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Perangkat" })).toHaveAttribute("aria-current", "page");
  });

  it("daftar kosong dan gagal memuat", async () => {
    server.use(http.get(`${API}/admin/perangkat`, () => HttpResponse.json({ items: [] })));
    const { container } = renderRute("/perangkat");
    expect(await screen.findByText(/Belum ada perangkat/)).toBeInTheDocument();
    expect(container.querySelector('[data-ilustrasi="perangkat_terhubung"]')).not.toBeNull();

    server.use(http.get(`${API}/admin/perangkat`, () => problem(500, { title: "Terjadi kesalahan pada server" })));
    renderRute("/perangkat");
    expect(await screen.findByRole("alert")).toHaveTextContent("Terjadi kesalahan pada server");
  });

  it("menambah perangkat lalu menampilkan kunci sekali", async () => {
    let dikirim: unknown;
    server.use(
      http.post(`${API}/admin/perangkat`, async ({ request }) => {
        dikirim = await request.json();
        return HttpResponse.json({ perangkat: { ...SIMULATOR, nama: "Monitor ICU-5" }, kunci: KUNCI }, { status: 201 });
      }),
    );
    const { user } = await bukaPerangkat();
    const salin = vi.spyOn(navigator.clipboard, "writeText");
    await user.click(screen.getByRole("button", { name: "Tambah perangkat" }));
    const dialog = screen.getByRole("dialog", { name: "Tambah perangkat" });
    await user.type(within(dialog).getByLabelText("Nama"), "Monitor ICU-5");
    await user.selectOptions(within(dialog).getByLabelText("Jenis"), "esp32");
    await user.type(within(dialog).getByLabelText("Nomor bed"), "icu-5");
    await user.click(within(dialog).getByRole("button", { name: "Tambah perangkat" }));

    const kunci = await screen.findByRole("dialog", { name: "Kunci perangkat" });
    expect(kunci).toHaveTextContent(KUNCI);
    expect(kunci).toHaveTextContent(`python -m simulator --kunci ${KUNCI} --skenario memburuk`);
    expect(dikirim).toEqual({ nama: "Monitor ICU-5", jenis: "esp32", nomor_bed: "icu-5" });
    await user.click(within(kunci).getByRole("button", { name: /Salin/ }));
    expect(salin).toHaveBeenCalledWith(KUNCI);
    expect(within(kunci).getByRole("button", { name: /Tersalin/ })).toBeInTheDocument();
    await user.click(within(kunci).getByRole("button", { name: "Sudah saya catat" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("perangkat tanpa bed dikirim null, validasi klien, dan pesan server", async () => {
    let dikirim: unknown;
    server.use(
      http.post(`${API}/admin/perangkat`, async ({ request }) => {
        dikirim = await request.json();
        return problem(409, { detail: "Bed ICU-1 sudah dipasangi perangkat aktif lain." });
      }),
    );
    const { user } = await bukaPerangkat();
    await user.click(screen.getByRole("button", { name: "Tambah perangkat" }));
    const dialog = screen.getByRole("dialog", { name: "Tambah perangkat" });
    await user.click(within(dialog).getByRole("button", { name: "Tambah perangkat" }));
    expect(within(dialog).getByText("Nama wajib diisi.")).toBeInTheDocument();
    await user.type(within(dialog).getByLabelText("Nama"), "Alat");
    await user.type(within(dialog).getByLabelText("Nomor bed"), "ICU 1!");
    await user.click(within(dialog).getByRole("button", { name: "Tambah perangkat" }));
    expect(within(dialog).getByText(/hanya boleh berisi huruf/)).toBeInTheDocument();
    await user.clear(within(dialog).getByLabelText("Nomor bed"));
    await user.click(within(dialog).getByRole("button", { name: "Tambah perangkat" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("sudah dipasangi perangkat aktif lain");
    expect(dikirim).toEqual({ nama: "Alat", jenis: "simulator", nomor_bed: null });
  });

  it("mengubah hanya mengirim field yang berubah, termasuk melepas bed", async () => {
    const dikirim: unknown[] = [];
    server.use(
      http.patch(`${API}/admin/perangkat/:id`, async ({ request }) => {
        dikirim.push(await request.json());
        return HttpResponse.json({ perangkat: SIMULATOR, kunci: null });
      }),
    );
    const { user } = await bukaPerangkat();
    await user.click(within(baris("Simulator ICU-1")).getByRole("button", { name: "Ubah" }));
    let dialog = screen.getByRole("dialog", { name: "Ubah perangkat" });
    await user.clear(within(dialog).getByLabelText("Nomor bed"));
    await user.type(within(dialog).getByLabelText("Nomor bed"), "icu-3");
    await user.click(within(dialog).getByRole("button", { name: "Simpan perubahan" }));
    expect(await screen.findByText("Data Simulator ICU-1 diperbarui.")).toBeInTheDocument();

    await user.click(within(baris("ESP32 ICU-2")).getByRole("button", { name: "Ubah" }));
    dialog = screen.getByRole("dialog", { name: "Ubah perangkat" });
    await user.clear(within(dialog).getByLabelText("Nomor bed"));
    await user.selectOptions(within(dialog).getByLabelText("Jenis"), "lainnya");
    const nama = within(dialog).getByLabelText("Nama");
    await user.clear(nama);
    await user.type(nama, "ESP32 lama");
    await user.click(within(dialog).getByRole("button", { name: "Simpan perubahan" }));
    await waitFor(() => expect(dikirim).toHaveLength(2));
    expect(dikirim).toEqual([{ nomor_bed: "ICU-3" }, { nama: "ESP32 lama", jenis: "lainnya", nomor_bed: null }]);
  });

  it("menyimpan tanpa perubahan cukup menutup dialog", async () => {
    const patch = vi.fn();
    server.use(http.patch(`${API}/admin/perangkat/:id`, patch));
    const { user } = await bukaPerangkat();
    await user.click(within(baris("Cadangan")).getByRole("button", { name: "Ubah" }));
    await user.click(screen.getByRole("button", { name: "Simpan perubahan" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(patch).not.toHaveBeenCalled();
  });

  it("menonaktifkan, mengaktifkan, dan menampilkan penolakan server", async () => {
    const dikirim: unknown[] = [];
    server.use(
      http.patch(`${API}/admin/perangkat/:id`, async ({ request }) => {
        dikirim.push(await request.json());
        return HttpResponse.json({ perangkat: ESP32, kunci: null });
      }),
    );
    const { user } = await bukaPerangkat();
    await user.click(within(baris("ESP32 ICU-2")).getByRole("button", { name: "Nonaktifkan" }));
    await user.click(screen.getByRole("button", { name: "Nonaktifkan ESP32 ICU-2" }));
    expect(await screen.findByText("Perangkat ESP32 ICU-2 dinonaktifkan.")).toBeInTheDocument();
    await user.click(within(baris("Cadangan")).getByRole("button", { name: "Aktifkan" }));
    await user.click(screen.getByRole("button", { name: "Aktifkan Cadangan" }));
    expect(await screen.findByText("Perangkat Cadangan diaktifkan kembali.")).toBeInTheDocument();
    expect(dikirim).toEqual([{ is_active: false }, { is_active: true }]);

    server.use(
      http.patch(`${API}/admin/perangkat/:id`, () => problem(409, { detail: "Bed ICU-1 sudah dipasangi perangkat." })),
    );
    await user.click(within(baris("Cadangan")).getByRole("button", { name: "Aktifkan" }));
    await user.click(screen.getByRole("button", { name: "Aktifkan Cadangan" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("sudah dipasangi perangkat");
  });

  it("membuat ulang kunci lalu menampilkan kunci baru", async () => {
    let dikirim: unknown;
    server.use(
      http.patch(`${API}/admin/perangkat/:id`, async ({ request }) => {
        dikirim = await request.json();
        return HttpResponse.json({ perangkat: SIMULATOR, kunci: KUNCI });
      }),
    );
    const { user } = await bukaPerangkat();
    await user.click(within(baris("Simulator ICU-1")).getByRole("button", { name: "Buat ulang kunci" }));
    await user.click(screen.getByRole("button", { name: "Buat ulang kunci Simulator ICU-1" }));
    expect(await screen.findByRole("dialog", { name: "Kunci perangkat" })).toHaveTextContent(KUNCI);
    expect(dikirim).toEqual({ buat_ulang_kunci: true });
  });

  it("buat ulang kunci gagal dan bisa dibatalkan", async () => {
    server.use(http.patch(`${API}/admin/perangkat/:id`, () => problem(404, { detail: "Perangkat tidak ditemukan." })));
    const { user } = await bukaPerangkat();
    await user.click(within(baris("Simulator ICU-1")).getByRole("button", { name: "Buat ulang kunci" }));
    await user.click(screen.getByRole("button", { name: "Buat ulang kunci Simulator ICU-1" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Perangkat tidak ditemukan.");
    await user.click(screen.getByRole("button", { name: "Batal" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    await user.click(within(baris("ESP32 ICU-2")).getByRole("button", { name: "Nonaktifkan" }));
    await user.click(screen.getByRole("button", { name: "Batal" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});
