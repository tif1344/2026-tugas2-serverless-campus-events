# Rubrik penilaian

> 🇬🇧 English version: [../en/rubric.md](../en/rubric.md)

Level dinilai secara berurutan. Sebuah level hanya dihitung jika level sebelumnya berjalan sepenuhnya. Nilai akhir maksimal **100**. Level 0 (domain) tidak bernilai sendiri, tetapi menjadi syarat poin domain di Level 2 dan 4.

## Level 1 — DynamoDB + Lambda + API Gateway (maks 30)

| Kriteria | Poin | Nilai penuh jika |
|---|---|---|
| Desain tabel | 8 | Tabel access pattern terisi benar untuk keenam pola dari `keys.py` (operasi `Query`/`GetItem`, bukan `Scan`; PK, SK, indeks) dan penjelasan desain kuncinya tepat; tabel dibuat sesuai kontrak (PK/SK, satu GSI bernama `GSI1`, on-demand); item contoh tersimpan lewat `seed.py` |
| Lambda + IAM | 9 | Fungsi `events` ter-deploy dari `scripts/package.sh` (handler dan environment variable benar), dan `uv run pytest -m level1` lulus di laptop; **satu IAM role per fungsi**, izin DynamoDB hanya `GetItem`/`Query`/`PutItem` sesuai kebutuhan fungsi itu, `Resource` berupa ARN tabel/indeks (bukan `*`) |
| API Gateway | 6 | HTTP API dengan rute `GET /events`, `GET /events/{id}`, `POST /events`, `GET /status`; integrasi ke Lambda yang benar; kode status yang tepat (200/201/400/404) |
| Log + status | 3 | Log JSON terstruktur berisi `request_id` dan tingkat log, tanpa data pribadi atau token; retensi log 7 hari; `/status` menunjukkan Level 1 dan nama kelompok |
| Laporan & pertanyaan | 4 | Diagram benar, bukti lengkap, jawaban menunjukkan pemahaman |

## Level 2 — Cognito + pendaftaran aman (+20, maks 50)

| Kriteria | Poin | Nilai penuh jika |
|---|---|---|
| Cognito & authorizer | 6 | User pool dengan grup `panitia` dan `peserta`; app client tanpa secret; JWT authorizer terpasang; `POST /events` hanya berhasil untuk `panitia` (peserta mendapat 403, tanpa token mendapat 401); CORS hanya mengizinkan `https://app.<domain>` untuk rute berotorisasi |
| Conditional write | 7 | fungsi `register` ter-deploy; laporan menuliskan kedua kondisi transaksi (`ConditionExpression`/`TransactWriteItems`) dan menjelaskan dengan benar mengapa kuota tidak bisa terlampaui; `scripts/race_test.py` (50 request paralel, kuota 10) menghasilkan **tepat 10** sukses; respons 409 membedakan "kuota penuh" dan "sudah terdaftar" |
| Domain API | 4 | `https://api.<domain>` berfungsi dengan sertifikat ACM yang valid, custom domain dan API mapping benar, record Route 53 mengarah ke API Gateway; frontend memanggil API lewat domain ini |
| Laporan & pertanyaan | 3 | Diagram diperbarui, bukti, jawaban |

## Level 3 — SQS + SNS + EventBridge (+20, maks 70)

| Kriteria | Poin | Nilai penuh jika |
|---|---|---|
| SQS + DLQ | 6 | Antrean utama dan DLQ dengan `maxReceiveCount` 3; Lambda `register` mengirim pesan setelah item tersimpan; pendaftaran tetap berhasil (201) bila pengiriman ke antrean gagal, dan kegagalan itu tercatat di log |
| Notifier idempoten + SNS | 7 | Lambda notifier terpicu oleh SQS, memakai `ReportBatchItemFailures`, tidak mengirim email ganda untuk pesan yang sama (terbukti lewat tes, dan Anda menjelaskan cara kerja penanda idempotensinya), dan mengirim email konfirmasi lewat SNS; role hanya berizin yang dibutuhkan |
| EventBridge Scheduler | 3 | Jadwal sekali jalan memicu Lambda reminder; email pengingat tiba; role scheduler berizin terbatas |
| Drill DLQ/redrive | 2 | Notifier sengaja dibuat gagal, pesan terbukti masuk DLQ setelah 3 percobaan, lalu di-*redrive* ke antrean utama dan berhasil diproses |
| Laporan & pertanyaan | 2 | Diagram diperbarui, bukti, jawaban |

## Level 4 — ALB + domain frontend (+15, maks 85)

| Kriteria | Poin | Nilai penuh jika |
|---|---|---|
| Jaringan + security group | 4 | VPC sendiri dengan 2 subnet publik di 2 AZ dan IGW; `alb-sg` menerima 80/443 dari mana saja; `web-sg` menerima HTTP **hanya dari `alb-sg`**; tidak ada port 22 terbuka ke `0.0.0.0/0`; tidak ada NAT Gateway |
| ALB + health check | 4 | ALB dengan target group berisi 2 instance di 2 AZ, health check `/healthz` hijau, path rule/fixed-response berfungsi |
| Domain + HTTPS | 4 | `https://app.<domain>/` memakai sertifikat ACM yang valid lewat alias Route 53; HTTP 80 di-*redirect* ke HTTPS; frontend memuat tanpa *mixed content* dan memanggil `api.<domain>` |
| Uji failover | 2 | Satu instance dihentikan saat situs diakses; situs tetap melayani; status target berubah *unhealthy* lalu pulih; terbukti di screenshot |
| Laporan & pertanyaan | 1 | Diagram diperbarui, bukti, jawaban |

## Level 5 — Observability + arsitektur (+15, maks 100)

| Kriteria | Poin | Nilai penuh jika |
|---|---|---|
| Dashboard + alarm | 5 | Dashboard `ce-<kelompok>-dashboard` memuat metrik Lambda, API Gateway, ALB, DynamoDB, dan SQS; ≥4 alarm menuju SNS email, **termasuk alarm DLQ > 0** dan alarm berbasis metric filter dari log; email alarm terbukti tiba |
| Logs Insights + uji beban | 3 | Tiga query Logs Insights wajib berfungsi; `scripts/loadtest.py` memicu alarm secara sengaja dan penyebabnya dianalisis dari log |
| Laporan arsitektur | 7 | ADR satu halaman dengan pertimbangan dan alternatif; estimasi biaya bulanan untuk tiga skala trafik dari AWS Pricing Calculator (termasuk domain, hosted zone, ALB); refleksi enam pilar Well-Architected dengan satu perbaikan konkret per pilar; tabel padanan multicloud ≥8 layanan dengan satu perbedaan penting per baris |

## Bonus (maks +10, nilai akhir tetap maksimal 100)

| Tugas | Poin |
|---|---|
| Auto Scaling Group menggantikan dua EC2 manual, dengan bukti scale-out/scale-in dan ALB sebagai target | +4 |
| AWS X-Ray tracing aktif dari API Gateway sampai DynamoDB, dengan screenshot service map | +3 |
| AWS WAF pada API Gateway atau ALB dengan satu aturan bawaan dan satu rate-based rule, dengan bukti permintaan diblokir | +3 |
| EventBridge custom bus dan rule untuk event `RegistrationCreated` yang memicu notifier | +3 |
| DynamoDB TTL atau PITR, dengan latihan restore atau bukti item kedaluwarsa terhapus | +2 |
| Cognito dengan custom domain di bawah `<domain>` (misalnya `auth.<domain>`) | +2 |

## Pengurangan nilai

| Masalah | Poin |
|---|---|
| AWS access key ditemukan di server, di kode, di file konfigurasi, atau terlihat di laporan | −10 |
| SSH (22) terbuka untuk `0.0.0.0/0` | −5 |
| Nama resource tidak memuat nama kelompok | −5 |
| Anggota kelompok berbagi login root account, bukan memakai IAM user masing-masing | −5 |
| Password, token JWT, atau secret terlihat di laporan | −5 |
| `Action: *` atau `Resource: *` pada policy IAM fungsi Lambda (kecuali yang memang wajib) | −5 |
| Token atau data pribadi (email lengkap, password) tercetak di log | −5 |
| `Scan` dipakai pada jalur utama (daftar kegiatan atau pendaftaran) | −3 |
| Antrean SQS tanpa DLQ | −3 |
| HTTP tanpa *redirect* ke HTTPS, atau sertifikat tidak valid | −3 |
| Memakai URL bawaan AWS, bukan domain milik kelompok, pada Level 2 dan 4 | poin domain level tersebut 0 |
| Terlambat mengumpulkan | sesuai kebijakan mata kuliah |
| ARN, ID resource, atau isi laporan sama dengan kelompok lain | nilai 0 untuk kedua kelompok |
| Anggota tanpa kontribusi yang tercatat atau tidak mampu menjelaskan komponennya | nilai anggota tersebut dikurangi, sesuai pertimbangan dosen |
