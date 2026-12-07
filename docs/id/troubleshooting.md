# Troubleshooting dan cleanup

> 🇬🇧 English version: [../en/troubleshooting.md](../en/troubleshooting.md)

Kebiasaan pertama saat ada masalah: **baca log dulu, tebak kemudian.** Hampir semua jawaban ada di CloudWatch Logs (`/aws/lambda/ce-<kelompok>-…`). Respons `{"message":"Internal Server Error"}` dari API Gateway berarti Lambda melempar galat; penyebabnya hanya ada di log.

## Umum

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| Resource tidak muncul di konsol | Region konsol bukan Jakarta | Pilih **Asia Pacific (Jakarta) `ap-southeast-3`** di kanan atas. Route 53 dan IAM bersifat global |
| `AccessDenied` / `not authorized to perform` saat memakai CLI di laptop | IAM user belum diberi izin, atau profil/region CLI salah | Periksa `aws sts get-caller-identity` dan `AWS_DEFAULT_REGION`; minta pemilik akun menambah izin |
| `uv: command not found` | uv belum terpasang atau terminal belum dibuka ulang | Pasang uv (lihat README), buka terminal baru |
| Tagihan tak terduga | ALB, hosted zone, atau log tanpa retensi dibiarkan | Cek **Billing → Cost Explorer**, pasang AWS Budget, ikuti [Cleanup](#cleanup) |

## Level 1

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| `Runtime.ImportModuleError: No module named 'lambdas'` | Struktur zip salah, atau handler salah | Folder `lambdas/` harus ada **di akar** zip (pakai `scripts/package.sh`); handler `lambdas.events.handler` |
| `Handler 'lambda_handler' missing on module 'lambda_function'` | Handler masih bawaan | *Code → Runtime settings → Edit* → isi handler sesuai panduan |
| Log: `KeyError: 'TABLE_NAME'` | Environment variable fungsi belum diisi | *Configuration → Environment variables* → isi `TABLE_NAME` (dan `GROUP_NAME`) sesuai panduan |
| `{"message":"Internal Server Error"}` | Lambda melempar galat | Buka log group fungsi, cari baris `ERROR`/traceback terbaru |
| Log: `AccessDeniedException … not authorized to perform: dynamodb:Query` | Policy role kurang action, atau `Resource` tidak memuat **ARN indeks** | Tambahkan action, dan pastikan ada ARN `…/table/ce-GROUP-table/index/GSI1` |
| Log: `ValidationException: The table does not have the specified index: GSI1` | Nama indeks salah, atau indeks masih *Creating* | Periksa nama (huruf besar `GSI1`) dan tunggu status *Active* |
| Log: `ResourceNotFoundException` | `TABLE_NAME` salah, atau tabel di region lain | Periksa environment variable dan region fungsi |
| `GET /events` mengembalikan `[]` padahal ada data | Tanggal seed sudah lewat (hanya kegiatan mendatang yang tampil), atau item yang Anda masukkan manual tidak memakai kunci dari `keys.py` | Cek item di *Explore items*; muat data lewat `seed.py` (ia memakai `keys.py`), bukan mengetik item sendiri |
| `{"message":"Not Found"}` | Rute tidak ada, atau stage salah | Periksa daftar rute; pastikan memanggil URL stage `$default` (tanpa awalan nama stage) |
| `{"message":"Forbidden"}` pada rute publik | Authorizer terlanjur dipasang di rute itu | Lepas authorizer dari `GET /events`, `GET /events/{id}`, `GET /status` |
| Browser: *blocked by CORS policy* | Origin halaman belum diizinkan | Setel CORS API: origin persis seperti di bilah alamat (termasuk port) |

## Level 2

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| `USER_PASSWORD_AUTH flow not enabled for this client` | Alur belum dicentang pada app client | *App client → Edit → Authentication flows* → `ALLOW_USER_PASSWORD_AUTH` |
| `Unauthorized` (401) padahal token baru | Issuer URL salah, audience bukan Client ID, atau token kedaluwarsa (±1 jam) | Issuer: `https://cognito-idp.ap-southeast-3.amazonaws.com/<USER_POOL_ID>` (tanpa `/` di akhir); audience = Client ID; ambil token baru |
| 401 hanya di rute baru | Authorizer belum dilampirkan ke rute itu | *Authorization → Attach authorizer to routes* |
| 403 dari Lambda untuk anggota `panitia` | Token dibuat sebelum pengguna masuk grup | Keluar lalu masuk lagi (token baru memuat `cognito:groups`) |
| 403 `Forbidden` dari API Gateway di rute berotorisasi | Header `Authorization` tidak terkirim | `curl -H "authorization: Bearer $TOKEN"`; di browser, pastikan CORS mengizinkan header `authorization` |
| Tes lokal lulus tetapi di AWS `TransactionCanceledException` terus | Kondisi transaksi salah (mis. atribut `quota` tidak ada pada kegiatan yang dibuat manual) | Lihat `CancellationReasons` di log; periksa item kegiatan |
| `race_test.py`: `FAIL: oversold!` | Kuota dicek di Python, bukan di `ConditionExpression` | Pindahkan pengecekan ke dalam transaksi |
| `race_test.py`: banyak `500`/`ProvisionedThroughput…`/`AccessDenied` | IAM role `register` belum lengkap, atau tabel mode provisioned | Lihat log; ubah tabel ke on-demand |
| `curl https://api.<domain>` → `Could not resolve host` | Record DNS belum ada atau belum menyebar | Periksa record `api` (tipe A alias) dan `dig api.<domain>` |
| `api.<domain>` → `{"message":"Forbidden"}` atau `Not Found` | API mapping belum dibuat/stage salah | Custom domain → *API mappings* → API dan stage `$default` |
| Custom domain tidak bisa dibuat: sertifikat tidak muncul | Sertifikat ACM di region lain, atau belum *Issued* | Minta sertifikat di **Jakarta**; selesaikan validasi DNS (Level 0) |

## Level 3

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| Email tidak datang | Langganan SNS masih *Pending confirmation* | Klik tautan konfirmasi di email dari AWS (cek spam); lihat status di SNS → Subscriptions |
| Email tidak datang, langganan sudah *Confirmed* | Notifier gagal, atau trigger SQS nonaktif | Cek log notifier dan status trigger (*Enabled*); lihat apakah pesan menumpuk di antrean |
| Notifier: `AccessDenied … sqs:ReceiveMessage` | Role notifier kurang izin SQS | Pakai [`notifier-role-policy.json`](../../deploy/iam/notifier-role-policy.json) lengkap |
| `register` log: `queue_send_failed` + `AccessDenied` | Role `register` belum diberi `sqs:SendMessage` | Tambahkan statement `LEVEL3_SendRegistrationMessage` dan perbarui `QUEUE_URL` |
| Pesan terus muncul kembali walau notifier "berhasil" | *Report batch item failures* tidak aktif sementara handler mengembalikan daftar gagal, atau handler melempar galat | Aktifkan opsi itu di trigger; periksa log |
| Pembuatan trigger gagal: *visibility timeout must be ≥ function timeout* | Visibility timeout antrean lebih kecil dari timeout fungsi | Setel visibility timeout antrean ≥ timeout fungsi (60 detik vs 10 detik) |
| Satu pendaftaran menghasilkan dua email | Email yang sama berlangganan dua kali di topic SNS, atau ada dua trigger SQS pada notifier, atau `TABLE_NAME` notifier menunjuk tabel lain (penanda tidak ditemukan) | Periksa *Subscriptions* topic, daftar *Triggers* fungsi, dan environment variable `TABLE_NAME`; jalankan `pytest -m level3` untuk memastikan kode tidak berubah |
| Jadwal EventBridge tidak berjalan | Zona waktu salah, atau role scheduler tidak berhak memanggil fungsi | Periksa jam dan zona (Asia/Jakarta), dan *Schedule → Permissions*; lihat metrik `InvocationAttempts` |
| `reminder` log: `reminder_event_not_found` | Payload jadwal salah | Payload harus JSON valid: `{"event_id": "e-102"}` |
| Pesan langsung masuk DLQ | Notifier melempar galat di setiap percobaan | Periksa log, atau `SIMULATE_FAILURE` masih `true` |

## Level 4

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| Target `unhealthy` | `web-sg` tidak mengizinkan HTTP dari `alb-sg`; Nginx tidak berjalan; path health check salah | Periksa sumber aturan inbound `web-sg` = `alb-sg`; di instance: `curl -i localhost/healthz`; path harus `/healthz` |
| `curl localhost/healthz` gagal: *connection refused* | `user-data` gagal atau belum selesai | `sudo tail -n 50 /var/log/cloud-init-output.log`; `sudo nginx -t` |
| `user-data` tidak berjalan setelah diedit | User data hanya berjalan **sekali** saat boot pertama | Jalankan perintah manual lewat SSM, atau luncurkan instance baru dengan user data yang benar |
| `git clone` gagal di log boot | `REPO_URL` salah atau repo privat | Pakai repo publik; periksa URL |
| Instance tidak muncul di Session Manager | Role instance profile tidak terpasang, atau agen SSM belum aktif | Pasang `ce-<kelompok>-web-role` (Actions → Security → Modify IAM role); tunggu beberapa menit; pastikan instance punya IP publik |
| ALB: **502 Bad Gateway** | Server menutup koneksi atau Nginx mati | Cek Nginx di server; log akses ALB |
| ALB: **503 Service Unavailable** | Tidak ada target sehat | Perbaiki health check (lihat atas) |
| ALB: **504 Gateway Timeout** | `web-sg` memblokir, atau server tidak merespons | Periksa SG dan Nginx |
| Sertifikat tidak muncul di pilihan listener HTTPS | Sertifikat ACM di region lain atau belum *Issued* | Minta sertifikat di **Jakarta** dan selesaikan validasi |
| `app.<domain>` → `Could not resolve host` | Record alias belum ada, salah hosted zone, atau DNS belum menyebar | Periksa record `app` (A alias → ALB) dan `dig app.<domain>` |
| Halaman terbuka tetapi daftar kegiatan kosong, konsol browser: *Mixed Content* | `API_BASE` memakai `http://` | Pakai `https://api.<domain>` di `config.js` (ubah di user data, lalu luncurkan ulang instance) |
| Halaman terbuka tetapi konsol: *CORS* | Origin `https://app.<domain>` belum diizinkan di API | Perbarui CORS API Gateway |
| Footer kosong (tidak ada "Dilayani oleh") | `/healthz` tidak mengirim header `X-Served-By`, atau listener rule mencegat `/healthz` | Periksa `ce.conf` aktif di server (`sudo nginx -T \| grep Served`) |
| Footer selalu menampilkan satu server | Satu target tidak sehat, atau browser memakai satu koneksi | Cek target group; coba loop `curl` |

## Level 5

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| Metric filter tidak menghasilkan data | Pola tidak cocok dengan baris log | Pakai *Test pattern* dengan log nyata; JSON: `{ $.message = "registration_rejected_quota" }` |
| Alarm `INSUFFICIENT_DATA` | Metrik jarang muncul | Set *Missing data treatment* ke *not breaching* |
| Email alarm tidak datang | Langganan SNS alarm belum dikonfirmasi, atau alarm tidak memakai topik itu | Konfirmasi langganan; periksa *Actions* pada alarm |
| Logs Insights: tidak ada hasil | Rentang waktu atau log group salah | Perlebar rentang waktu; pilih log group yang benar |
| Metrik ALB atau API Gateway tidak ada | Dimensi salah, atau belum ada trafik | Pilih metrik lewat *Browse* dan generate trafik |
| `loadtest.py` hampir semuanya 429 | Throttling stage terlalu rendah | Kembalikan throttling ke nilai Level 2 setelah latihan |
| Biaya CloudWatch naik | Log tanpa retensi, atau dashboard/alarm kustom berlebihan | Setel retensi 1 week; hapus yang tidak dipakai |

---

## Cleanup

Lakukan setelah **nilai keluar**. ALB, kedua EC2, dan hosted zone ditagih terus selama ada. **Langkah 3–5 (ALB, EC2, VPC) boleh dan sebaiknya dilakukan segera setelah jendela penilaian Level 4 berakhir**, tanpa menunggu nilai keluar; sisanya hampir gratis. Urutannya penting, karena banyak resource saling bergantung: yang masih dipakai tidak bisa dihapus.

1. **EventBridge Scheduler**: hapus jadwal yang masih ada.
2. **Route 53**: hapus record `app` dan `api` (dan record uji).
3. **Load balancer**: hapus **ALB** (listener ikut terhapus), lalu **target group**.
4. **EC2**: *Terminate* kedua instance.
5. **VPC**: hapus security group `web-sg` lalu `alb-sg`; detach dan hapus internet gateway; hapus subnet, route table, lalu **VPC**.
6. **API Gateway**: hapus **API mapping** dan **custom domain name**, lalu hapus API.
7. **Lambda**: hapus **trigger SQS** di notifier, lalu semua fungsi `ce-<kelompok>-*`.
8. **SQS**: hapus antrean utama dan DLQ. **SNS**: hapus topic `notifications` dan `alarms` (langganan ikut terhapus).
9. **Cognito**: hapus user pool.
10. **DynamoDB**: hapus tabel `ce-<kelompok>-table`.
11. **CloudWatch**: hapus dashboard, alarm, dan **log group** `/aws/lambda/ce-<kelompok>-*`. Metric filter ikut terhapus bersama log group.
12. **ACM**: hapus sertifikat (hanya bisa setelah tidak dipakai ALB/API custom domain). Lalu hapus record CNAME validasi di hosted zone.
13. **Route 53**: hapus semua record kecuali NS dan SOA, lalu hapus **hosted zone**.
14. **IAM**: hapus role `ce-<kelompok>-*` (termasuk instance profile dan role scheduler).
15. Periksa **Billing** dalam 1–2 hari berikutnya untuk memastikan tidak ada biaya baru. Domain milik Anda: perpanjang atau biarkan kedaluwarsa di registrar.

Gunakan **Resource Groups & Tag Editor** dengan tag `project = ce-<kelompok>` untuk mencari sisa resource yang terlewat.
