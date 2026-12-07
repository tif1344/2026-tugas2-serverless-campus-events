# Level 1 — DynamoDB + Lambda + API Gateway

> 🇬🇧 English version: [../en/level-1-dynamodb-lambda-apigw.md](../en/level-1-dynamodb-lambda-apigw.md)

**Prasyarat:** [Level 0](level-0-domain.md) sudah dimulai (domain boleh masih menunggu propagasi), `uv` terpasang, dan IAM user Anda bisa dipakai di laptop (`aws configure` atau `aws login`).

**Tujuan:** API publik untuk kegiatan: `GET /events`, `GET /events/{id}`, `POST /events`, dan `GET /status`. Datanya di DynamoDB, logikanya di Lambda, pintu masuknya API Gateway. Setiap fungsi punya **IAM role sendiri** dengan izin sekecil mungkin, dan setiap langkah tercatat sebagai log JSON di CloudWatch.

```
   Browser / curl ──HTTPS──▶ API Gateway (HTTP API)
                                  │ GET /events, GET /events/{id}, POST /events
                                  ├────────────▶ Lambda events ──▶ DynamoDB
                                  │ GET /status
                                  └────────────▶ Lambda status

   Setiap Lambda ──log JSON──▶ CloudWatch Logs
```

Urutan kerja Level ini sengaja **desain dulu, kode kedua, klik ketiga**. Jangan membuka konsol AWS sebelum Langkah 1 dan 2 selesai.

---

## Langkah 1 — Baca desain kunci dan isi access pattern (di atas kertas)

Buka [`app/lambdas/keys.py`](../../app/lambdas/keys.py). Berkas ini **satu-satunya tempat** yang tahu bagaimana item disusun di tabel; handler hanya memanggil fungsinya. Salin [`deploy/dynamodb/access-patterns.template.md`](../../deploy/dynamodb/access-patterns.template.md) ke laporan Anda dan isi kolom kosong untuk keenam pola **dengan membaca `keys.py`**: operasi (`GetItem` atau `Query`), isi PK dan SK, dan indeks yang dipakai. Pola ke-6 adalah satu pola tambahan buatan Anda sendiri.

Aturannya: **setiap pola dijawab oleh `GetItem` atau `Query`. `Scan` berarti desain salah.** Kontrak tabel sudah ditetapkan: kunci utama `PK` + `SK`, dan satu indeks `GSI1` dengan `GSI1PK` + `GSI1SK` (semuanya String). Kode yang disediakan memakai kontrak itu; Anda yang harus bisa menjelaskan *mengapa* isinya dipilih seperti itu (pertanyaan di bawah templat).

## Langkah 2 — Pahami kode dan jalankan tes

Buka folder [`app/lambdas/`](../../app/lambdas) dan baca, berurutan:

1. [`keys.py`](../../app/lambdas/keys.py): desain tabel dalam bentuk kode.
2. [`events.py`](../../app/lambdas/events.py): `list_events`, `get_event`, dan `create_event`. Perhatikan bahwa daftar kegiatan memakai `Query` pada `GSI1`, bukan `Scan`.
3. [`common.py`](../../app/lambdas/common.py): log JSON, respons, dan klaim JWT.

Jalankan tes **sebelum** men-deploy apa pun:

```bash
cd app
uv sync
uv run pytest -m level1
```

Semua tes `level1` harus lulus **tanpa Anda mengubah kode apa pun**. Perhatikan tes `test_list_never_uses_scan`: ia mencatat operasi DynamoDB yang dipanggil dan gagal jika ada `Scan`. Jika ada tes yang gagal, kemungkinan besar masalahnya di lingkungan Anda (versi Python, `uv sync` belum dijalankan), bukan di kode.

> Memahami `common.py` itu wajib. Baca bagaimana `log()` bekerja dan mengapa ia membuang field bernama `token` atau `password`. Anda akan ditanya.

## Langkah 3 — Buat tabel DynamoDB

**DynamoDB → Tables → Create table**:

- Table name: `ce-<kelompok>-table`
- Partition key: `PK` (String). Sort key: `SK` (String).
- **Table settings → Customize settings**, lalu *Capacity mode*: **On-demand**. (Pengaturan bawaan memakai *provisioned* dan akan menagih kapasitas yang tidak terpakai.)
- Tags: `project = ce-<kelompok>`. Create table.

Setelah statusnya *Active*: buka tabel → tab **Indexes → Create index**:

- Partition key: `GSI1PK` (String). Sort key: `GSI1SK` (String).
- Index name: `GSI1`. Attribute projections: **All**.

Tunggu sampai status indeks *Active*. Mengapa projection *All*? Pikirkan jawabannya untuk laporan: apa yang terjadi jika hanya `Keys only`?

## Langkah 4 — Satu IAM role per fungsi

Buat dua role (Lambda yang berbeda tidak boleh berbagi role):

**IAM → Roles → Create role** → *AWS service* → use case **Lambda** → Next:

1. Tambahkan managed policy **`AWSLambdaBasicExecutionRole`** (izin menulis log) → nama role `ce-<kelompok>-events-role`. Create.
2. Buka role itu → *Add permissions → Create inline policy* → JSON → tempel [`deploy/iam/events-role-policy.json`](../../deploy/iam/events-role-policy.json). Ganti `ACCOUNT_ID` (ID akun 12 digit, ada di menu kanan atas konsol) dan `GROUP` (nama kelompok). Beri nama `ce-dynamodb-access`.
3. Ulangi untuk `ce-<kelompok>-status-role`, **hanya** dengan `AWSLambdaBasicExecutionRole` (fungsi status tidak membaca database, jadi tidak diberi izin DynamoDB).

Di laporan, jelaskan setiap *statement* pada policy `events` dan mengapa `Resource` memuat **dua** ARN (tabel dan indeks). Bandingkan dengan [`BAD-example-do-not-use.json`](../../deploy/iam/BAD-example-do-not-use.json): sebutkan setidaknya tiga hal yang membuatnya berbahaya.

## Langkah 5 — Buat fungsi Lambda

Bungkus kode aplikasi:

```bash
bash scripts/package.sh       # menghasilkan build/ce-lambdas.zip
```

**Lambda → Create function → Author from scratch**, dua kali:

| Fungsi | Role | Handler | Environment variables |
|---|---|---|---|
| `ce-<kelompok>-events` | `ce-<kelompok>-events-role` | `lambdas.events.handler` | `TABLE_NAME=ce-<kelompok>-table`, `GROUP_NAME=<kelompok>` |
| `ce-<kelompok>-status` | `ce-<kelompok>-status-role` | `lambdas.status.handler` | `GROUP_NAME=<kelompok>` |

Untuk keduanya: Runtime **Python 3.12**, *Change default execution role → Use an existing role*. Setelah dibuat:

1. **Code → Upload from → .zip file** → pilih `build/ce-lambdas.zip`.
2. **Code → Runtime settings → Edit** → isi *Handler* sesuai tabel (bawaannya `lambda_function.lambda_handler` dan itu salah untuk proyek ini).
3. **Configuration → General configuration** → Timeout **10 detik**.
4. **Configuration → Environment variables** → isi sesuai tabel.
5. Beri tag `project = ce-<kelompok>`.

**Uji di konsol:** tab *Test* → buat *test event* dengan JSON berikut untuk fungsi `events`, lalu Test:

```json
{ "routeKey": "GET /events", "requestContext": { "requestId": "uji-konsol" } }
```

Hasilnya `statusCode: 200` dengan `events: []` (tabel masih kosong). Jika error `No module named 'lambdas'`, struktur zip salah: folder `lambdas/` harus ada **di akar** zip.

## Langkah 6 — Retensi log

Log mengalir otomatis ke CloudWatch Logs, tetapi **tanpa batas waktu simpan**, sehingga menumpuk dan menimbulkan biaya. Untuk setiap fungsi:

**CloudWatch → Logs → Log groups → `/aws/lambda/ce-<kelompok>-events` → Actions → Edit retention setting → 1 week**. Ulangi untuk `status` (dan untuk fungsi lain di level berikutnya).

## Langkah 7 — API Gateway (HTTP API)

**API Gateway → Create API → HTTP API → Build**:

1. Integrations: **Add integration → Lambda** → pilih `ce-<kelompok>-events`. API name: `ce-<kelompok>-api`.
2. Routes: hapus rute bawaan, lalu tambahkan empat rute (pilih integrasi yang sesuai untuk masing-masing):
   - `GET /events` → `ce-<kelompok>-events`
   - `GET /events/{id}` → `ce-<kelompok>-events`
   - `POST /events` → `ce-<kelompok>-events`
   - `GET /status` → `ce-<kelompok>-status`
3. Stages: biarkan `$default` dengan **auto-deploy** aktif. Create.

Konsol otomatis memberi API izin memanggil Lambda Anda (*resource-based policy*). Catat **Invoke URL**, misalnya `https://abc123.execute-api.ap-southeast-3.amazonaws.com`.

**CORS** (agar frontend di laptop bisa memanggil API): API → **CORS → Configure**: *Access-Control-Allow-Origin* `http://127.0.0.1:8080`, *Allow-Methods* `GET, POST, OPTIONS`, *Allow-Headers* `content-type, authorization`. Save. Di Level 2 dan 4, origin ini diganti menjadi `https://app.<domain>`.

## Langkah 8 — Isi data dan uji

Dari laptop (kredensial IAM user Anda), isi tabel dengan data contoh fiktif:

```bash
uv run --project app python scripts/seed.py --table ce-<kelompok>-table --region ap-southeast-3
```

Lalu uji dengan `curl` (ganti `$API` dengan Invoke URL):

```bash
API=https://abc123.execute-api.ap-southeast-3.amazonaws.com
curl -s $API/status
curl -s $API/events
curl -s $API/events/e-102
curl -s -o /dev/null -w "%{http_code}\n" $API/events/e-tidak-ada        # harus 404
curl -s -X POST $API/events -H 'content-type: application/json' \
     -d '{"title":"Uji Level 1","date":"2027-05-01","quota":20,"location":"Aula"}'
curl -s -X POST $API/events -H 'content-type: application/json' -d '{"title":""}'   # harus 400
```

Opsional: buka frontend di laptop (`cd app/frontend && python3 -m http.server 8080`), isi `API_BASE` di `config.js`, dan lihat daftar kegiatan tampil.

`/status` harus menampilkan `"api_level": 1` dan nama kelompok Anda.

## Langkah 9 — Baca log Anda

Buka **CloudWatch → Log groups → `/aws/lambda/ce-<kelompok>-events` → Log streams**. Temukan baris `events_listed` dan `event_created`. Perhatikan bahwa setiap baris berupa JSON dengan `request_id`. Lalu buka **Logs Insights**, pilih log group tersebut, dan jalankan:

```
fields @timestamp, level, message, request_id
| sort @timestamp desc
| limit 20
```

Logs Insights otomatis mengenali field JSON. Itulah alasan kita tidak menulis log berupa kalimat bebas.

## Latihan "rusakkan lalu perbaiki"

1. Di role `ce-<kelompok>-events-role`, **hapus** action `dynamodb:Query` dari policy. Panggil `GET /events`.
2. Responsnya `{"message":"Internal Server Error"}`. Dari respons itu saja Anda tidak bisa tahu penyebabnya. Cari penyebabnya **hanya dari log** CloudWatch (petunjuk: `AccessDeniedException`).
3. Kembalikan izinnya dan pastikan API pulih. Tulis di laporan: pesan galat yang Anda temukan, di log group mana, dan berapa menit yang dibutuhkan.

---

## Bukti (untuk laporan)

- [ ] Dokumen access pattern yang sudah diisi (6 pola)
- [ ] Tabel DynamoDB: pengaturan (on-demand), indeks `GSI1`, dan beberapa item contoh (tab *Explore items*)
- [ ] Dua IAM role beserta inline policy-nya
- [ ] Konfigurasi fungsi `events` (handler, environment variables, role) dan hasil `uv run pytest -m level1`
- [ ] Rute API Gateway dan Invoke URL (samarkan bila perlu)
- [ ] Hasil `curl` untuk 200, 201, 400, dan 404, serta halaman `/status`
- [ ] Log JSON di CloudWatch dan hasil query Logs Insights; pengaturan retensi 1 week
- [ ] Latihan "rusakkan": pesan galat di log dan perbaikannya

## Pertanyaan

1. Mengapa tabel memakai `PK`/`SK` generik dan bukan `event_id` saja? Apa yang Anda dapat dari prefix seperti `EVENT#`?
2. `Scan` dan `Query` sama-sama mengembalikan item. Jelaskan perbedaan biayanya ketika tabel berisi 1 juta item, dan mengapa `Scan` baru terasa "lambat" setelah data bertambah.
3. Mengapa satu role per fungsi lebih baik daripada satu role untuk semua fungsi? Apa dampak terburuknya jika fungsi `status` ternyata punya celah keamanan dan role-nya berizin `dynamodb:*`?
4. Mengapa Lambda menulis log ke `stdout`, dan apa bedanya log berformat JSON dengan `print("terjadi error")` ketika Anda harus menemukan satu permintaan di antara 100.000 baris?

➡️ Berikutnya: [Level 2 — Cognito + pendaftaran aman](level-2-cognito-register.md)
