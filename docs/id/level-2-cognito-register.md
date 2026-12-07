# Level 2 — Cognito, pendaftaran aman, dan domain API

> 🇬🇧 English version: [../en/level-2-cognito-register.md](../en/level-2-cognito-register.md)

**Prasyarat:** Level 1 sudah berjalan, dan [Level 0](level-0-domain.md) selesai: hosted zone aktif dan sertifikat ACM berstatus *Issued*.

**Tujuan:** hanya pengguna yang login yang bisa mendaftar, hanya `panitia` yang bisa membuat kegiatan, dan **kuota tidak pernah terlampaui** walau 50 orang menekan tombol daftar bersamaan. API kini dilayani di `https://api.<domain>`.

```
   Browser ──login──▶ Cognito user pool ──JWT (ID token)──▶ Browser
      │
      └─ Authorization: Bearer <JWT> ─▶ API Gateway ──JWT authorizer (cek tanda tangan,
                                            │          issuer, audience, kedaluwarsa)
                                            ├─▶ Lambda events    (POST /events: wajib grup panitia)
                                            └─▶ Lambda register ─▶ DynamoDB
                                                  TransactWriteItems:
                                                    ① seat +1  jika registered < quota
                                                    ② simpan pendaftaran jika belum ada
   https://api.<domain> ──Route 53 alias──▶ API Gateway custom domain (sertifikat ACM)
```

---

## Langkah 1 — Baca kode pendaftaran dan buktikan lewat tes

Kode sudah disediakan. Bacalah:

1. [`keys.py`](../../app/lambdas/keys.py): `registration_key`, `registration_item_keys`, `user_registrations_query`.
2. [`register.py`](../../app/lambdas/register.py): `register()` dan `my_registrations()`. Bagian terpenting adalah **satu transaksi** yang menjaga dua hal sekaligus (kuota dan anti-dobel). Anda harus bisa menuliskan kedua kondisinya di laporan dan menjelaskan mengapa jumlah seat tidak mungkin melebihi kuota.
3. [`events.py`](../../app/lambdas/events.py): pemeriksaan grup pada `create_event` ketika `REQUIRE_AUTH=true`.

```bash
cd app && uv run pytest -m "level1 or level2" && cd ..
uv run --project app python scripts/race_test.py --local      # harus mencetak PASS
```

`race_test.py --local` menembak 50 pendaftaran paralel ke kegiatan berkuota 10.

**Eksperimen (disarankan, 5 menit):** di `register.py`, ganti sementara kondisi `"attribute_exists(PK) AND #reg < #quota"` menjadi `"attribute_exists(PK) AND (#reg < #quota OR #reg >= #quota)"` (artinya: kuota tidak lagi diperiksa), lalu jalankan `race_test.py --local` lagi. Anda akan melihat `FAIL: oversold!`. Kembalikan perubahan itu, jalankan lagi sampai `PASS`, dan catat di laporan mengapa pemeriksaan di *database* berhasil sedangkan "baca jumlah dulu, bandingkan di Python" tidak.

## Langkah 2 — Cognito user pool

**Cognito → User pools → Create user pool**:

- Application type: **Single-page application (SPA)**. Name your application: `ce-<kelompok>-web`.
- Options for sign-in identifiers: **Email**. Self-registration: aktif.
- Required attributes: `email`. MFA: **No MFA** (hanya untuk tugas; produksi sebaiknya MFA).
- Email delivery: bawaan Cognito (cukup untuk tugas; ada batas kirim harian).
- Nama user pool: `ce-<kelompok>-users`. Tag `project = ce-<kelompok>`.

Setelah dibuat:

1. **App clients → `ce-<kelompok>-web` → Edit**: pada *Authentication flows* pastikan **`ALLOW_USER_PASSWORD_AUTH`** dicentang (frontend ini memanggil Cognito langsung tanpa SDK, jadi butuh alur itu). Pastikan app client **tanpa client secret**. Catat **Client ID**.
2. **Groups → Create group**: `panitia` dan `peserta`.
3. Catat **User pool ID** (bentuk: `ap-southeast-3_AbCdEf123`).

## Langkah 3 — JWT authorizer di API Gateway

**API Gateway → API Anda → Authorization → Manage authorizers → Create**:

- Authorizer type: **JWT**. Name: `ce-<kelompok>-cognito`.
- Identity source: `$request.header.Authorization`
- Issuer URL: `https://cognito-idp.ap-southeast-3.amazonaws.com/<USER_POOL_ID>`
- Audience: Client ID dari Langkah 2.

Lalu **Attach authorizer to routes**: lampirkan ke `POST /events`. (Rute lain yang butuh login dibuat di Langkah 4.) `GET /events`, `GET /events/{id}`, dan `GET /status` **tetap publik**.

## Langkah 4 — Fungsi `register` dan rute baru

1. Role baru `ce-<kelompok>-register-role`: `AWSLambdaBasicExecutionRole` + inline policy [`register-role-policy.json`](../../deploy/iam/register-role-policy.json). **Hapus dulu statement `LEVEL3_SendRegistrationMessage`** (antrean belum ada; izin baru ditambah di Level 3).
2. Fungsi `ce-<kelompok>-register`: Python 3.12, handler `lambdas.register.handler`, timeout 10 detik, environment `TABLE_NAME` dan `GROUP_NAME`. Upload ulang `build/ce-lambdas.zip` (jalankan `bash scripts/package.sh` lagi). Atur retensi log 1 week.
3. Perbarui fungsi lain (upload zip baru ke semuanya):
   - `ce-<kelompok>-events`: tambah environment `REQUIRE_AUTH=true`.
   - `ce-<kelompok>-status`: tambah environment `USER_POOL_ID=<USER_POOL_ID>` (agar `/status` menunjukkan Level 2).
4. Tambah rute di API, keduanya **dengan authorizer** `ce-<kelompok>-cognito`:
   - `POST /events/{id}/register` → `ce-<kelompok>-register`
   - `GET /me/registrations` → `ce-<kelompok>-register`

## Langkah 5 — Uji dengan token sungguhan

Buat dua pengguna uji: satu `peserta`, satu `panitia`. Memakai AWS CLI dari laptop:

```bash
POOL=ap-southeast-3_AbCdEf123 ; CLIENT=xxxxxxxxxxxxxxxxxxxxxxxxxx ; R=ap-southeast-3
for U in panitia1@contoh.id peserta1@contoh.id; do
  aws cognito-idp sign-up --region $R --client-id $CLIENT --username $U --password 'Contoh-Passw0rd!' \
      --user-attributes Name=email,Value=$U
  aws cognito-idp admin-confirm-sign-up --region $R --user-pool-id $POOL --username $U
done
aws cognito-idp admin-add-user-to-group --region $R --user-pool-id $POOL --username panitia1@contoh.id --group-name panitia
aws cognito-idp admin-add-user-to-group --region $R --user-pool-id $POOL --username peserta1@contoh.id --group-name peserta
```

Ambil token (**Jangan menempel token ke laporan atau screenshot**; token itu kunci akses sementara):

```bash
token() { aws cognito-idp initiate-auth --region $R --client-id $CLIENT --auth-flow USER_PASSWORD_AUTH \
          --auth-parameters USERNAME=$1,PASSWORD='Contoh-Passw0rd!' --query 'AuthenticationResult.IdToken' --output text; }
PANITIA=$(token panitia1@contoh.id) ; PESERTA=$(token peserta1@contoh.id)
```

Tabel hasil yang harus Anda dapatkan:

| Perintah | Hasil |
|---|---|
| `POST /events` tanpa token | 401 |
| `POST /events` dengan `$PESERTA` | 403 (dari Lambda Anda) |
| `POST /events` dengan `$PANITIA` | 201 |
| `POST /events/e-102/register` dengan `$PESERTA` | 201 |
| ulangi perintah di atas | 409 `already_registered` |
| `GET /me/registrations` dengan `$PESERTA` | daftar berisi satu kegiatan |

Contoh: `curl -s -X POST $API/events/e-102/register -H "authorization: Bearer $PESERTA"`.

> Jika `panitia` tetap mendapat 403: token dibuat **sebelum** pengguna dimasukkan ke grup, sehingga belum memuat klaim `cognito:groups`. Ambil token baru setelah menambahkan ke grup.

Coba juga dari frontend: isi `COGNITO_CLIENT_ID` di `config.js`, jalankan server lokal, daftar akun (kode verifikasi dikirim ke email), masuk, lalu daftar ke satu kegiatan.

## Langkah 6 — Uji balapan di AWS

Anda sudah lulus `race_test.py --local`. Sekarang uji fungsi sungguhan, dari laptop. **Jalankan sebelum Level 3 aktif**:

```bash
uv run --project app python scripts/race_test.py \
    --function ce-<kelompok>-register --table ce-<kelompok>-table --region ap-southeast-3
```

Skrip membuat kegiatan sementara berkuota 10, memanggil fungsi `register` 50 kali **paralel** dengan 50 identitas palsu (ini melewati API Gateway dan Cognito dengan sengaja, agar yang diuji adalah *conditional write* Anda), lalu memeriksa bahwa tepat 10 berhasil. Layar harus menutup dengan `PASS`. Catat juga baris log `registration_rejected_quota` di CloudWatch: 40 baris untuk satu uji.

## Langkah 7 — Domain API: `api.<domain>`

1. **API Gateway → Custom domain names → Create**: Domain name `api.<domain>`; TLS 1.2; **ACM certificate**: pilih sertifikat Level 0 (harus di region Jakarta dan berstatus *Issued*). Create.
2. Pada custom domain tersebut → **API mappings → Configure API mappings → Add new mapping**: API `ce-<kelompok>-api`, Stage `$default`, Path kosong. Save.
3. Catat **API Gateway domain name** (bentuk `d-xxxx.execute-api.ap-southeast-3.amazonaws.com`).
4. **Route 53 → hosted zone Anda → Create record**: nama `api`, tipe **A**, **Alias** aktif → *Alias to API Gateway API* → region Jakarta → pilih domain di atas.
5. Uji: `curl -s https://api.<domain>/status`.

Setelah berhasil:

- **CORS:** ubah *Allow-Origin* menjadi `https://app.<domain>` (hapus `http://127.0.0.1:8080` bila tidak lagi dipakai).
- **Throttling:** API → **Stages → `$default` → Edit**: *Default route throttling* rate **50** (permintaan/detik), burst **100**. Untuk rute `POST /events/{id}/register` (*Route-level throttling*): rate **20**, burst **40**.
- Opsional (disarankan): **API → Settings → Disable default endpoint** agar API hanya bisa diakses lewat domain Anda.
- Perbarui `API_BASE` di `config.js` menjadi `https://api.<domain>`.

`https://api.<domain>/status` harus menampilkan `"api_level": 2`.

## Latihan "rusakkan lalu perbaiki"

1. Di API Gateway, ubah **Audience** authorizer menjadi nilai sembarang. Panggil `POST /events/e-102/register` dengan token yang tadinya valid. Apa responsnya, dan dari mana Anda tahu penyebabnya? (Petunjuk: kali ini penyebabnya **bukan** di log Lambda. Mengapa?)
2. Kembalikan, lalu buka frontend dengan CORS yang salah (hapus `Authorization` dari *Allow-Headers*) dan lihat konsol browser. Jelaskan di laporan mengapa `curl` berhasil tetapi browser gagal.

---

## Bukti (untuk laporan)

- [ ] Hasil `uv run pytest -m "level1 or level2"` dan `race_test.py --local` (PASS)
- [ ] User pool, app client (tanpa secret, alur `USER_PASSWORD_AUTH`), dan kedua grup
- [ ] Konfigurasi JWT authorizer (issuer dan audience) serta rute yang dilindungi
- [ ] Tabel hasil uji 401 / 403 / 201 / 409 / `me/registrations` (**tanpa token terlihat**)
- [ ] Hasil `race_test.py` terhadap fungsi di AWS (PASS) dan baris log `registration_rejected_quota`
- [ ] Item kegiatan di DynamoDB dengan `registered` sama dengan `quota`
- [ ] Custom domain, API mapping, record Route 53, dan hasil `curl https://api.<domain>/status`
- [ ] Pengaturan CORS dan throttling

## Pertanyaan

1. Mengapa mengecek kuota dengan `if registered < quota:` di kode Python tidak aman, walau tes lokal Anda lulus satu per satu? Jelaskan urutan kejadian dua permintaan yang berjalan bersamaan.
2. JWT authorizer memeriksa tanda tangan, issuer, audience, dan masa berlaku. Apa yang **tidak** diperiksanya, sehingga Lambda masih perlu memeriksa grup `panitia` sendiri?
3. Apa beda ID token dan access token pada Cognito, dan mengapa frontend ini mengirim ID token? Apa risikonya menyimpan token di `sessionStorage`?
4. `TransactWriteItems` memakai dua item sekaligus. Apa yang terjadi pada seat counter jika `Put` pendaftaran gagal karena duplikat? Mengapa ini berbeda dengan dua panggilan terpisah `UpdateItem` lalu `PutItem`?

➡️ Berikutnya: [Level 3 — SQS, SNS, dan EventBridge](level-3-sqs-sns-eventbridge.md)
