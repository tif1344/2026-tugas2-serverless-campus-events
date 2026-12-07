# Level 4 — Load balancing dan domain frontend

> 🇬🇧 English version: [../en/level-4-alb-domain.md](../en/level-4-alb-domain.md)

**Prasyarat:** Level 3 sudah berjalan. `https://api.<domain>` aktif dan sertifikat ACM berstatus *Issued*.

**Tujuan:** frontend dilayani oleh **dua web server di dua Availability Zone** di belakang **Application Load Balancer**, di alamat `https://app.<domain>`. Satu server boleh mati tanpa situs ikut mati. Server tidak punya port SSH terbuka; Anda mengelolanya lewat SSM Session Manager.

```
   Browser ──HTTPS──▶ app.<domain> (Route 53 alias)
                              │
                              ▼
                ┌──────── VPC ce-<kelompok>-vpc (10.0.0.0/16) ───────────────┐
                │      ALB  ce-<kelompok>-alb  (alb-sg: 80, 443 dari dunia)  │
                │      │  HTTP→HTTPS redirect; HTTPS memakai sertifikat ACM  │
                │  ┌───┴──────────────────┬──────────────────────┐           │
                │  ▼ subnet public-a (3a) │  ▼ subnet public-b (3b)          │
                │  web-1 (Nginx)          │  web-2 (Nginx)                   │
                │  web-sg: 80 hanya dari alb-sg                              │
                └────────────────────────────────────────────────────────────┘
   Halaman yang dimuat ──fetch──▶ https://api.<domain>  (Level 2, di luar VPC)
```

Frontend hanya berkas statis (HTML, JS, CSS). Semua logika bisnis tetap di Lambda. Web server berperan sebagai *origin*; ALB menjadi pintu masuk, mengakhiri TLS, dan memeriksa kesehatan server.

---

## Langkah 1 — VPC dan jaringan

Anda sudah membuat VPC di Tugas 1; ulangi dengan nama baru, kali ini hanya **subnet publik** (tidak ada subnet privat, **tidak ada NAT Gateway**):

1. **VPC → Create VPC → VPC only**: `ce-<kelompok>-vpc`, IPv4 CIDR `10.0.0.0/16`. Aktifkan **DNS hostnames** (Actions → Edit VPC settings).
2. **Internet gateways → Create** `ce-<kelompok>-igw` → Attach ke VPC.
3. **Subnets → Create** (di VPC tersebut):
   - `ce-<kelompok>-public-a`: AZ `ap-southeast-3a`, `10.0.1.0/24`
   - `ce-<kelompok>-public-b`: AZ `ap-southeast-3b`, `10.0.2.0/24`
   - Untuk keduanya: Actions → **Edit subnet settings → Enable auto-assign public IPv4 address** (server butuh alamat publik untuk mengunduh paket tanpa NAT).
4. **Route tables → Create** `ce-<kelompok>-public-rt`; tambahkan rute `0.0.0.0/0 → ce-<kelompok>-igw`; **Subnet associations**: kedua subnet publik.

Beri tag `project = ce-<kelompok>` pada semuanya.

## Langkah 2 — Security group (rantai ALB → web)

**VPC → Security groups → Create**, keduanya di VPC Anda:

| Nama | Inbound | Outbound |
|---|---|---|
| `ce-<kelompok>-alb-sg` | HTTP 80 dan HTTPS 443 dari `0.0.0.0/0` | bawaan (semua) |
| `ce-<kelompok>-web-sg` | HTTP 80 dari **sumber = security group `ce-<kelompok>-alb-sg`** (bukan alamat IP) | bawaan (semua) |

**Tidak ada aturan port 22.** `web-sg` tidak menerima lalu lintas apa pun langsung dari internet, walau server punya IP publik: satu-satunya jalan masuk adalah lewat ALB.

## Langkah 3 — Role untuk SSM (akses tanpa SSH)

**IAM → Roles → Create role** → *AWS service* → **EC2** → managed policy **`AmazonSSMManagedInstanceCore`** → nama `ce-<kelompok>-web-role`. (Konsol otomatis membuat *instance profile* dengan nama yang sama.) Role ini hanya mengizinkan Systems Manager mengelola instance; tidak ada izin ke DynamoDB, S3, atau layanan lain.

## Langkah 4 — Dua server web yang identik

Buka [`deploy/ec2/user-data.sh`](../../deploy/ec2/user-data.sh) dan isi keempat variabel di bagian atas: `GROUP_NAME`, `API_BASE` (`https://api.<domain>`), `COGNITO_CLIENT_ID`, dan `REPO_URL` (repositori publik tempat folder `app/frontend` berada).

**EC2 → Launch instances**, **dua kali**:

| | web-1 | web-2 |
|---|---|---|
| Name | `ce-<kelompok>-web-1` | `ce-<kelompok>-web-2` |
| AMI | Ubuntu Server 24.04 LTS | sama |
| Instance type | `t3.micro` | sama |
| Key pair | **Proceed without a key pair** | sama |
| Subnet | `ce-<kelompok>-public-a` | `ce-<kelompok>-public-b` |
| Auto-assign public IP | Enable | Enable |
| Security group | `ce-<kelompok>-web-sg` (pilih yang sudah ada) | sama |
| Advanced → IAM instance profile | `ce-<kelompok>-web-role` | sama |
| Advanced → **User data** | tempel seluruh isi `user-data.sh` | **persis sama** |

Server identik adalah syarat penting: ALB boleh melempar permintaan ke mana saja. Itu sebabnya Anda memakai **skrip yang sama**, bukan mengetik perintah dengan tangan di tiap server.

Tunggu ±2 menit. Periksa lewat **Systems Manager → Session Manager → Start session** → pilih instance → *Start session* (jika instance tidak muncul, tunggu beberapa menit sampai agen SSM mendaftar). Lalu:

```bash
curl -s localhost/healthz -i          # harus 200, dengan header X-Served-By
sudo tail -n 30 /var/log/cloud-init-output.log     # bila ada yang salah
```

## Langkah 5 — Target group dan ALB

**EC2 → Target groups → Create target group**:

- Target type **Instances**; nama `ce-<kelompok>-web-tg`; protocol HTTP, port 80; VPC Anda.
- Health checks: path **`/healthz`**; **Advanced**: Healthy threshold 2, Unhealthy threshold 2, Timeout 5, Interval **10** detik.
- Register targets: kedua instance (*Include as pending below*). Create.

**EC2 → Load balancers → Create → Application Load Balancer**:

- Name `ce-<kelompok>-alb`; **Internet-facing**; IPv4.
- Network mapping: VPC Anda, **centang kedua AZ** dengan subnet `public-a` dan `public-b`.
- Security group: **hanya** `ce-<kelompok>-alb-sg` (hapus yang bawaan).
- Listeners:
  - **HTTPS : 443** → Forward ke `ce-<kelompok>-web-tg`; *Default SSL/TLS server certificate*: **From ACM** → sertifikat Level 0.
  - **HTTP : 80** → tambahkan listener ini lewat *Add listener* dan setel actionnya **Redirect to URL** → HTTPS, port 443 (status 301).
- Tag `project = ce-<kelompok>`. Create.

Tunggu status ALB *Active* dan kedua target di target group menjadi **healthy**. Jika tidak, lihat [Troubleshooting](troubleshooting.md#level-4).

**Listener rule:** pada listener **HTTPS:443** → *Manage rules → Add rule*: kondisi **Path** `/maintenance`; action **Return fixed response**, kode 503, content-type `text/plain`, isi `Sedang dalam pemeliharaan`. Buka `https://app.<domain>/maintenance` untuk mengujinya. Ini cara industri menampilkan halaman pemeliharaan tanpa menyentuh server.

## Langkah 6 — Nama domain `app.<domain>`

**Route 53 → hosted zone Anda → Create record**: nama `app`, tipe **A**, **Alias** aktif → *Alias to Application and Classic Load Balancer* → region Jakarta → pilih `ce-<kelompok>-alb`.

Buka `https://app.<domain>/`. Gembok HTTPS harus valid. Buka `http://app.<domain>/` dan pastikan Anda dialihkan ke HTTPS.

Pastikan **CORS** di API Gateway mengizinkan `https://app.<domain>` (sudah dilakukan di Level 2) dan `API_BASE` mengarah ke `https://api.<domain>` (https, bukan http: browser memblokir *mixed content*).

## Langkah 7 — Buktikan bahwa beban dibagi

Footer halaman membaca header `X-Served-By` dari `/healthz` dan menampilkan nama server. Muat ulang beberapa kali, atau dari terminal:

```bash
for i in 1 2 3 4 5 6 7 8; do curl -sI https://app.<domain>/healthz | grep -i x-served-by; done
```

Anda harus melihat **dua nama host berbeda** bergantian. Lalu alur penuh dari browser: masuk, daftar ke kegiatan, dan pastikan email konfirmasi datang (semua Level 1–3 bekerja di atas ALB).

## Latihan "rusakkan lalu perbaiki": failover

1. Di terminal, jalankan terus:
   ```bash
   while true; do curl -s -o /dev/null -w "%{http_code} " https://app.<domain>/; sleep 1; done
   ```
2. **Stop** (bukan terminate) instance `web-1` di konsol EC2.
3. Pantau **Target group → Targets**: `web-1` berubah ke **unhealthy** dalam ±20–30 detik, dan ALB berhenti mengirim lalu lintas ke sana. Selama itu, hitung berapa respons non-200 yang Anda lihat di terminal. Footer sekarang selalu menampilkan `web-2`.
4. **Start** kembali `web-1`. Amati ia kembali **healthy** dan footer kembali bergantian. (Alamat IP publiknya berubah; itu tidak masalah karena Anda tidak memakainya.)

Catat garis waktu (jam berapa stop, kapan *unhealthy*, kapan *healthy* lagi) di laporan.

> ⚠️ **Biaya ALB dan EC2.** Keduanya ditagih per jam selama ada dan dipotong dari kredit akun Anda. **Rencanakan Level 4 sebagai satu sesi pendek**: siapkan dulu semua langkah tertulis, bangun, ambil seluruh bukti dan rekam video, lalu hapus. Jika Anda berhenti mengerjakan lebih dari sehari, atau di luar jendela penilaian dosen, **hapus ALB dan kedua EC2** mengikuti urutan di [cleanup](troubleshooting.md#cleanup). Anda boleh membangunnya lagi nanti: Level 0–3 (domain, API, Cognito, antrean) tidak ikut terhapus dan nyaris gratis.

---

## Bukti (untuk laporan)

- [ ] Diagram VPC: dua subnet publik di dua AZ, IGW, route table
- [ ] Aturan inbound `alb-sg` dan `web-sg` (sumber `web-sg` = `alb-sg`); **tidak ada port 22**
- [ ] Dua instance EC2 di AZ berbeda dan `user-data` (samarkan nilai yang perlu)
- [ ] Target group dengan dua target **healthy** dan konfigurasi health check
- [ ] ALB: listener 80 (redirect) dan 443 (sertifikat ACM), serta listener rule `/maintenance`
- [ ] Record Route 53 `app.<domain>`, gembok HTTPS di browser, dan pengalihan HTTP → HTTPS
- [ ] Output loop `curl` yang menunjukkan dua nama host berbeda
- [ ] Latihan failover: target *unhealthy*, loop `curl` selama gangguan, target kembali *healthy*
- [ ] Alur lengkap lewat `https://app.<domain>`: login, daftar, email konfirmasi

## Pertanyaan

1. Apa beda ALB dengan NLB, dan apa beda ALB dengan API Gateway? Mengapa frontend di sini memakai ALB tetapi API memakai API Gateway? Sebutkan satu hal yang bisa dilakukan API Gateway yang tidak bisa dilakukan ALB, dan sebaliknya.
2. Mengapa ALB wajib dipasang di **dua** AZ, dan apa yang terjadi pada situs Anda jika satu AZ gagal total? Apa fungsi *cross-zone load balancing*?
3. Mengapa `web-sg` memakai security group `alb-sg` sebagai sumber, bukan `0.0.0.0/0` atau rentang IP ALB? Walau server punya IP publik, mengapa orang luar tidak bisa mengaksesnya langsung?
4. Apa yang terjadi bila sertifikat ACM kedaluwarsa, atau record CNAME validasinya terhapus? Apa beda *alias* dan CNAME di Route 53, dan mengapa `app.<domain>` memakai alias?

➡️ Berikutnya: [Level 5 — Observability + arsitektur](level-5-observability.md)
