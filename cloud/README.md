# Naik ke Cloud (GCP)

Struktur project ini sengaja dibuat portabel: seluruh konfigurasi koneksi
dibaca dari environment variable `PG*` dan `CMAPSS_*` (lihat `src/config.py`),
jadi kode pipeline tidak berubah saat pindah dari laptop ke cloud. Ada dua
pola deployment yang didukung.

## Pola A: tetap PostgreSQL, Airflow diganti Cloud Composer

1. Buat Cloud SQL for PostgreSQL 16, database `cmapss_wh`.
2. Dorong image pipeline ke Artifact Registry:

   ```bash
   gcloud builds submit --tag REGION-docker.pkg.dev/PROJECT/cmapss/pipeline:latest
   ```

3. Buat environment Cloud Composer 2, unggah `dags/cmapss_pipeline_dag.py`
   ke bucket DAG environment tersebut, dan set environment variable berikut
   di Composer: `PGHOST` (IP Cloud SQL atau konektor), `PGPORT=5432`,
   `PGDATABASE=cmapss_wh`, `PGUSER`, `PGPASSWORD` (ambil dari Secret Manager).
4. Folder `src/` dan `sql/` perlu tersedia bagi worker Composer: cara paling
   sederhana adalah membuild image kustom Composer dari Dockerfile project
   ini, atau menyalin keduanya ke bucket DAG dan menambahkan path-nya ke
   `PYTHONPATH` lewat `AIRFLOW__CORE__DAGS_FOLDER` struktur paket.

## Pola B: warehouse diganti BigQuery

Untuk volume jauh lebih besar, lapisan warehouse bisa dipindah ke BigQuery:

1. Buat dataset `cmapss_wh`.
2. Jalankan `cloud/bigquery_ddl.sql` untuk membuat tabel dimensi dan fakta
   dengan partisi `dataset, split` dan clustering `unit, cycle`.
3. Tahap load berubah dari psycopg2 menjadi `pandas.to_gbq` atau job load
   dari Parquet bronze di Cloud Storage. Tahap ingest, validate, dan
   transform tidak berubah sama sekali, karena ketiganya bekerja di
   DataFrame dan Parquet.
4. Orkestrasi bisa tetap memakai DAG yang sama di Cloud Composer, dengan
   task `load_staging` dan `build_warehouse` menunjuk ke BigQuery.

## Catatan biaya dan skala

FD001 hanya 33.727 baris, jadi kedua pola di atas jauh di atas kebutuhan
data contoh ini. Nilai portabilitasnya terasa saat subset FD002 sampai FD004
dan data telemetri produksi yang sesungguhnya ikut dimuat: pola staging,
pemeriksaan kualitas data, dan skema bintangnya tidak perlu didesain ulang.
