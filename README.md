# Indonesia COVID-19 Analytics Dashboard

Dashboard analitik kesehatan masyarakat Indonesia berbasis **Streamlit + Plotly**, dibuat untuk tugas mata kuliah *Visualisasi Data*.
Seluruh angka dihitung dari dataset yang dilampirkan (tanpa data dummy).

## Tujuan
Menyajikan gambaran pandemi COVID-19 di Indonesia (1 Mar 2020 – 15 Sep 2022) secara interaktif: KPI, tren harian, perbandingan
provinsi dengan peta, deteksi periode lonjakan, analisis korelasi, dan eksplorasi data beserta laporan kualitas data.

## Sumber dataset
`covid_19_indonesia_time_series_all.csv` (31.822 baris × 38 kolom): 30.893 baris tingkat provinsi (34 provinsi) dan 929 baris nasional.
File mentah disimpan **tanpa perubahan** di `data/raw/`. Peta memakai GeoJSON batas provinsi (`assets/indonesia_provinces.geojson`,
34 provinsi berkode BPS, disederhanakan dari repositori terbuka `ans-4175/peta-indonesia-geojson`) dan dicocokkan dengan nama provinsi dataset.
Kecocokan diverifikasi otomatis: koordinat tiap provinsi pada dataset harus berada dekat poligonnya (`tests/test_data.py`).

## Struktur folder
```
INDONESIA-COVID-DASHBOARD/
├── app.py                  # entry point: navigasi, sidebar, filter global
├── requirements.txt
├── .streamlit/config.toml  # tema (navy/teal)
├── data/
│   ├── raw/                # dataset asli (tidak diubah)
│   └── processed/          # covid_clean.csv, covid_national.csv, data_quality_report.csv, anomaly_log.csv, audit_summary.json
├── pages/                  # 1_Overview ... 5_Data_Explorer
├── utils/                  # config, data_loader, data_processing, data_validation, analytics, visualization, insights, ui, formatting
├── assets/                 # style.css, logo.png, indonesia_provinces.geojson
├── scripts/preprocess.py   # menjalankan preprocessing dari CLI
└── tests/                  # test_data.py, test_processing.py (pytest)
```

## Instalasi
```bash
python -m venv venv
venv\Scripts\activate          # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
```

## Preprocessing
```bash
python scripts/preprocess.py
```
Hasil sudah disertakan di `data/processed/`. Jika berkas tersebut dihapus, aplikasi menjalankan preprocessing otomatis saat dibuka.
Dataset mentah (`data/raw/covid_19_indonesia_time_series_all.csv`) harus ada; ekstrak dari ZIP bila perlu.

## Menjalankan aplikasi
```bash
streamlit run app.py
```
Tes otomatis: `python -m pytest tests -q`

## Halaman
1. **Overview** — 6 KPI (Total Kasus, Kematian, Sembuh, Kasus Aktif, Recovery Rate, CFR), tren kasus/kematian/sembuh, 10 provinsi teratas, insight otomatis, ringkasan kondisi data, validasi nasional vs provinsi.
2. **Provincial Analysis** — peta choropleth (indikator dipilih, opsi skala log), peringkat, perbandingan kasus/kematian/sembuh, tabel antarprovinsi.
3. **Time Series** — tren harian + rata-rata 7 hari, kumulatif, perbandingan provinsi, deteksi periode lonjakan, puncak per provinsi.
4. **Correlation & Analytics** — heatmap, scatter, bubble; 5 pasangan variabel dengan Spearman & Pearson, n, p-value, interpretasi.
5. **Data Explorer** — tabel interaktif (cari, urut, paginasi), unduh CSV, laporan kualitas, anomali, missing value, cakupan tanggal.

**Filter global (sidebar):** rentang tanggal, pulau, provinsi, indikator, format angka, dan tombol *Reset Filter*. Semua KPI, grafik, tabel, dan insight mengikuti filter.

## Temuan audit data (dari berkas asli)
- Tidak ada baris duplikat; tidak ada tanggal yang hilang di dalam rentang tiap provinsi; kumulatif tidak pernah turun.
- **Cakupan:** 41 tanggal tidak mencakup 34 provinsi: 40 tanggal awal (provinsi baru muncul saat pertama punya baris) dan **15 Sep 2022 (hanya 32 provinsi; Gorontalo dan Sulawesi Barat berakhir 14 Sep)**. Tidak diisi nol.
- **Anomali (dipertahankan, ditandai):** 288 baris Total Sembuh > Total Kasus, 43 baris Total Kematian > Total Kasus, 479 baris Total Kasus Aktif negatif, 12.696 baris Kasus Aktif Baru negatif (revisi pencatatan).
- `Case Fatality Rate` dan `Case Recovered Rate` berupa teks "%": dikonversi dan **dihitung ulang** dari kumulatif; nilai tak valid menjadi kosong.
- **Nasional ≠ jumlah provinsi:** pada 15 Sep 2022 total kasus nasional 6.402.686 vs 6.397.357 jumlah provinsi (selisih 5.329; 0,08%); rata-rata selisih absolut kasus baru harian ±88. Karena itu data nasional tidak dicampur dengan provinsi dan hanya dipakai sebagai pembanding.
- Missing struktural: `City or Regency` (100% kosong), kolom wilayah pada baris nasional, `Special Status`; `Growth Factor` kosong ±6–11% (penyebab pasti tidak dapat dipastikan, tidak diimputasi).

## Metodologi & insight
- **KPI/kumulatif:** observasi terakhir yang valid per provinsi pada atau sebelum tanggal akhir (as-of), dijumlahkan antarprovinsi — tidak pernah menjumlahkan kumulatif antarhari. Provinsi yang tidak melapor pada tanggal akhir memakai nilai terakhirnya dan diberi catatan.
- **Indikator "periode"** (kasus/kematian baru) = jumlah harian pada rentang tanggal; selisih kecil terhadap kumulatif muncul karena observasi pertama provinsi sudah memuat kumulatif awal.
- **Rasio** = Total Kematian (atau Sembuh) ÷ Total Kasus × 100; kosong bila penyebut 0 atau pembilang > penyebut. Perbandingan CFR antarprovinsi pada insight hanya untuk provinsi dengan ≥ 1.000 kasus.
- **Periode lonjakan:** puncak lokal pada rata-rata bergerak 7 hari (prominence ≥ 15% dari puncak tertinggi, jarak ≥ 30 hari); batas periode saat rata-rata turun ke 50% puncaknya (parameter dapat diubah). Ini deskripsi pola data, bukan penetapan resmi "gelombang".
- **Korelasi:** Spearman disarankan (data timpang, n = 34, ada pencilan seperti DKI Jakarta); Pearson tersedia. Korelasi ≠ kausalitas; p-value pada data provinsi-hari terlalu optimistis karena observasi saling berkaitan.

## Keterbatasan
- Total harian pada tanggal dengan cakupan tidak lengkap dapat tampak lebih rendah karena cakupan, bukan tren.
- Anomali awal pandemi (Sembuh > Kasus) memengaruhi rasio pada rentang awal; ditandai dan dikosongkan, bukan diperbaiki.
- Dataset berhenti 15/16 Sep 2022; tidak ada metadata penyebab revisi pencatatan.
- Hanya tampilan di browser; font Inter dimuat dari Google Fonts (ada cadangan font sistem bila offline). Peta tidak memerlukan koneksi tile.
