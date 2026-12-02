# Daftar Aturan Final Kelompok 14 (Margin dan Likuidasi Bybit serta House Rules CrazyMargin 41)

Daftar aturan ini beku sejak Milestone 1 Part 1 dan menjadi acuan Milestone 2. Setiap baris memuat ID aturan, dokumen sumber, tipe (OWL atau non-OWL), lalu pernyataan aturan. Aturan bertanda twist berasal dari house rules fiktif komunitas CrazyMargin 41 (S7) dan dapat berbeda dari pengetahuan umum.

R1 (sumber S1; non-OWL, agregasi): Posisi kontrak yang ditahan hingga tanggal penyelesaian diselesaikan menggunakan harga penyelesaian berupa rata-rata Index Price dalam 30 menit terakhir sebelum waktu kedaluwarsa.

R2 (sumber S1; OWL): Kontrak USDT Expiry diselesaikan pada pukul 08:00 UTC pada tanggal kedaluwarsanya.

R3 (sumber S2; non-OWL, agregasi): Pada mode Cross Margin dan Portfolio Margin, likuidasi terpicu ketika Account Maintenance Margin Rate mencapai 100%.

R4 (sumber S2; OWL): Pada mode Portfolio Margin, pengguna hanya dapat memakai One-Way Mode.

R5 (sumber S3; non-OWL, agregasi): Initial margin suatu posisi adalah position value dibagi leverage.

R6 (sumber S3; non-OWL, agregasi): Pada posisi dengan contract size, average entry price, dan leverage yang sama, estimated fee to close position untuk arah short lebih tinggi daripada arah long.

R7 (sumber S4; non-OWL, agregasi): Bagian nilai posisi yang melewati batas suatu tier dihitung memakai maintenance margin rate tier yang lebih tinggi.

R8 (sumber S4; non-OWL, pengecualian): Maintenance margin dari order yang belum terisi dihitung memakai MMR tier yang ditentukan oleh penjumlahan position value dan order value, bukan perhitungan berjenjang.

R9 (sumber S5; non-OWL, agregasi): Jika tier risk limit posisi berada di atas tier terendah, sistem melakukan partial close dengan mengirim order IOC sebesar selisih antara position value saat ini dan nilai tier margin yang lebih rendah.

R10 (sumber S5; OWL): Jika setelah langkah penanganan posisi tetap tidak memenuhi kebutuhan maintenance margin, sistem melikuidasi dan menutup posisi pada bankruptcy price.

R11 (sumber S5; OWL): Harga yang dipakai sebagai pemicu likuidasi adalah Mark Price, bukan Last Traded Price.

R12 (sumber S6; non-OWL, pengecualian): Position mode suatu simbol ditentukan oleh konfigurasi level symbol; jika tidak ada, level coin; jika tidak ada juga, system default.

R13 (sumber S6; non-OWL, pengecualian): Pada perubahan position mode berbasis settleCoin, simbol yang memiliki posisi atau open order tidak ikut berubah.

R14 (sumber S7; OWL, twist): Status keanggotaan hanya memiliki tiga tingkatan yang saling lepas, yaitu anggota baru, anggota junior, dan anggota senior.

R15 (sumber S7; non-OWL, dunia tertutup, twist): Anggota junior adalah anggota dengan masa keanggotaan 14 hari atau lebih yang belum memenuhi syarat sebagai anggota senior.

R16 (sumber S7; OWL, twist): Setiap anggota baru didampingi oleh tepat satu anggota senior sebagai mentor.

R17 (sumber S7; OWL, twist): Seorang anggota senior dapat mendampingi paling banyak 2 anggota baru pada waktu yang sama.

R18 (sumber S7; OWL, twist): Anggota baru dan anggota junior dilarang memakai leverage di atas 14x pada posisi yang berada di risk limit tier 2 atau lebih tinggi.

R19 (sumber S7; non-OWL, agregasi, twist): Posisi anggota berstatus Crazy jika selisih antara initial margin dan maintenance margin posisi tersebut kurang dari 64,14% initial margin.

R20 (sumber S7; non-OWL, pengecualian, twist): Anggota wajib menutup posisi kontrak USDT Expiry paling lambat 41 menit sebelum waktu settlement, kecuali ketua komunitas memberi izin tertulis.
