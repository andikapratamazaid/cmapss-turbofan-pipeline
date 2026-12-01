# C-MAPSS Turbofan Telemetry Pipeline

Pipeline *data engineering* ujung ke ujung untuk telemetri mesin jet turbofan dari dataset **NASA C-MAPSS FD001**: 100 mesin dilatih sampai rusak, setiap siklus operasi dibaca oleh 21 sensor (temperatur, tekanan, getaran, kecepatan putaran). Pipeline mengambil data mentah dari berkas teks NASA, memeriksanya, menghitung label *Remaining Useful Life* (RUL) dan fitur *rolling*, lalu memuatnya ke *data warehouse* PostgreSQL berarsitektur *star schema*, siap untuk pemodelan *predictive maintenance*.

**Stack:** Python · Apache Airflow · PostgreSQL · Docker Compose · Parquet · pytest · siap GCP (Composer / Cloud SQL / BigQuery)

## Arsitektur

```mermaid
flowchart LR
    A["Berkas teks NASA<br/>train / test / RUL FD001"] --> B["Ingest<br/>src/ingest.py<br/>bronze Parquet + md5"]
    B --> C["Validate<br/>src/validate.py<br/>6 pemeriksaan per split"]
    C --> D["Transform<br/>src/transform.py<br/>label RUL + rolling 10 siklus"]
    D --> E["Load staging<br/>stg_telemetry, stg_features"]
    E --> F["Warehouse PostgreSQL<br/>dim_engine, dim_sensor<br/>fact_telemetry, fact_cycle_features"]
    F --> G["Marts<br/>mart_rul_training<br/>mart_engine_health"]
    H["Airflow DAG<br/>cmapss_pipeline, harian 02.00"] -.mengorkestrasi.-> B
```

Prinsipnya: setiap tahap adalah modul Python yang bisa jalan sendiri, Airflow hanya mengorkestrasi urutannya. Menjalankan `python -m src.run_pipeline` dan menjalankan DAG menghasilkan hal yang persis sama.

## Hasil run nyata (FD001, 1 Desember 2026)

Pipeline dijalankan ujung ke ujung terhadap PostgreSQL 16 dan seluruh angka di bawah ini dibaca kembali dari warehouse hasil run tersebut, bukan angka perkiraan.

| Tahap | Hasil |
|---|---|
| Ingest train | 20.631 baris, 100 mesin |
| Ingest test | 13.096 baris, 100 mesin |
| Pemeriksaan kualitas data | 12 dari 12 lolos (6 per split, termasuk 0 duplikat, 0 null, siklus monoton per mesin) |
| Umur mesin train | 128 sampai 362 siklus, rata-rata 206 |
| Umur teramati mesin test | 31 sampai 303 siklus, rata-rata 131 |
| Label RUL train | 0 sampai 361, rata-rata 107,8; 8.131 baris (39,4 persen) terkena cap 125 |
| `wh.fact_telemetry` | 33.727 baris |
| `wh.fact_cycle_features` | 33.727 baris, 42 kolom fitur rolling |
| `wh.mart_rul_training` | 20.631 baris |
| `wh.mart_engine_health` | 200 baris (train + test) |
| Unit test | 9 lolos (pytest) |

Dua pemeriksaan silang yang membuktikan labelnya benar:

1. **RUL test cocok dengan berkas resmi NASA.** Nilai `rul_at_last_cycle` di `mart_engine_health` untuk 100 mesin test sama persis dengan berkas `RUL_FD001.txt` dari NASA.
2. **Sensor yang paling bergeser masuk akal secara fisik.** Dari 5 sensor yang dipantau pergeserannya (rata-rata 10 siklus terakhir vs 10 siklus pertama), sensor dominan pada 85 dari 100 mesin train adalah `s_4` (T50, temperatur keluaran LPT, naik sekitar 1,8 sampai 2,4 persen pada mesin berumur panjang) dan pada 15 mesin sisanya `s_11` (Ps30, tekanan statis HPC). Temperatur gas buang yang naik memang tanda degradasi turbofan yang paling dikenal.

![Degradasi sensor menjelang mesin rusak](assets/sensor_degradation.png)

![Distribusi umur mesin dan label RUL](assets/life_rul_distribution.png)

Kedua grafik dibuat dari data warehouse hasil run di atas.

## Isi warehouse

| Tabel | Isi |
|---|---|
| `wh.dim_engine` | Satu baris per mesin per split: total siklus, RUL maksimum |
| `wh.dim_sensor` | 21 sensor dengan simbol, deskripsi, dan satuan resmi NASA |
| `wh.fact_telemetry` | Satu baris per mesin per siklus: 3 setting, 21 sensor, RUL, RUL capped |
| `wh.fact_cycle_features` | Fitur rolling rata-rata dan simpangan baku 10 siklus untuk 21 sensor |
| `wh.mart_rul_training` | Data train berlabel RUL, siap digabung dengan fitur untuk melatih model |
| `wh.mart_engine_health` | Kesehatan per mesin: total siklus, RUL di siklus terakhir, persen pergeseran 5 sensor pantauan, sensor paling dominan bergeser |
| `wh.dq_results` | Riwayat hasil pemeriksaan kualitas data setiap run |

## Cara menjalankan

### Dengan Docker (cara utama)

```bash
docker compose up          # warehouse + Airflow (UI di http://localhost:8080, admin/admin)
docker compose run --rm pipeline   # jalan sekali tembak tanpa Airflow
```

DAG `cmapss_pipeline` terjadwal harian pukul 02.00 dan bisa dipicu manual dari UI. Pipeline bersifat *idempotent*: menjalankan ulang menghasilkan isi warehouse yang sama.

### Tanpa Docker (PostgreSQL lokal)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
createdb cmapss_wh
PGHOST=127.0.0.1 PGPORT=5432 PGDATABASE=cmapss_wh python -m src.run_pipeline
python -m pytest tests/ -q
```

Koneksi dibaca dari environment variable `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` (lihat `src/config.py`), jadi tidak ada kredensial yang tertulis di kode.

## Struktur repo

```
dags/        DAG Airflow cmapss_pipeline
src/         ingest.py, validate.py, transform.py, load.py, run_pipeline.py, config.py
sql/         01_schema.sql (DDL warehouse), 02_marts.sql (isi fakta dan mart)
tests/       unit test transformasi RUL, fitur rolling, dan pemeriksaan kualitas data
cloud/       panduan GCP (Composer, Cloud SQL, Artifact Registry) + DDL varian BigQuery
data/raw/    berkas FD001 dari NASA (train, test, RUL)
assets/      grafik hasil run untuk README ini
outputs/     run_summary.json dari run terakhir
```

## Tentang data

Dataset C-MAPSS dibuat oleh NASA Ames Prognostics Center of Excellence (A. Saxena dan K. Goebel, 2008) dan berkasnya diambil dari repositori data PHM NASA. Subset FD001 adalah kondisi operasi tunggal di level permukaan laut dengan satu mode kerusakan (degradasi HPC). Struktur pipeline mendukung FD002 sampai FD004 tanpa perubahan kode, cukup ganti environment `CMAPSS_DATASET`.

Dua keputusan desain yang disengaja:

- **RUL dibatasi pada 125.** Pada awal hidupnya mesin sehat hampir tidak menunjukkan perubahan sensor, jadi label RUL yang sangat besar lebih banyak berisi derau daripada sinyal. Nilai asli tetap disimpan di kolom `rul`, nilai terbatas di `rul_capped`.
- **Fitur rolling tidak pernah melintasi mesin.** Rata-rata dan simpangan baku jendela 10 siklus dihitung per mesin, dan test membuktikan tidak ada kebocoran antar mesin.

## Batasan yang jujur

- Run verifikasi di lingkungan pembangunan ini memakai PostgreSQL 16 lokal dan pemanggilan `run_pipeline` sekali tembak. Berkas `docker-compose.yml` dan DAG disediakan dan DAG-nya divalidasi dengan Airflow 2.10.5, tetapi tumpukan Docker penuh tidak dijalankan di lingkungan ini karena Docker tidak tersedia di dalamnya.
- Varian cloud di folder `cloud/` adalah konfigurasi dan panduan yang siap dijalankan di akun GCP sendiri, belum pernah dideploy.
- Pipeline ini berhenti di warehouse dan mart. Melatih model RUL adalah langkah berikutnya yang wajar, dan `mart_rul_training` plus `fact_cycle_features` memang disiapkan untuk itu.
