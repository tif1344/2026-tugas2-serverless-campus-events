# Tugas 2: Sistem Pendaftaran Kegiatan Serverless di AWS (_Assignment 2: Serverless Event Registration System on AWS_)

Cloud Computing (TIF1344X)

| | 🇮🇩 Bahasa Indonesia | 🇬🇧 English |
|---|---|---|
| Deskripsi tugas · Assignment brief | [docs/id/assignment.md](docs/id/assignment.md) | [docs/en/assignment.md](docs/en/assignment.md) |
| Level 0 — Domain, Route 53, ACM | [docs/id/level-0-domain.md](docs/id/level-0-domain.md) | [docs/en/level-0-domain.md](docs/en/level-0-domain.md) |
| Level 1 — DynamoDB + Lambda + API Gateway | [docs/id/level-1-dynamodb-lambda-apigw.md](docs/id/level-1-dynamodb-lambda-apigw.md) | [docs/en/level-1-dynamodb-lambda-apigw.md](docs/en/level-1-dynamodb-lambda-apigw.md) |
| Level 2 — + Cognito | [docs/id/level-2-cognito-register.md](docs/id/level-2-cognito-register.md) | [docs/en/level-2-cognito-register.md](docs/en/level-2-cognito-register.md) |
| Level 3 — + SQS, SNS, EventBridge | [docs/id/level-3-sqs-sns-eventbridge.md](docs/id/level-3-sqs-sns-eventbridge.md) | [docs/en/level-3-sqs-sns-eventbridge.md](docs/en/level-3-sqs-sns-eventbridge.md) |
| Level 4 — + ALB + domain | [docs/id/level-4-alb-domain.md](docs/id/level-4-alb-domain.md) | [docs/en/level-4-alb-domain.md](docs/en/level-4-alb-domain.md) |
| Level 5 — Observability + arsitektur | [docs/id/level-5-observability.md](docs/id/level-5-observability.md) | [docs/en/level-5-observability.md](docs/en/level-5-observability.md) |
| Rubrik · Rubric | [docs/id/rubric.md](docs/id/rubric.md) | [docs/en/rubric.md](docs/en/rubric.md) |
| Templat laporan · Report template | [docs/id/report-template.md](docs/id/report-template.md) | [docs/en/report-template.md](docs/en/report-template.md) |
| Troubleshooting & cleanup | [docs/id/troubleshooting.md](docs/id/troubleshooting.md) | [docs/en/troubleshooting.md](docs/en/troubleshooting.md) |

## Isi repositori · Repository layout

```
app/
  frontend/        Situs statis (sudah jadi); ubah hanya config.js   · Static site (ready); edit config.js only
  lambdas/         Kode fungsi Lambda, lengkap (baca dan pahami)      · Complete Lambda code (read and understand it)
    keys.py        Satu-satunya tempat desain kunci tabel             · The only place the table key design lives
    common.py      Log JSON, respons, klaim JWT (disediakan)          · JSON logs, responses, JWT claims (provided)
  tests/           pytest + moto, ditandai level1/level2/level3       · pytest + moto, marked level1/level2/level3
deploy/
  iam/             Policy IAM per fungsi + satu contoh yang BURUK     · Per-function IAM policies + one BAD example
  nginx/           Konfigurasi Nginx (Level 4, /healthz)              · Nginx config (Level 4, /healthz)
  dynamodb/        Templat access pattern, data contoh fiktif         · Access-pattern template, fictional sample data
scripts/           package.sh, seed.py, race_test.py, loadtest.py
docs/id, docs/en   Panduan tugas                                      · Assignment guides
```

Semua data kegiatan adalah **contoh fiktif**. · All event data is **fictional sample data**.

## Menjalankan tes di laptop

Butuh [uv](https://docs.astral.sh/uv/getting-started/installation/). Python 3.12 diunduh otomatis oleh uv jika belum ada. Tes memakai **moto**, yaitu AWS palsu di memori, sehingga **tidak butuh akun AWS** dan tidak ada biaya.

```bash
cd app
uv sync
uv run pytest -m level1                  # hanya tes Level 1
uv run pytest -m "level1 or level2"      # sampai Level 2
uv run pytest                            # semua level
```

Kode sudah lengkap, jadi semua tes harus lulus **tanpa Anda mengubah apa pun**. Jalankan tes sebelum meng-upload kode ke Lambda; tes yang gagal biasanya berarti masalah di lingkungan laptop Anda.

Mencoba tampilan situs di laptop (tanpa AWS, daftar kegiatan akan menampilkan pesan galat sampai API Anda ada):

```bash
cd app/frontend
python3 -m http.server 8080              # buka http://127.0.0.1:8080
```

Uji balapan (*race test*) tanpa akun AWS, terhadap kode aplikasi:

```bash
uv run --project app python scripts/race_test.py --local
```

Ia menembak 50 pendaftaran paralel ke kegiatan berkuota 10 dan harus mencetak `PASS`.

### Pengguna Windows

- Instal uv lewat PowerShell: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`, lalu buka terminal baru.
- Jalankan perintah di **PowerShell**. `package.sh` adalah skrip bash; di Windows jalankan lewat Git Bash atau WSL, atau zip folder `app/lambdas` secara manual sehingga di dalam zip ada folder `lambdas/` di akar.

### Tentang kredensial AWS

Skrip `seed.py` dan `race_test.py` (tanpa `--local`) berjalan di **laptop** Anda dengan kredensial IAM user Anda sendiri (`aws configure` atau `aws login`). Kredensial tidak pernah dimasukkan ke kode, ke `config.js`, ke Lambda, atau ke server EC2. Fungsi Lambda dan EC2 memakai **IAM role**.

## Running the tests on your laptop

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/). uv downloads Python 3.12 automatically if it is missing. The tests use **moto**, an in-memory fake AWS, so they need **no AWS account** and cost nothing.

```bash
cd app
uv sync
uv run pytest -m level1                  # Level 1 tests only
uv run pytest -m "level1 or level2"      # up to Level 2
uv run pytest                            # every level
```

The code is complete, so every test must pass **without you changing anything**. Run the tests before you upload the code to Lambda; a failing test usually means a problem in your laptop environment.

Try the site on your laptop (no AWS needed; the event list shows an error message until your API exists):

```bash
cd app/frontend
python3 -m http.server 8080              # open http://127.0.0.1:8080
```

Run the race test without an AWS account, against the application code:

```bash
uv run --project app python scripts/race_test.py --local
```

It fires 50 parallel registrations at an event with a quota of 10 and must print `PASS`.

### Windows users

- Install uv from PowerShell: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`, then open a new terminal.
- Run the commands in **PowerShell**. `package.sh` is a bash script; on Windows run it from Git Bash or WSL, or zip the `app/lambdas` folder by hand so that the zip has a `lambdas/` folder at its root.

### About AWS credentials

`seed.py` and `race_test.py` (without `--local`) run on **your laptop** with your own IAM user's credentials (`aws configure` or `aws login`). Credentials never go into the code, into `config.js`, into Lambda, or onto an EC2 server. Lambda functions and EC2 use **IAM roles**.
