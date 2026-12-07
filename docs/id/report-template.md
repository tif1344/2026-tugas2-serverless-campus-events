# Templat laporan

> 🇬🇧 English version: [../en/report-template.md](../en/report-template.md)

Salin struktur ini ke dokumen Anda (Word, Google Docs, atau LaTeX) dan ekspor ke **PDF**. Hapus petunjuk dalam kurung siku. Bagian untuk level yang tidak Anda kerjakan boleh dihapus.

---

## Sampul

- Nama kelompok: `kelompok-?`
- Domain: `<domain>`
- Anggota (nama dan NIM): …
- Akun AWS (hanya 4 digit terakhir ID akun, jangan seluruhnya): …

## Tabel kontribusi

| Anggota | Komponen yang **dimiliki** dan dikerjakan sendiri | Bagian lain yang membantu | Perkiraan jam kerja |
|---|---|---|---|
| | contoh: fungsi `register` + latihan race test | contoh: ikut menyusun ADR | |

> Setiap anggota memiliki **satu** komponen (mis. satu fungsi Lambda, ALB, atau satu set alarm). Dosen dapat meminta anggota menjelaskan atau mengubah komponen itu secara langsung.

## Level 0 — Domain *(tanpa poin, wajib)*

[Diagram singkat: registrar → Route 53 → ACM.] Bukti dari [Level 0](level-0-domain.md#bukti-untuk-laporan) dan jawaban Pertanyaan 1–4.

## Level 1 — DynamoDB + Lambda + API Gateway

1. **Diagram arsitektur Level 1** (draw.io atau sejenisnya).
2. **Tabel access pattern** (6 pola, terisi lengkap).
3. **Penjelasan desain kunci**: mengapa PK/SK/GSI1 yang disediakan dirancang seperti itu.
4. **Penjelasan IAM**: setiap *statement* pada policy `events`, dan perbandingan dengan contoh yang buruk.
5. **Bukti** dari [Level 1](level-1-dynamodb-lambda-apigw.md#bukti-untuk-laporan) dan **latihan "rusakkan"** (galat, di mana ditemukan, berapa lama).
6. **Jawaban Pertanyaan 1–4** (dengan kata-kata sendiri).

## Level 2 — Cognito + pendaftaran aman + domain API

1. **Diagram arsitektur Level 2** (tambahkan Cognito, authorizer, custom domain).
2. **Penjelasan transaksi pendaftaran**: tulis kondisi yang dipakai dan mengapa seat tidak bisa lebih dari kuota.
3. **Bukti** dari [Level 2](level-2-cognito-register.md#bukti-untuk-laporan), termasuk hasil `race_test.py`.
4. **Latihan "rusakkan"**: dua skenario dan penjelasan.
5. **Jawaban Pertanyaan 1–4.**

## Level 3 — SQS + SNS + EventBridge

1. **Diagram arsitektur Level 3.**
2. **Bukti** dari [Level 3](level-3-sqs-sns-eventbridge.md#bukti-untuk-laporan), termasuk drill DLQ/redrive tahap demi tahap.
3. **Jawaban Pertanyaan 1–4.**

## Level 4 — ALB + domain frontend

1. **Diagram arsitektur Level 4** (VPC, subnet, SG, ALB, target group).
2. **Bukti** dari [Level 4](level-4-alb-domain.md#bukti-untuk-laporan), termasuk garis waktu failover (jam stop, jam *unhealthy*, jam *healthy* kembali, jumlah respons non-200).
3. **Jawaban Pertanyaan 1–4.**

## Level 5 — Observability

1. **Dashboard** dan daftar alarm (nama, metrik, kondisi, alasan memilih ambang itu).
2. **Empat query Logs Insights** dan hasilnya.
3. **Insiden** (minimal dua): garis waktu, postmortem satu paragraf (Deteksi, Penyebab, Pemulihan, Pencegahan).
4. **Runbook satu halaman.**
5. **Jawaban Pertanyaan 1–4.**

---

## Laporan arsitektur *(3–4 halaman)*

### A. ADR — Architecture Decision Record *(satu halaman)*

| | |
|---|---|
| **Judul** | ADR-001: [keputusan, mis. "Memakai SQS untuk email konfirmasi"] |
| **Status** | Diterima |
| **Konteks** | Masalah apa yang Anda hadapi, dan kendala apa (biaya, waktu, keandalan)? |
| **Opsi yang dipertimbangkan** | Opsi 1 … Opsi 2 … Opsi 3 … (kelebihan dan kekurangan masing-masing) |
| **Keputusan** | Apa yang Anda pilih, dan mengapa. |
| **Konsekuensi** | Apa yang menjadi lebih baik, dan apa yang menjadi lebih sulit atau lebih mahal (jujurlah pada sisi buruknya). |

### B. Estimasi biaya bulanan

Asumsi (jumlah permintaan, ukuran item, rasio baca/tulis, jumlah pengguna):

| Layanan | 1.000 pendaftaran/bln | 100.000 pendaftaran/bln | 5.000.000 pendaftaran/bln | Catatan |
|---|---|---|---|---|
| Lambda | | | | |
| API Gateway | | | | |
| DynamoDB | | | | |
| SQS + SNS + EventBridge | | | | |
| Cognito | | | | |
| ALB + EC2 (2 × t3.micro) | | | | |
| CloudWatch (log, metrik, alarm) | | | | |
| Route 53 + domain | | | | |
| **Total** | | | | |

Layanan termahal di tiap skala dan alasannya: …

### C. Evaluasi Well-Architected

| Pilar | Yang sudah baik (dengan bukti) | Satu perbaikan konkret untuk produksi |
|---|---|---|
| Operational Excellence | | |
| Security | | |
| Reliability | | |
| Performance Efficiency | | |
| Cost Optimization | | |
| Sustainability | | |

### D. Padanan multicloud *(minimal 8 layanan)*

| Layanan AWS | Padanan Google Cloud | Padanan Azure | **Satu perbedaan penting** (harga, batas, semantik, atau cara kerja) |
|---|---|---|---|
| Lambda | | | |
| API Gateway (HTTP API) | | | |
| DynamoDB | | | |
| SQS | | | |
| SNS | | | |
| EventBridge Scheduler | | | |
| Cognito | | | |
| Application Load Balancer | | | |
| CloudWatch (Logs + Metrics + Alarms) | | | |
| Route 53 | | | |
| ACM | | | |

> Nama saja tidak cukup. Kolom terakhir dinilai: jelaskan apa yang **berbeda** bila Anda memindahkan bagian ini ke cloud lain.
