# Tugas 2 — CampusEvent: Sistem Pendaftaran Kegiatan Serverless di AWS

**Mata kuliah:** Cloud Computing (TIF1344) ·  **Tipe:** kelompok atau individu (1–2 orang)

> 🇬🇧 English version: [../en/assignment.md](../en/assignment.md)

## Skenario

Sebuah kampus ingin sistem pendaftaran kegiatan (seminar, workshop, lomba) yang tidak ambruk saat pendaftaran dibuka. Panitia membuat kegiatan dengan kuota terbatas, peserta login lalu mendaftar, dan setiap pendaftaran yang berhasil menghasilkan email konfirmasi. Sehari sebelum acara, peserta menerima pengingat.

Tugas Anda adalah membangun sistem itu di AWS. Berbeda dengan Tugas 1, kali ini Anda **menulis sebagian kode** (handler Lambda dan desain tabel) dan **membuktikan** bahwa sistem Anda benar, tahan beban, dan bisa diamati lewat log.

Kode awal ada di folder [`app/`](../../app): frontend statis yang sudah jadi, serta kerangka handler Lambda dengan bagian `TODO` yang harus Anda lengkapi. Semua kelompok membangun sistem yang sama, dengan data contoh yang fiktif.

Masalah yang dihadapi sistem ini adalah masalah nyata di industri:

- Kuota terbatas dan banyak orang mendaftar bersamaan, sehingga rawan **overbooking**.
- Ada dua jenis pengguna (peserta dan panitia) dengan hak akses berbeda.
- Pengiriman email tidak boleh memperlambat atau menggagalkan pendaftaran.
- Satu server mati tidak boleh membuat situs mati.
- Saat ada masalah, Anda harus bisa menjawab "apa yang terjadi?" dari log, bukan menebak.

## Capaian pembelajaran

Setelah menyelesaikan tugas ini, Anda mampu:

1. Merancang tabel DynamoDB dari *access pattern*, bukan dari daftar entitas.
2. Membangun API serverless dengan API Gateway dan Lambda, dengan IAM *least privilege*.
3. Mengamankan API dengan Cognito dan JWT, serta mencegah overbooking dengan *conditional write*.
4. Memisahkan pekerjaan yang lambat dengan SQS, SNS, dan EventBridge, lengkap dengan *retry* dan *dead-letter queue*.
5. Menempatkan aplikasi web di belakang Application Load Balancer di dua Availability Zone, dengan domain dan HTTPS.
6. Mengamati dan mendiagnosis sistem dengan CloudWatch (log, metrik, alarm, dashboard).
7. Menjelaskan *trade-off* biaya, keandalan, dan keamanan (Well-Architected), serta memetakan layanan AWS ke padanannya di cloud lain.

## Domain name (Level 0)

Setiap kelompok **wajib memiliki satu domain** sendiri dan memakainya di seluruh tugas: `app.<domain>` untuk frontend dan `api.<domain>` untuk API. Domain dibeli oleh kelompok (puluhan ribu rupiah per tahun untuk domain murah seperti `.my.id`; boleh patungan). Persiapannya tidak bernilai poin sendiri, tetapi **tanpa domain Anda tidak bisa menyelesaikan Level 2 dan 4**. Kerjakan [Level 0](level-0-domain.md) di pekan pertama, karena perubahan nameserver dan validasi sertifikat bisa memakan waktu berjam-jam.

## Lima level

Setiap level dibangun di atas level sebelumnya. Kerjakan secara berurutan.

| Level | Layanan | Yang Anda bangun | Nilai maks |
|---|---|---|---|
| [0](level-0-domain.md) | Route 53, ACM | Domain milik kelompok, hosted zone, sertifikat TLS (tanpa poin, wajib) | — |
| [1](level-1-dynamodb-lambda-apigw.md) | DynamoDB, Lambda, API Gateway, CloudWatch Logs | Tabel dari access pattern, API kegiatan, IAM per fungsi, log JSON | 30 |
| [2](level-2-cognito-register.md) | + Cognito | Login peserta/panitia, JWT authorizer, pendaftaran dengan conditional write, `api.<domain>` | 50 |
| [3](level-3-sqs-sns-eventbridge.md) | + SQS, SNS, EventBridge | Email konfirmasi asinkron dengan retry + DLQ, pengingat H-1 terjadwal | 70 |
| [4](level-4-alb-domain.md) | + VPC, EC2, ALB | Dua web server di dua AZ di belakang ALB, `app.<domain>` dengan HTTPS | 85 |
| [5](level-5-observability.md) | + CloudWatch lanjutan | Dashboard, alarm, Logs Insights, uji beban, laporan biaya dan arsitektur | 100 |

Anda boleh berhenti di level mana pun. Nilai Anda dibatasi oleh nilai maksimum level tersebut. Lihat [rubrik](rubric.md) untuk rincian dan tugas bonus.

```
                  Route 53: app.<domain>            api.<domain>
                                │                        │
                                ▼                        ▼
Browser ──HTTPS──▶ ALB (2 AZ) ──▶ EC2 web x2      API Gateway ◀── JWT dari Cognito
                                                         │
                                                         ▼
                                                   Lambda API ──▶ DynamoDB
                                                         │
                                                         ▼
                                  SQS ──▶ Lambda notifier ──▶ SNS ──▶ email
                                   │
                                   ▼ gagal 3x
                                  DLQ          EventBridge Scheduler ──▶ Lambda reminder

                      Semua komponen ──▶ CloudWatch (log, metrik, alarm, dashboard)
```

## Akun AWS

Gunakan kelompok dan **akun AWS yang sama dengan Tugas 1** (Free Tier / *free plan*), kecuali dosen menyatakan lain. Jika resource Tugas 1 masih menyala dan nilainya sudah keluar, hapus lebih dulu ([cleanup Tugas 1](../../../tugas1_django_deployement_with_aws/docs/id/troubleshooting.md#cleanup)) agar tidak ada biaya ganda.

**Periksa akun Anda sebelum mulai** (Billing console → *Free Tier* / *Credits*):

- Akun **Free Plan** berlaku maksimal **6 bulan sejak dibuat, atau sampai kredit habis**, mana yang lebih dulu. Setelah itu akun **ditangguhkan** dan datanya dihapus permanen setelah 90 hari. Catat tanggal berakhirnya dan pastikan masih cukup untuk seluruh tugas ini. Jika tidak, naikkan ke *Paid Plan* (satu klik, tetapi sejak itu tagihan nyata) atau bicarakan dengan dosen.
- Catat **sisa kredit** Anda. Resource Tugas 1 (terutama RDS dan Elastic IP) ikut memakai kredit yang sama.
- **Jangan** bergabung ke AWS Organizations: akun Free Plan otomatis berubah menjadi Paid Plan.
- Kredit **tidak bisa** dipakai untuk membeli domain; domain dibayar kelompok langsung ke registrar.

- Pemilik akun mengaktifkan **MFA untuk root user**, lalu tidak lagi memakai root untuk pekerjaan sehari-hari.
- Setiap anggota memakai **IAM user** sendiri. Anggota tidak boleh berbagi login root.
- Buat semua resource di region **Asia Pacific (Jakarta)**, `ap-southeast-3`. Region ini *opt-in*, jadi pastikan sudah diaktifkan. Sebelum setiap langkah, pastikan pemilih region di kanan atas konsol menampilkan **Jakarta**. Pengecualian: Route 53 dan IAM bersifat global.

> ⚠️ **Biaya.** Beberapa hal tetap ditagih walau akun free tier:
>
> - **Application Load Balancer** dan **dua EC2**: berbayar per jam selama berdiri (dipotong dari kredit Anda; tidak ada kuota gratis khusus ALB di Free Plan). Jika Level 4 dibiarkan menyala terus, perkiraan kasar **USD 50 per bulan** (ALB + 2 EC2 + alamat IPv4 publik). Karena itu Level 4 hanya dinyalakan selama jendela penilaian ([cleanup](troubleshooting.md#cleanup)).
> - **Route 53 hosted zone**: sekitar USD 0,50/bulan.
> - Alamat IPv4 publik (termasuk milik instance EC2 dan ALB).
> - **Domain**: dibayar kelompok ke registrar.
>
> Lambda, API Gateway, DynamoDB (on-demand), SQS, SNS, EventBridge Scheduler, Cognito, dan CloudWatch umumnya hampir gratis pada skala tugas ini, **kecuali** Anda menjalankan uji beban terus-menerus atau membiarkan log tanpa batas retensi. Atur retensi log ke 7 hari.
>
> Pasang **AWS Budget** alert (mis. USD 5) sebelum mulai. Jangan membuat NAT Gateway: tidak diperlukan dan biayanya sekitar USD 32/bulan.

## Aturan penamaan (wajib)

Setiap nama resource harus memuat **nama kelompok**. Nama kelompok adalah `kelompok-a`, `kelompok-b`, dan seterusnya, selalu huruf kecil dan tanda hubung. Di mana pun panduan menulis `<kelompok>`, pakai nama ini; misalnya tabel kelompok A adalah `ce-kelompok-a-table`. Di mana panduan menulis `<domain>`, pakai domain milik kelompok Anda.

| Resource | Nama |
|---|---|
| Tabel DynamoDB | `ce-<kelompok>-table` |
| Fungsi Lambda | `ce-<kelompok>-events`, `ce-<kelompok>-register`, `ce-<kelompok>-status`, `ce-<kelompok>-notifier`, `ce-<kelompok>-reminder` |
| API Gateway | `ce-<kelompok>-api` |
| Cognito user pool | `ce-<kelompok>-users` |
| Antrean SQS | `ce-<kelompok>-registrations` dan `ce-<kelompok>-registrations-dlq` |
| SNS topic | `ce-<kelompok>-notifications` (email peserta) dan `ce-<kelompok>-alarms` (email alarm) |
| VPC dan subnet | `ce-<kelompok>-vpc`, `ce-<kelompok>-public-a`, `ce-<kelompok>-public-b` |
| EC2 web | `ce-<kelompok>-web-1`, `ce-<kelompok>-web-2` |
| Security group | `ce-<kelompok>-alb-sg`, `ce-<kelompok>-web-sg` |
| ALB dan target group | `ce-<kelompok>-alb`, `ce-<kelompok>-web-tg` |
| Dashboard CloudWatch | `ce-<kelompok>-dashboard` |

Beri **tag** `project = ce-<kelompok>` pada setiap resource yang mendukung tag. Selain itu, setel `GROUP_NAME` ke nama kelompok Anda di dua tempat: environment variable fungsi Lambda (dikembalikan oleh `/status`) dan `frontend/config.js` (tampil di header situs).

## Yang dikumpulkan

Kumpulkan melalui Google Classroom sebelum **pekan ke-14, 28 Desember 2026** (penilaian dilakukan pada pekan ke-14):

1. **Laporan (PDF)**, memakai [templat laporan](report-template.md), berisi:
   - di sampul: nama kelompok, domain, serta nama dan NIM setiap anggota,
   - tabel kontribusi: **komponen yang dimiliki dan dikerjakan setiap anggota** (lihat Aturan),

   dan untuk setiap level yang Anda selesaikan:
   - diagram arsitektur yang Anda bangun (draw.io atau sejenisnya; foto gambar tangan tidak diterima),
   - screenshot yang tercantum di bagian **Bukti** pada level tersebut,
   - jawaban singkat untuk bagian **Pertanyaan** pada level tersebut (dengan kata-kata sendiri).

   Untuk Level 5, tambahkan **laporan arsitektur** 3–4 halaman: satu ADR, estimasi biaya, refleksi Well-Architected, dan tabel padanan multicloud.
2. **Video demo** (8–12 menit, link YouTube *unlisted* atau Google Drive). **Setiap anggota** mempresentasikan sebagian. Video menunjukkan:
   - `https://app.<domain>/` dan `https://api.<domain>/status` yang sudah online,
   - satu alur lengkap: panitia membuat kegiatan, peserta daftar, email konfirmasi tiba,
   - konsol AWS untuk setiap resource penting dan log CloudWatch dari alur tadi,
   - satu *break-it drill* sesuai level terakhir yang Anda kerjakan.
3. **URL publik** `https://app.<domain>/`. Karena ALB dan EC2 ditagih per jam, URL ini **hanya wajib menyala selama jendela penilaian** yang diumumkan dosen (sekitar 3 hari, mulai **pekan ke-14, 28 Desember 2026**). Di luar jendela itu, **hapus ALB dan kedua EC2** ([cleanup](troubleshooting.md#cleanup)); bagian Level 4 dinilai dari video demo dan laporan Anda. Jangan menyalakan Level 4 lebih awal dari yang dibutuhkan untuk mengerjakan dan merekamnya.

Jangan pernah menampilkan password, token JWT, atau AWS access key di laporan maupun video. Samarkan (*blur*) jika terlanjur muncul di layar.

## Aturan

- Tugas kelompok. Setiap anggota **memiliki satu komponen** (mis. satu fungsi Lambda atau satu alarm) yang ia kerjakan sendiri dan dicatat di tabel kontribusi. Setiap anggota juga wajib mampu menjelaskan langkah mana pun, bukan hanya komponennya. Dosen dapat meminta demo atau tanya jawab langsung, misalnya satu permintaan perubahan kecil ("tambahkan field `lokasi`") kepada anggota yang dipilih acak.
- Berdiskusi tentang masalah dengan kelompok lain boleh; berbagi screenshot, laporan, kode jawaban, atau akun AWS tidak boleh. Laporan dua kelompok yang memuat ARN, ID, atau isi yang sama sama-sama diberi nilai 0.
- Jangan menaruh AWS access key di server atau di file apa pun. Semua izin lewat IAM role.
- Anda boleh memakai asisten AI untuk memahami error, tetapi Anda harus bisa menjelaskan setiap baris kode dan setiap langkah saat demo atau tanya jawab.

## Mulai dari mana

1. Baca halaman ini dan [rubrik](rubric.md).
2. Pekan pertama: kerjakan [Level 0](level-0-domain.md) (domain), lalu mulai [Level 1](level-1-dynamodb-lambda-apigw.md).
3. Opsional: jalankan tes lokal di laptop sebelum men-deploy (lihat [README](../../README.md#menjalankan-tes-di-laptop)).
4. Jika ada yang error, lihat [Troubleshooting](troubleshooting.md).
