# Level 3 — SQS, SNS, dan EventBridge: pekerjaan asinkron

> 🇬🇧 English version: [../en/level-3-sqs-sns-eventbridge.md](../en/level-3-sqs-sns-eventbridge.md)

**Prasyarat:** Level 2 sudah berjalan dan lulus `race_test.py`.

**Tujuan:** pendaftaran yang berhasil memicu email konfirmasi **tanpa membuat peserta menunggu**, dan kegagalan mengirim email **tidak membatalkan pendaftaran**. Sehari sebelum acara, EventBridge Scheduler memicu pengingat.

```
   Peserta ──▶ API ──▶ Lambda register ──▶ DynamoDB      (kursi sudah dipesan: 201 dikirim ke peserta)
                            │ send_message
                            ▼
                      SQS registrations ──trigger──▶ Lambda notifier ──▶ SNS notifications ──▶ email
                            │ gagal 3x                      │
                            ▼                               └─ penanda idempotensi di DynamoDB
                        SQS DLQ  (alarm di Level 5)

   EventBridge Scheduler ── H-1, sekali jalan ──▶ Lambda reminder ──▶ SNS notifications ──▶ email
```

Mengapa antrean? Bayangkan SNS atau jaringan lambat selama 5 detik pada saat 500 orang mendaftar. Tanpa antrean, semua orang menunggu, atau gagal. Dengan antrean, pendaftaran tetap cepat dan email menyusul.

---

## Langkah 1 — Baca kode dan jalankan tes

Kode sudah disediakan. Bacalah:

1. [`keys.py`](../../app/lambdas/keys.py): `event_registrations_query` dan `notification_marker_key`.
2. [`register.py`](../../app/lambdas/register.py): `send_registration_message` (tidak menggagalkan pendaftaran bila pengiriman gagal; ia hanya aktif bila `QUEUE_URL` diisi).
3. [`notifier.py`](../../app/lambdas/notifier.py): `process` dengan **idempotensi** (penanda di DynamoDB).
4. [`reminder.py`](../../app/lambdas/reminder.py): handler, termasuk membaca semua halaman hasil `Query`.

```bash
cd app && uv run pytest        # seluruh tes harus lulus, termasuk -m level3
```

Bacalah tes `test_same_message_twice_sends_one_email` dan `test_failed_publish_can_be_retried_and_then_sends`. Keduanya menggambarkan dua kegagalan yang berlawanan: email ganda dan email hilang. Anda harus bisa menjelaskan bagaimana penanda idempotensi pada `notifier.py` mencegah yang pertama tanpa menyebabkan yang kedua.

## Langkah 2 — Antrean SQS dan DLQ

**SQS → Create queue** (Standard), **dua kali, DLQ lebih dulu**:

1. `ce-<kelompok>-registrations-dlq`: pengaturan bawaan.
2. `ce-<kelompok>-registrations`: **Visibility timeout 60 detik** (harus ≥ timeout fungsi notifier). **Dead-letter queue → Enabled**, pilih DLQ di atas, **Maximum receives = 3**. Tag `project = ce-<kelompok>`.

Catat **URL** antrean utama.

## Langkah 3 — SNS topic dan langganan email

**SNS → Topics → Create topic** → Type **Standard** → nama `ce-<kelompok>-notifications`. Lalu **Create subscription** untuk setiap anggota kelompok: Protocol **Email**, Endpoint alamat email masing-masing.

Setiap pemilik email harus **mengklik tautan "Confirm subscription"** di email dari AWS (cek folder spam). Sebelum dikonfirmasi, statusnya *Pending confirmation* dan **tidak ada email yang akan dikirim**. Ini sumber kebingungan nomor satu di level ini.

> SNS mengirim ke *semua* pelanggan topik, bukan ke satu peserta tertentu. Untuk tugas ini, anggota kelompok berperan sebagai "peserta". Sistem produksi yang mengirim email ke ribuan peserta memakai layanan email (misalnya Amazon SES), bukan SNS. Jelaskan ini di jawaban Pertanyaan 4.

## Langkah 4 — Fungsi `notifier` dan `reminder`

Buat dua role (`AWSLambdaBasicExecutionRole` + inline policy dari [`deploy/iam/`](../../deploy/iam)), ganti `ACCOUNT_ID` dan `GROUP`:

| Fungsi | Role | Handler | Environment | Catatan |
|---|---|---|---|---|
| `ce-<kelompok>-notifier` | `…-notifier-role` ← `notifier-role-policy.json` | `lambdas.notifier.handler` | `TABLE_NAME`, `TOPIC_ARN` (ARN topik SNS), `GROUP_NAME` | timeout **10 detik** |
| `ce-<kelompok>-reminder` | `…-reminder-role` ← `reminder-role-policy.json` | `lambdas.reminder.handler` | `TABLE_NAME`, `TOPIC_ARN`, `GROUP_NAME` | timeout 10 detik |

Upload `build/ce-lambdas.zip` terbaru (`bash scripts/package.sh`) ke **semua** fungsi, dan atur retensi log 1 week untuk dua fungsi baru.

**Trigger SQS untuk notifier:** fungsi `notifier` → **Add trigger → SQS** → pilih antrean `ce-<kelompok>-registrations`, *Batch size* **5**, dan **centang "Report batch item failures"**. Tanpa opsi ini, satu pesan gagal membuat seluruh *batch* diulang, sehingga pesan yang berhasil ikut terkirim ulang. Itulah mengapa `notifier.py` mengembalikan `batchItemFailures`.

## Langkah 5 — Hubungkan `register` ke antrean

1. Role `ce-<kelompok>-register-role`: tambahkan kembali statement `LEVEL3_SendRegistrationMessage` dari [`register-role-policy.json`](../../deploy/iam/register-role-policy.json) (izin `sqs:SendMessage` hanya pada antrean ini).
2. Fungsi `ce-<kelompok>-register` → environment: tambah `QUEUE_URL=<URL antrean>`. Upload zip baru.
3. Fungsi `ce-<kelompok>-status` → environment: tambah `QUEUE_URL` yang sama agar `/status` menunjukkan `"api_level": 3`.

## Langkah 6 — Uji alur lengkap

Daftarkan pengguna `peserta1` ke satu kegiatan (token dari Level 2). Dalam sekitar satu menit:

- email "Pendaftaran dikonfirmasi" tiba di semua pelanggan SNS,
- log `registration_created` muncul di log group `register`, dan `notification_sent` di log group `notifier`,
- ulangi pendaftaran yang sama: respons 409 dan **tidak ada** email kedua.

## Langkah 7 — Pengingat terjadwal (EventBridge Scheduler)

**EventBridge → Scheduler → Schedules → Create schedule**:

- Name: `ce-<kelompok>-reminder-e-102`. Schedule pattern: **One-time schedule**, tanggal dan jam **sekitar 10 menit dari sekarang**, time zone **Asia/Jakarta**. Flexible time window: **Off**.
- Target: **AWS Lambda → Invoke** → fungsi `ce-<kelompok>-reminder`. Payload: `{"event_id": "e-102"}`.
- Settings: *Action after schedule completion* **DELETE**. Permissions: **Create new role for this schedule** (konsol membuat role berizin `lambda:InvokeFunction` hanya untuk fungsi ini). Boleh juga memakai role buatan sendiri dari [`scheduler-trust-policy.json`](../../deploy/iam/scheduler-trust-policy.json) dan [`scheduler-role-policy.json`](../../deploy/iam/scheduler-role-policy.json).

Setelah waktunya tiba, email pengingat masuk dan log `reminder_sent` muncul. Di laporan, jelaskan bagaimana sistem *sungguhan* seharusnya membuat jadwal H-1 (petunjuk: siapa yang membuatnya, dan kapan?).

## Latihan "rusakkan lalu perbaiki": DLQ dan redrive

1. Fungsi `notifier` → Environment: `SIMULATE_FAILURE=true`. (Ini sakelar latihan di kode.)
2. Daftarkan peserta ke satu kegiatan. Pendaftaran tetap **201**: peserta tidak terpengaruh.
3. Amati antrean utama: pesan terlihat, lalu *in flight*, lalu muncul lagi tiap 60 detik. Setelah **tiga** kali gagal, pesan pindah ke `…-registrations-dlq`. Lihat log `notification_failed` di tiap percobaan.
4. Setel `SIMULATE_FAILURE=false`.
5. **SQS → DLQ → Start DLQ redrive** → *Redrive to source queue*. Pesan diproses ulang dan email tiba.

Tangkap layar setiap tahap. Di Level 5 Anda akan membuat alarm agar tahap 3 membunyikan peringatan.

---

## Bukti (untuk laporan)

- [ ] Hasil `uv run pytest` (semua lulus)
- [ ] Antrean utama (visibility timeout, DLQ, max receives 3) dan DLQ
- [ ] SNS topic dengan langganan berstatus *Confirmed*
- [ ] Trigger SQS pada fungsi `notifier` dengan *Report batch item failures* aktif
- [ ] Policy IAM notifier dan reminder, dan penambahan `sqs:SendMessage` pada role `register`
- [ ] Email konfirmasi (samarkan alamat) dan log `registration_created` + `notification_sent` dengan `request_id` yang berbeda
- [ ] Bukti tidak ada email ganda untuk pendaftaran berulang
- [ ] Jadwal EventBridge (sebelum dan sesudah berjalan), email pengingat, log `reminder_sent`
- [ ] Latihan DLQ: pesan di DLQ, log `notification_failed`, dan hasil redrive

## Pertanyaan

1. Kapan Anda memakai SQS, kapan SNS, dan kapan EventBridge? Berikan satu contoh dari sistem ini untuk masing-masing, dan jelaskan mengapa pengingat H-1 tidak cocok memakai SQS saja.
2. SQS standar menjamin *at-least-once*, bukan *exactly-once*. Apa artinya bagi `notifier`, dan bagaimana penanda idempotensi Anda menanganinya? Skenario apa yang masih bisa menyebabkan email terkirim dua kali?
3. Mengapa *visibility timeout* harus ≥ timeout fungsi? Apa yang terjadi bila timeout fungsi 30 detik tetapi visibility timeout 10 detik?
4. Mengapa pendaftaran tidak dibatalkan ketika antrean gagal menerima pesan? Sebutkan satu risiko dari keputusan ini dan bagaimana Anda mendeteksinya. Sebutkan juga mengapa SNS saja tidak cukup untuk mengirim email ke peserta sungguhan.

➡️ Berikutnya: [Level 4 — Load balancing + domain frontend](level-4-alb-domain.md)
