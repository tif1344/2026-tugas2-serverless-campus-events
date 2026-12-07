# Level 5 — Observability dan laporan arsitektur

> 🇬🇧 English version: [../en/level-5-observability.md](../en/level-5-observability.md)

**Prasyarat:** Level 4 sudah berjalan: `https://app.<domain>` melayani frontend lewat ALB, dan Level 1–3 bekerja di atasnya.

**Tujuan:** sistem Anda **memberi tahu Anda sendiri** ketika ada yang salah, dan Anda bisa menjawab "apa yang terjadi?" dari data, bukan dari tebakan. Level ini ditutup dengan laporan arsitektur: keputusan desain, biaya, dan evaluasi Well-Architected.

```
   Lambda x5, API Gateway, ALB, DynamoDB, SQS
        │ log JSON                │ metrik bawaan
        ▼                         ▼
   CloudWatch Logs ──metric filter──▶ CloudWatch Metrics ──▶ Dashboard
        │                                   │
        └─ Logs Insights (query)            └─ Alarm ──▶ SNS ce-<kelompok>-alarms ──▶ email
```

Level 1–4 sudah menghasilkan log. Di sini Anda **memakainya**.

---

## Langkah 1 — Topik SNS untuk alarm

**SNS → Create topic** (Standard): `ce-<kelompok>-alarms`. Buat langganan Email untuk setiap anggota dan **konfirmasi** (lihat Level 3). Topik ini terpisah dari `…-notifications` agar peringatan teknis tidak tercampur dengan email peserta.

## Langkah 2 — Metric filter dari log

Log Anda berformat JSON, sehingga satu baris log bisa diubah menjadi metrik. Buka **CloudWatch → Log groups → `/aws/lambda/ce-<kelompok>-register` → Metric filters → Create metric filter**:

- Filter pattern: `{ $.message = "registration_rejected_quota" }` (uji dulu lewat *Test pattern* dengan log nyata)
- Filter name: `quota-rejections`
- Metric namespace: `CampusEvent`; Metric name: `RegistrationRejectedQuota`; Metric value: `1`; Unit: Count.

Inilah alasan mengapa kode aplikasi menulis `registration_rejected_quota` sebagai `message` tetap, bukan kalimat bebas. Buat satu metric filter lain dari log group `notifier` untuk `{ $.level = "ERROR" }` dengan nama metrik `NotifierErrors`.

## Langkah 3 — Alarm (minimal empat)

**CloudWatch → Alarms → Create alarm**. Untuk semuanya: *Notification → In alarm →* topik `ce-<kelompok>-alarms`. Pada *Additional configuration → Missing data treatment*, pilih **Treat missing data as good (not breaching)** untuk metrik yang jarang muncul.

| Alarm | Metrik | Kondisi |
|---|---|---|
| `ce-<kelompok>-dlq-not-empty` **(wajib)** | SQS → `ApproximateNumberOfMessagesVisible`, antrean DLQ | Maximum ≥ 1, period 1 menit |
| `ce-<kelompok>-quota-rejections` **(wajib)** | `CampusEvent` → `RegistrationRejectedQuota` | Sum ≥ 5 dalam 1 menit |
| `ce-<kelompok>-register-errors` | Lambda → `Errors`, fungsi `register` | Sum ≥ 1 dalam 1 menit |
| `ce-<kelompok>-api-5xx` | ApiGateway → `5xx` (dimensi `ApiId`) | Sum ≥ 1 dalam 1 menit |
| `ce-<kelompok>-alb-healthy-hosts` | ApplicationELB → `HealthyHostCount` (dimensi `TargetGroup` dan `LoadBalancer`) | Minimum < 2 selama 1 dari 1 periode (1 menit) |

Buat setidaknya empat, termasuk dua yang bertanda **wajib**. Semua alarm diberi tag `project = ce-<kelompok>`.

## Langkah 4 — Dashboard

**CloudWatch → Dashboards → Create dashboard** `ce-<kelompok>-dashboard`. Tambahkan widget *Line* atau *Number* untuk **setidaknya satu metrik dari tiap kelompok berikut**:

- **Lambda:** `Invocations`, `Errors`, dan `Duration` (statistik p95) untuk `register`.
- **API Gateway:** `Count`, `4xx`, `5xx`, `Latency`.
- **ALB:** `RequestCount`, `HealthyHostCount`, `TargetResponseTime`.
- **DynamoDB:** `ConsumedReadCapacityUnits`, `ConsumedWriteCapacityUnits`, `ThrottledRequests`.
- **SQS:** `ApproximateAgeOfOldestMessage` antrean utama, dan `ApproximateNumberOfMessagesVisible` DLQ.
- Satu widget **Alarm status** yang memuat semua alarm Anda.

Susun agar sekali pandang menjawab: *apakah sistem sehat sekarang?* Simpan dashboard.

## Langkah 5 — Tiga query Logs Insights wajib

**CloudWatch → Logs Insights.** Pilih rentang waktu yang mencakup aktivitas Anda. Untuk query 1, pilih **semua** log group Lambda `ce-<kelompok>-*`; untuk query lain, pilih log group yang relevan.

1. **Galat terbanyak:**
   ```
   fields @timestamp, message
   | filter level = "ERROR"
   | stats count(*) as jumlah by message
   | sort jumlah desc
   ```
2. **Request paling lambat** (baris `REPORT` ditulis Lambda sendiri):
   ```
   filter @type = "REPORT"
   | fields @requestId, @duration, @billedDuration, @maxMemoryUsed
   | sort @duration desc
   | limit 10
   ```
3. **Pendaftar per kegiatan:**
   ```
   filter message = "registration_created"
   | stats count(*) as pendaftar by event_id
   | sort pendaftar desc
   ```

Tuliskan query ke-4 **buatan Anda sendiri**: mengikuti satu `request_id` dari awal sampai akhir lewat beberapa log group. Jelaskan apa yang dijawabnya.

## Langkah 6 — Insiden yang disengaja

Buatlah sistem Anda "bermasalah" **dengan sengaja**, dan perhatikan apakah Anda diberi tahu. Lakukan **minimal dua** skenario berikut dan simpan **catatan waktu** (jam mulai, jam email alarm tiba):

| Skenario | Cara memicu | Alarm yang diharapkan |
|---|---|---|
| A. Kuota habis | `race_test.py` dengan `--keep` (40 penolakan dalam hitungan detik; karena Level 3 aktif, **10 email konfirmasi** juga terkirim ke anggota kelompok) | `quota-rejections` |
| B. Email macet | Latihan DLQ Level 3 (`SIMULATE_FAILURE=true`) | `dlq-not-empty` |
| C. Server mati | Stop satu instance (latihan Level 4) | `alb-healthy-hosts` |
| D. Beban tinggi | Turunkan *route throttling* `GET /events` jadi rate 5/burst 5 lalu jalankan `loadtest.py`, atau naikkan ke beban tinggi untuk melihat latensi | `api-5xx` atau lonjakan 4xx (429) di dashboard |

Contoh beban (hanya ke endpoint Anda sendiri):

```bash
python3 scripts/loadtest.py https://api.<domain>/events -d 60 -c 30
```

Untuk **setiap** insiden yang Anda catat, tulis *postmortem* satu paragraf: **Deteksi** (alarm mana, berapa lama setelah kejadian), **Penyebab** (dibuktikan dari log atau metrik; sertakan query), **Pemulihan** (apa yang Anda lakukan), dan **Pencegahan** (apa yang akan Anda ubah).

Terakhir, tulis **runbook satu halaman**: "Jika alarm `dlq-not-empty` berbunyi, apa yang saya periksa, berurutan?" Anggap pembacanya rekan yang baru bergabung dan dibangunkan jam 3 pagi.

## Langkah 7 — Laporan arsitektur (3–4 halaman)

Gunakan bagian *Laporan arsitektur* pada [templat laporan](report-template.md). Isinya:

1. **ADR (Architecture Decision Record), satu halaman.** Pilih satu keputusan nyata dari sistem Anda, misalnya *HTTP API vs REST API*, *DynamoDB vs RDS*, atau *email sinkron vs SQS*. Tuliskan konteks, opsi yang dipertimbangkan, keputusan, dan **konsekuensi (termasuk yang buruk)**.
2. **Estimasi biaya bulanan** dengan [AWS Pricing Calculator](https://calculator.aws/) untuk tiga skala (misalnya 1.000, 100.000, dan 5.000.000 pendaftaran per bulan). Tulis asumsi Anda (jumlah request, ukuran item, rasio baca/tulis). Sertakan domain, hosted zone Route 53, dan ALB. Layanan mana yang paling mahal di tiap skala, dan mengapa?
3. **Evaluasi Well-Architected.** Untuk setiap dari enam pilar (Operational Excellence, Security, Reliability, Performance Efficiency, Cost Optimization, Sustainability): satu hal yang sistem Anda sudah lakukan dengan baik (dengan bukti) dan **satu perbaikan konkret** yang akan Anda lakukan jika ini sistem produksi.
4. **Padanan multicloud.** Lengkapi tabel di templat: untuk setiap layanan AWS yang Anda pakai, tulis padanannya di Google Cloud dan Azure, serta **satu perbedaan penting** (model harga, batas, semantik, atau cara kerja), bukan sekadar nama. Minimal 8 layanan.

---

## Bukti (untuk laporan)

- [ ] Dua metric filter beserta *test pattern*
- [ ] Minimal empat alarm (termasuk `dlq-not-empty` dan `quota-rejections`) dan topik SNS dengan langganan terkonfirmasi
- [ ] Dashboard `ce-<kelompok>-dashboard` yang mencakup Lambda, API Gateway, ALB, DynamoDB, dan SQS
- [ ] Hasil keempat query Logs Insights (tiga wajib + satu milik Anda)
- [ ] Minimal dua insiden: riwayat alarm (*History*), email alarm (samarkan alamat), dan bukti dari log
- [ ] Postmortem tiap insiden dan runbook satu halaman
- [ ] Laporan arsitektur: ADR, estimasi biaya (tangkapan layar atau ekspor kalkulator), evaluasi enam pilar, tabel multicloud

## Pertanyaan

1. Apa beda *log*, *metrik*, dan *alarm*? Mengapa Anda mengubah log menjadi metrik lewat metric filter, bukan mengecek log secara manual?
2. Alarm `dlq-not-empty` memakai statistik *Maximum* dan penanganan data hilang "not breaching". Apa yang terjadi bila Anda memilih *Treat missing data as missing*? Kapan alarm bisa "diam" padahal sistem rusak?
3. Dari insiden yang Anda catat: berapa lama antara kejadian dan email alarm tiba? Apa yang menentukan jeda itu (periode metrik, jumlah titik data, pengiriman email), dan bagaimana Anda mempersingkatnya tanpa membuat alarm terlalu berisik?
4. Pilih satu layanan paling mahal dari estimasi Anda pada skala terbesar. Apa yang akan Anda ubah pada desain untuk menurunkannya, dan apa harga dari perubahan itu pada pilar lain (keandalan, kinerja, atau keamanan)?

🎉 Selesai. Setelah nilai keluar, ikuti [cleanup](troubleshooting.md#cleanup) agar tidak ada biaya tersisa.
