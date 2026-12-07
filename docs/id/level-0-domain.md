# Level 0 — Domain, Route 53, dan sertifikat ACM

> 🇬🇧 English version: [../en/level-0-domain.md](../en/level-0-domain.md)

**Prasyarat:** akun AWS kelompok dengan IAM user per anggota, region Jakarta aktif, AWS Budget terpasang, dan satu anggota yang bersedia membayar domain (biaya bisa dipatungan).

**Tujuan:** kelompok memiliki domain yang dikelola DNS-nya oleh Route 53, dengan sertifikat TLS publik (ACM) yang berstatus *Issued* untuk `<domain>` dan `*.<domain>`. Level ini tidak bernilai poin, tetapi Level 2 dan 4 bergantung padanya. **Kerjakan di pekan pertama**: perubahan nameserver dan validasi sertifikat bisa memakan waktu berjam-jam.

```
   Registrar (tempat membeli domain)
        │  nameserver diganti ke 4 NS milik Route 53
        ▼
   Route 53 hosted zone  <domain>
        ├── CNAME validasi ACM   (dibuat otomatis, jangan dihapus)
        ├── app.<domain>   → ALB            (Level 4)
        └── api.<domain>   → API Gateway    (Level 2)

   ACM (ap-southeast-3): sertifikat  <domain>  dan  *.<domain>
```

---

## Langkah 1 — Pilih dan beli domain

1. Pilih nama yang pendek dan mudah dieja, huruf kecil dan tanda hubung saja. TLD murah seperti `.my.id` cukup untuk tugas ini.
2. Beli di registrar mana pun yang Anda percaya (cek harga **perpanjangan**, bukan hanya harga tahun pertama). Satu anggota membeli atas namanya; simpan akses akun registrar dengan MFA aktif.
3. Aktifkan *WHOIS privacy* bila tersedia gratis. Tolak tambahan yang tidak perlu (hosting, email, SSL berbayar, "website builder"): semuanya tidak dipakai.

> Domain adalah milik kelompok. Setelah nilai keluar, Anda boleh memperpanjang atau melepasnya.

## Langkah 2 — Buat hosted zone di Route 53

1. **Route 53 → Hosted zones → Create hosted zone**.
2. Domain name: `<domain>` (tanpa `www`, tanpa `https://`). Type: **Public hosted zone**.
3. Beri tag `project = ce-<kelompok>`. Create.
4. Buka hosted zone tersebut dan catat **empat nameserver** pada record bertipe **NS** (bentuknya `ns-123.awsdns-45.org`).

## Langkah 3 — Arahkan domain ke Route 53

Di panel registrar, cari pengaturan **nameserver / DNS** untuk domain Anda, ganti ke "custom nameserver", lalu isi keempat NS dari Langkah 2 (tanpa titik di akhir bila registrar menolaknya).

Periksa dari laptop:

```bash
dig NS <domain> +short            # macOS/Linux
nslookup -type=NS <domain>        # Windows
```

Hasilnya harus keempat nameserver Route 53. Propagasi biasanya beberapa menit sampai beberapa jam, kadang lebih lama. Tunggu, jangan mengutak-atik.

> ⚠️ **Jangan menghapus lalu membuat ulang hosted zone.** Setiap hosted zone baru mendapat set nameserver yang berbeda, sehingga domain Anda "putus" sampai nameserver di registrar diganti lagi.

## Langkah 4 — Minta sertifikat ACM

Pastikan region **Jakarta (`ap-southeast-3`)** terpilih. Sertifikat ACM terikat region, dan ALB serta API Gateway di tugas ini berada di Jakarta.

1. **Certificate Manager → Request → Request a public certificate**.
2. Domain names: `<domain>` dan `*.<domain>`. Validation method: **DNS validation**.
3. Setelah dibuat, buka sertifikat → **Create records in Route 53** pada bagian *Domains* → Create records.
4. Tunggu sampai status berubah menjadi **Issued** (biasanya beberapa menit setelah NS aktif).

**Jangan menghapus** record CNAME validasi di Route 53. ACM memakainya untuk memperbarui sertifikat otomatis. Bila record itu hilang, sertifikat akan gagal diperbarui dan HTTPS Anda mati beberapa bulan kemudian.

## Langkah 5 — Uji DNS dengan record sementara

1. Di hosted zone, **Create record** → nama `uji`, tipe **TXT**, nilai `"halo dari <kelompok>"`, TTL 60.
2. Dari laptop: `dig TXT uji.<domain> +short` harus menampilkan nilainya.
3. Hapus record `uji` setelah berhasil.

---

## Bukti (untuk laporan)

- [ ] Hosted zone beserta record NS dan SOA-nya
- [ ] Pengaturan nameserver di registrar (samarkan bagian login dan data pribadi)
- [ ] Output `dig NS` / `nslookup` yang menunjukkan nameserver Route 53
- [ ] Sertifikat ACM berstatus **Issued** untuk `<domain>` dan `*.<domain>`
- [ ] Hasil uji record TXT sementara

## Pertanyaan

1. Apa beda *registrar* dan *DNS hosting*? Dalam tugas ini, siapa yang menjalankan masing-masing?
2. Mengapa menghapus lalu membuat ulang hosted zone memutus domain Anda?
3. ACM memakai record CNAME untuk validasi DNS. Apa yang dibuktikan record itu, dan apa akibatnya jika dihapus?
4. Mengapa `app.<domain>` mengarah ke ALB dengan record *alias* dan bukan CNAME? (Petunjuk: pikirkan *zone apex* dan biaya kueri.)

➡️ Berikutnya: [Level 1 — DynamoDB + Lambda + API Gateway](level-1-dynamodb-lambda-apigw.md). Level 2 memakai domain ini untuk `api.<domain>`.
