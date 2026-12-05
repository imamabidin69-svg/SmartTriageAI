import { Navigate, useLocation } from "react-router";
import { useSaya } from "@/api/admin";
import { ProblemError, pesanError, TIPE } from "@/api/klien";
import { Alert } from "@/components/ui/alert";
import { Ilustrasi } from "@/components/ui/ilustrasi";
import { Memuat } from "@/components/ui/memuat";
import { LayoutAdmin } from "./LayoutAdmin";

export const PESAN_BUKAN_ADMIN =
  "Akun perawat dan dokter memakai aplikasi SmartTriage AI di Android. Web ini khusus admin.";

/** Hanya admin yang masuk boleh membuka halaman admin; selain itu diarahkan ke halaman login. */
export function PenjagaAdmin() {
  const saya = useSaya();
  const lokasi = useLocation();

  if (saya.isPending) return <Memuat teks="Memeriksa sesi..." />;
  if (saya.isError) {
    const terputus = saya.error instanceof ProblemError && saya.error.tipe === TIPE.TIDAK_TERHUBUNG;
    return (
      <div className="mx-auto max-w-md p-8">
        {terputus ? <Ilustrasi nama="koneksi_putus" lebar={180} className="mx-auto mb-4" /> : null}
        <Alert jenis="galat" judul="Sesi tidak dapat diperiksa">
          {pesanError(saya.error)}
        </Alert>
      </div>
    );
  }
  if (!saya.data) return <Navigate to="/login" replace state={{ dari: lokasi.pathname }} />;
  if (saya.data.peran !== "admin") return <Navigate to="/login" replace state={{ pesan: PESAN_BUKAN_ADMIN }} />;
  return <LayoutAdmin pengguna={saya.data} />;
}
