# Access patterns / Pola akses — `ce-<kelompok>-table`

> Copy this file into your report and fill the empty columns **by reading `app/lambdas/keys.py`**, before you create the table.
> Salin berkas ini ke laporan dan isi kolom kosong **dengan membaca `app/lambdas/keys.py`**, sebelum membuat tabel.

Table contract / Kontrak tabel: PK (S), SK (S); index `GSI1` with GSI1PK (S), GSI1SK (S); on-demand.
Rule: every pattern is answered by **GetItem** or **Query**. A `Scan` is a bug.

| # | Pola akses / Access pattern | Dipanggil oleh | Operasi | PK = ? | SK / kondisi = ? | Index |
|---|---|---|---|---|---|---|
| 1 | Daftar kegiatan mendatang, paling dekat dulu / Upcoming events, soonest first | `GET /events` | | | | |
| 2 | Ambil satu kegiatan / Get one event | `GET /events/{id}` | | | | |
| 3 | Semua pendaftar satu kegiatan / All registrants of one event | reminder | | | | |
| 4 | Kegiatan yang saya ikuti / Events I joined | `GET /me/registrations` | | | | |
| 5 | Apakah saya sudah terdaftar di kegiatan ini? / Am I already registered here? | `POST .../register` | | | | |
| 6 | (tambahan Anda / your own) | | | | | |

## Questions to answer in your report / Pertanyaan untuk laporan

1. Why is the primary key `PK`/`SK` and not just `event_id`?
2. Which pattern forced you to add `GSI1`? What would it cost to answer it without the index?
3. Pattern 5 needs no extra query at all in the provided design. Why? (Hint: what does the registration `Put` do when the item already exists?)
4. What does it cost (reads) to list 50 events with a `Query`, compared with a `Scan` of a table that holds 1,000,000 registrations?
