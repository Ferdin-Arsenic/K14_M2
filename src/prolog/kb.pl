:- use_module(library(lists)).
:- use_module(library(apply)).

:- dynamic triple/3.
:- discontiguous aturan/3.

% BAGIAN A - Fakta Statistik dan Helper

% tier_tabel(Id, Nomor, BatasAtas, MMR dalam basis poin (1/10000), Deduction)
tier_tabel(tier1, 1, 100000, 200, 0).
tier_tabel(tier2, 2, 200000, 250, 500).
tier_tabel(tier3, 3, 300000, 300, 1500).
tier_tabel(tier4, 4, 400000, 350, 3000).
tier_tabel(tier5, 5, 500000, 400, 5000).

% Seluruh kontrak USDT diselesaikan dalam koin usdt.
koin_produk(_, usdt).

% shortcut
tier_nilai(V, T) :- tier_tabel(T, _, Atas, _, _), V =< Atas, !.

batas_bawah(1, 0) :- !.
batas_bawah(N, B) :- N1 is N - 1, tier_tabel(_, N1, B, _, _).

mmr_tier(T, R) :- tier_tabel(T, _, _, Bp, _), R is Bp rdiv 10000.

% bagian nilai posisi yang jatuh di dalam satu tier, dikali MMR tier itu (R7)
bagian_mm(V, B) :-
    tier_tabel(_, N, Atas, Bp, _),
    batas_bawah(N, Bawah),
    V > Bawah,
    Sisa is min(V, Atas) - Bawah,
    B is Sisa * Bp rdiv 10000.

% ambang Crazy 
ambang_crazy(IM, A) :- A is IM * 6414 rdiv 10000.

angka(S, P, V) :- triple(S, P, X), number(X), V is rationalize(X).

jumlah_rata(Xs, H) :-
    sum_list(Xs, S0), length(Xs, N), N > 0,
    S is rationalize(S0), H is S rdiv N.

% waktu(Tahun, Bulan, Hari, Jam, Menit) dalam UTC
waktu_stamp(waktu(Y, M, D, H, Mi), S) :-
    date_time_stamp(date(Y, M, D, H, Mi, 0, 0, -, -), S0),
    S is round(S0).

geser_menit(W, Delta, W2) :-
    waktu_stamp(W, S),
    S2 is S + Delta * 60,
    stamp_date_time(S2, date(Y, M, D, H, Mi, _, _, _, _), 'UTC'),
    W2 = waktu(Y, M, D, H, Mi).

lebih_dari(W1, W2) :- waktu_stamp(W1, S1), waktu_stamp(W2, S2), S1 > S2.

% jendela setengah terbuka [Awal, Akhir)
dalam_jendela(W, Awal, Akhir) :-
    waktu_stamp(W, S), waktu_stamp(Awal, A), waktu_stamp(Akhir, B),
    S >= A, S < B.

% BAGIAN B - Aturan Domain: aturan(IdAturan, Kepala, Badan)

% Hierarki kelas dasar (turunan OWL)
aturan(r5, posisi(P), triple(P, rdf_type, posisi)).
aturan(r5, posisi(P), posisi_long(P)).
aturan(r5, posisi(P), posisi_short(P)).
aturan(r6, posisi_long(P), triple(P, rdf_type, posisi_long)).
aturan(r6, posisi_short(P), triple(P, rdf_type, posisi_short)).

aturan(r2, produk(S), triple(S, rdf_type, produk)).
aturan(r2, produk(S), kontrak_usdt_perpetual(S)).
aturan(r2, produk(S), kontrak_usdt_expiry(S)).
aturan(r2, kontrak_usdt_perpetual(S), triple(S, rdf_type, kontrak_usdt_perpetual)).
aturan(r2, kontrak_usdt_expiry(S), triple(S, rdf_type, kontrak_usdt_expiry)).

aturan(r8, order(O), triple(O, rdf_type, order)).
aturan(r8, order(O), order_terbuka(O)).
aturan(r8, order(O), order_ioc(O)).
aturan(r8, order_terbuka(O), triple(O, rdf_type, order_terbuka)).
aturan(r9, order_ioc(O), triple(O, rdf_type, order_ioc)).

aturan(r3, mode_margin(M), triple(M, rdf_type, mode_margin)).
aturan(r3, mode_margin(M), cross_margin(M)).
aturan(r3, mode_margin(M), isolated_margin(M)).
aturan(r3, mode_margin(M), portfolio_margin(M)).
aturan(r3, cross_margin(M), triple(M, rdf_type, cross_margin)).
aturan(r11, isolated_margin(M), triple(M, rdf_type, isolated_margin)).
aturan(r4, portfolio_margin(M), triple(M, rdf_type, portfolio_margin)).

aturan(r3, akun(A), triple(A, rdf_type, akun)).
aturan(r3, akun(A), akun_cross_margin(A)).
aturan(r3, akun(A), akun_isolated_margin(A)).
aturan(r3, akun(A), akun_portfolio_margin(A)).
aturan(r3, akun_cross_margin(A), (triple(A, memakai_mode_margin, M), cross_margin(M))).
aturan(r11, akun_isolated_margin(A), (triple(A, memakai_mode_margin, M), isolated_margin(M))).
aturan(r4, akun_portfolio_margin(A), (triple(A, memakai_mode_margin, M), portfolio_margin(M))).

% rantai properti: dimiliki_anggota o memiliki_akun o memakai_mode_margin => mengikuti_mode_margin
aturan(r11, mengikuti_mode_margin(P, M),
       (triple(P, dimiliki_anggota, A), triple(A, memiliki_akun, K), triple(K, memakai_mode_margin, M))).
aturan(r3, posisi_akun(P, K), (triple(P, dimiliki_anggota, A), triple(A, memiliki_akun, K))).

% R1, R2: settlement kontrak USDT Expiry
aturan(r2, waktu_settlement(K, waktu(Y, M, D, 8, 0)),
       (kontrak_usdt_expiry(K), triple(K, tanggal_kedaluwarsa, date(Y, M, D)))).
aturan(r2, posisi_usdt_expiry(P), (triple(P, memakai_produk, K), kontrak_usdt_expiry(K))).

aturan(r1, jendela_settlement(P, Awal, Akhir),
       (posisi_usdt_expiry(P), triple(P, ditahan_hingga_kedaluwarsa_input, true),
        triple(P, memakai_produk, K), waktu_settlement(K, Akhir), geser_menit(Akhir, -30, Awal))).
aturan(r1, harga_settlement(P, H),
       (jendela_settlement(P, Awal, Akhir), triple(P, memakai_produk, K),
        findall(X, (triple(K, sampel_index_price, sampel(W, X)), dalam_jendela(W, Awal, Akhir)), Xs),
        Xs \== [], jumlah_rata(Xs, H))).
% CQ numerik dijawab sebagai klasifikasi: apakah klaim jawaban benar
aturan(r1, klaim_jendela_settlement_benar(P),
       (triple(P, klaim_jendela_settlement, jendela(A, B)), jendela_settlement(P, A, B))).
aturan(r1, klaim_harga_settlement_benar(P),
       (angka(P, klaim_harga_settlement, K), harga_settlement(P, H), H =:= K)).

% R20: batas penutupan 41 menit sebelum settlement
aturan(r20, batas_penutupan(K, B), (waktu_settlement(K, W), geser_menit(W, -41, B))).
aturan(r20, ada_izin_tertulis(P), triple(P, ada_izin_tertulis_input, true)).
aturan(r20, ada_izin_tertulis(P), (triple(P, mempunyai_izin, I), triple(I, rdf_type, izin_tertulis))).
aturan(r20, posisi_melanggar_batas_penutupan(P),
       (posisi_usdt_expiry(P), triple(P, memakai_produk, K), batas_penutupan(K, B),
        triple(P, waktu_tutup_utc, W), lebih_dari(W, B), \+ ada_izin_tertulis(P))).

% R5, R7: nilai posisi, initial margin, tier, maintenance margin
aturan(r5, nilai_posisi(P, V), angka(P, nilai_posisi_input, V)).
aturan(r5, nilai_posisi(P, V),
       (\+ triple(P, nilai_posisi_input, _), angka(P, kuantitas, Q), angka(P, mark_price, M), V is Q * M)).
aturan(r5, initial_margin(P, IM), (nilai_posisi(P, V), angka(P, leverage, L), L > 0, IM is V rdiv L)).

aturan(r7, tier_posisi(P, T), triple(P, menggunakan_tier, T)).
aturan(r7, tier_posisi(P, T), (\+ triple(P, menggunakan_tier, _), nilai_posisi(P, V), tier_nilai(V, T))).
aturan(r7, mm_berjenjang(V, MM), (tier_nilai(V, _), findall(B, bagian_mm(V, B), Bs), sum_list(Bs, MM))).
aturan(r7, mm_posisi(P, MM), (nilai_posisi(P, V), mm_berjenjang(V, MM))).

% R8: order belum terisi memakai tier gabungan (pengecualian atas R7)
aturan(r8, nilai_order(O, V), (angka(O, harga_order, H), angka(O, kuantitas_order, Q), V is H * Q)).
aturan(r8, nilai_posisi_akun_produk(A, Pr, S),
       (findall(V, (posisi_akun(P, A), triple(P, memakai_produk, Pr), nilai_posisi(P, V)), Vs),
        sum_list(Vs, S))).
aturan(r8, mm_order(A, O, MM),
       (triple(A, memiliki_order, O), order_terbuka(O), triple(O, order_pada_produk, Pr),
        nilai_order(O, VO), nilai_posisi_akun_produk(A, Pr, VP), VT is VP + VO,
        tier_nilai(VT, T), mmr_tier(T, R), MM is VO * R)).
% jawaban numerik CQ3 dibaca sebagai klaim total MM yang diuji
aturan(r8, klaim_total_mm_benar(A),
       (angka(A, klaim_total_mm, K), total_mm_akun(A, MM), MM =:= K)).

% R3: Account MMR dan pemicu likuidasi akun
aturan(r3, total_mm_akun(A, MM),
       (findall(X, (posisi_akun(P, A), mm_posisi(P, X)), L1),
        findall(Y, mm_order(A, _, Y), L2),
        append(L1, L2, L), sum_list(L, MM))).
aturan(r3, akun_mmr(A, R), (total_mm_akun(A, MM), angka(A, ekuitas_akun, E), E > 0, R is MM rdiv E)).
aturan(r3, likuidasi_akun_terpicu(A), (akun_cross_margin(A), akun_mmr(A, R), R >= 1)).
aturan(r3, likuidasi_akun_terpicu(A), (akun_portfolio_margin(A), akun_mmr(A, R), R >= 1)).

% R6: estimated fee to close position
aturan(r6, fee_tutup(P, F),
       (posisi_long(P), angka(P, kuantitas, Q), angka(P, average_entry_price, E),
        angka(P, leverage, L), angka(P, taker_fee_rate, T), F is Q * E * (1 - 1 rdiv L) * T)).
aturan(r6, fee_tutup(P, F),
       (posisi_short(P), angka(P, kuantitas, Q), angka(P, average_entry_price, E),
        angka(P, leverage, L), angka(P, taker_fee_rate, T), F is Q * E * (1 + 1 rdiv L) * T)).
aturan(r6, pembanding_fee(P, Q),
       (angka(P, kuantitas, K), angka(P, average_entry_price, E), angka(P, leverage, L),
        posisi(Q), Q \== P,
        angka(Q, kuantitas, K2), K2 =:= K, angka(Q, average_entry_price, E2), E2 =:= E,
        angka(Q, leverage, L2), L2 =:= L)).
aturan(r6, posisi_fee_tutup_lebih_tinggi(P),
       (fee_tutup(P, F1), pembanding_fee(P, Q), fee_tutup(Q, F2), F1 > F2)).

% R9, R10: penanganan posisi berisiko 
aturan(r9, jumlah_ioc(P, J),
       (tier_posisi(P, T), nomor_tier(T, N), N > 1, nilai_posisi(P, V),
        batas_bawah(N, B), J is V - B, J > 0)).
aturan(r9, posisi_perlu_partial_close(P), (tier_posisi(P, T), nomor_tier(T, N), N > 1)).
aturan(r9, klaim_jumlah_ioc_benar(P), (angka(P, klaim_jumlah_ioc, K), jumlah_ioc(P, J), J =:= K)).

aturan(r10, proses_likuidasi(X), triple(X, rdf_type, proses_likuidasi)).
aturan(r10, proses_wajib_tutup_penuh(X),
       (proses_likuidasi(X), triple(X, pemeriksaan_akhir_selesai, true),
        triple(X, margin_masih_tidak_terpenuhi, true))).
aturan(r10, bankruptcy_price(H), triple(H, rdf_type, bankruptcy_price)).
aturan(r10, penutupan_pada_bankruptcy_price(X),
       (triple(X, rdf_type, penutupan_posisi), triple(X, menggunakan_jenis_harga, H), bankruptcy_price(H))).

% R11: pemicu likuidasi dengan Mark Price
aturan(r11, proses_likuidasi_isolated(X),
       (proses_likuidasi(X), triple(X, menangani, P), mengikuti_mode_margin(P, M), isolated_margin(M))).
aturan(r11, harga_pemicu_tercapai(P),
       (posisi_long(P), angka(P, mark_price, M), angka(P, liquidation_price, L), M =< L)).
aturan(r11, harga_pemicu_tercapai(P),
       (posisi_short(P), angka(P, mark_price, M), angka(P, liquidation_price, L), M >= L)).
aturan(r11, likuidasi_posisi_terpicu(P),
       (mengikuti_mode_margin(P, M), isolated_margin(M), harga_pemicu_tercapai(P))).

% R4, R12, R13: position mode
aturan(r4, konfigurasi_posisi(K), triple(K, rdf_type, konfigurasi_posisi)).
aturan(r4, konfigurasi_posisi(K), konfigurasi_hedge(K)).
aturan(r4, konfigurasi_posisi(K), konfigurasi_one_way(K)).
aturan(r4, konfigurasi_hedge(K), triple(K, rdf_type, konfigurasi_hedge)).
aturan(r4, konfigurasi_one_way(K), triple(K, rdf_type, konfigurasi_one_way)).
% restriksi universal OWL pada akun Portfolio: konfigurasi valid pasti OneWay
aturan(r4, konfigurasi_one_way(K),
       (triple(A, memiliki_konfigurasi_valid, K), akun_portfolio_margin(A))).
aturan(r4, konfigurasi_hedge_pada_portfolio(K),
       (konfigurasi_hedge(K), triple(K, konfigurasi_untuk_akun, A), akun_portfolio_margin(A))).
% disjointness OneWay/Hedge tidak ditegakkan Prolog;
aturan(r4, konfigurasi_kontradiktif(K), (konfigurasi_one_way(K), konfigurasi_hedge(K))).

aturan(r12, pengaturan_mode(G), triple(G, rdf_type, pengaturan_mode)).
aturan(r12, pengaturan_mode(G), pengaturan_symbol(G)).
aturan(r12, pengaturan_mode(G), pengaturan_coin(G)).
aturan(r12, pengaturan_mode(G), pengaturan_default(G)).
aturan(r12, pengaturan_symbol(G), (pengaturan_mode(G), triple(G, lingkup_pengaturan, symbol))).
aturan(r12, pengaturan_coin(G), (pengaturan_mode(G), triple(G, lingkup_pengaturan, coin))).
aturan(r12, pengaturan_default(G), (pengaturan_mode(G), triple(G, lingkup_pengaturan, system))).

aturan(r12, ada_pengaturan_symbol(A, Pr),
       (triple(G, pengaturan_untuk_akun, A), triple(G, lingkup_pengaturan, symbol),
        triple(G, kunci_pengaturan, S), triple(Pr, symbol, S))).
aturan(r12, ada_pengaturan_coin(A, Pr),
       (triple(G, pengaturan_untuk_akun, A), triple(G, lingkup_pengaturan, coin),
        triple(G, kunci_pengaturan, K), koin_produk(Pr, K))).
% prioritas: symbol > coin > default system (one_way)
aturan(r12, mode_posisi(A, Pr, M),
       (triple(G, pengaturan_untuk_akun, A), triple(G, lingkup_pengaturan, symbol),
        triple(G, kunci_pengaturan, S), triple(Pr, symbol, S), triple(G, mode_diminta, M))).
aturan(r12, mode_posisi(A, Pr, M),
       (\+ ada_pengaturan_symbol(A, Pr),
        triple(G, pengaturan_untuk_akun, A), triple(G, lingkup_pengaturan, coin),
        triple(G, kunci_pengaturan, K), koin_produk(Pr, K), triple(G, mode_diminta, M))).
aturan(r12, mode_posisi(A, Pr, one_way),
       (\+ ada_pengaturan_symbol(A, Pr), \+ ada_pengaturan_coin(A, Pr))).

aturan(r4, boleh_buka_buy_sell(K),
       (triple(K, konfigurasi_untuk_akun, A), triple(K, konfigurasi_pada_produk, Pr),
        mode_posisi(A, Pr, hedge), \+ akun_portfolio_margin(A))).

aturan(r13, simbol_punya_posisi_atau_order(A, S), (posisi_akun(P, A), triple(P, memakai_produk, S))).
aturan(r13, simbol_punya_posisi_atau_order(A, S),
       (triple(A, memiliki_order, O), order_terbuka(O), triple(O, order_pada_produk, S))).
% X = order atau posisi; ditanyakan: apakah mode simbolnya ikut berubah oleh pengaturan level coin
aturan(r13, item_simbol(X, A, S), (triple(A, memiliki_order, X), triple(X, order_pada_produk, S))).
aturan(r13, item_simbol(X, A, S), (posisi_akun(X, A), triple(X, memakai_produk, S))).
aturan(r13, mode_simbol_ikut_berubah(X),
       (item_simbol(X, A, S), produk(S),
        triple(G, pengaturan_untuk_akun, A), triple(G, lingkup_pengaturan, coin),
        triple(G, kunci_pengaturan, K), koin_produk(S, K),
        \+ simbol_punya_posisi_atau_order(A, S), \+ ada_pengaturan_symbol(A, S))).

% R14-R17: keanggotaan dan pendampingan
aturan(r14, anggota_komunitas(X), triple(X, rdf_type, anggota_komunitas)).
aturan(r14, anggota_komunitas(X), anggota_baru(X)).
aturan(r14, anggota_komunitas(X), anggota_junior(X)).
aturan(r14, anggota_komunitas(X), anggota_senior(X)).

aturan(r14, anggota_baru(X), triple(X, rdf_type, anggota_baru)).
aturan(r14, anggota_baru(X), (angka(X, lama_keanggotaan_hari, H), H < 14)).
aturan(r14, anggota_senior(X), triple(X, rdf_type, anggota_senior)).
aturan(r14, anggota_senior(X),
       (angka(X, lama_keanggotaan_hari, H), H >= 14, memenuhi_syarat_senior(X))).
% R15 (closed world): junior = >= 14 hari dan tidak terbukti memenuhi syarat senior
aturan(r15, anggota_junior(X),
       (angka(X, lama_keanggotaan_hari, H), H >= 14,
        \+ memenuhi_syarat_senior(X), \+ triple(X, rdf_type, anggota_senior))).
aturan(r14, anggota_junior(X), triple(X, rdf_type, anggota_junior)).
% shortcut: syarat 6 streak aktif tidak dihitung dari log trading, hanya dari input boolean
% atau masa keanggotaan 41 minggu (287 hari); upgrade bila ada data aktivitas harian.
aturan(r15, memenuhi_syarat_senior(X), triple(X, memenuhi_syarat_senior_input, true)).
aturan(r15, memenuhi_syarat_senior(X), (angka(X, lama_keanggotaan_hari, H), H >= 287)).

% disjointness R14 hanya terdeteksi, tidak ditegakkan
aturan(r14, status_ganda(X), (anggota_baru(X), anggota_junior(X))).
aturan(r14, status_ganda(X), (anggota_baru(X), anggota_senior(X))).
aturan(r14, status_ganda(X), (anggota_junior(X), anggota_senior(X))).

% inverse memiliki_mentor / membimbing
aturan(r17, membimbing(M, B), triple(M, membimbing, B)).
aturan(r17, membimbing(M, B), triple(B, memiliki_mentor, M)).
aturan(r16, dibimbing_oleh(B, M), triple(B, memiliki_mentor, M)).
aturan(r16, dibimbing_oleh(B, M), triple(M, membimbing, B)).

aturan(r16, anggota_baru_belum_didampingi(B), (anggota_baru(B), \+ dibimbing_oleh(B, _))).
aturan(r16, anggota_baru_mentor_ganda(B),
       (anggota_baru(B), findall(M, dibimbing_oleh(B, M), Ms), sort(Ms, S), length(S, N), N > 1)).
aturan(r17, mentor_melebihi_kapasitas(M),
       (anggota_senior(M), findall(B, membimbing(M, B), Bs), sort(Bs, S), length(S, N), N > 2)).

aturan(r17, sisa_kapasitas(Q, M, S),
       (findall(B, (membimbing(M, B), \+ triple(Q, meminta_pendampingan_untuk, B)), Bs),
        sort(Bs, U), length(U, N), S is max(0, 2 - N))).
aturan(r17, kapasitas_mentor(Q, K),
       (findall(S, (triple(Q, mentor_tersedia, M), anggota_senior(M), sisa_kapasitas(Q, M, S)), Ss),
        sum_list(Ss, K))).
aturan(r17, permintaan_dapat_dipenuhi(Q),
       (triple(Q, rdf_type, permintaan_pendampingan),
        findall(B, triple(Q, meminta_pendampingan_untuk, B), Bs), sort(Bs, U), length(U, N),
        kapasitas_mentor(Q, K), N =< K)).

% R18: batas leverage anggota baru/junior
aturan(r9, tier_risiko(T), triple(T, rdf_type, tier_risiko)).
aturan(r9, tier_risiko(T), (tier_tabel(T, _, _, _, _))).
aturan(r9, nomor_tier(T, N), angka(T, nomor_tier, N)).
aturan(r9, nomor_tier(T, N), (\+ triple(T, nomor_tier, _), tier_tabel(T, N, _, _, _))).
aturan(r9, tier_dasar(T), (tier_risiko(T), nomor_tier(T, 1))).
aturan(r9, tier_lanjutan(T), (tier_risiko(T), nomor_tier(T, N), N >= 2)).

aturan(r18, posisi_tier_lanjutan(P), (tier_posisi(P, T), tier_lanjutan(T))).
aturan(r18, posisi_leverage_di_atas_14(P), (angka(P, leverage, L), L > 14)).
aturan(r18, posisi_anggota_baru_atau_junior(P), (triple(P, dimiliki_anggota, M), anggota_baru(M))).
aturan(r18, posisi_anggota_baru_atau_junior(P), (triple(P, dimiliki_anggota, M), anggota_junior(M))).
aturan(r18, posisi_melanggar_batas_leverage(P),
       (posisi_anggota_baru_atau_junior(P), posisi_tier_lanjutan(P), posisi_leverage_di_atas_14(P))).
aturan(r18, posisi_patuh_batas_leverage(P), (posisi(P), \+ posisi_melanggar_batas_leverage(P))).

% R19: posisi Crazy
aturan(r19, selisih_im_mm(P, S), (initial_margin(P, IM), mm_posisi(P, MM), S is IM - MM)).
aturan(r19, posisi_crazy(P),
       (initial_margin(P, IM), selisih_im_mm(P, S), ambang_crazy(IM, A), S < A)).

% BAGIAN B2 - Meta-Interpreter: bukti, explain, why_not

% solve(+Tujuan, -Bukti)
% bukti(IdAturan, Tujuan, DaftarSubbukti) | fakta(Tujuan) | tidak(Tujuan)
solve(G, _) :- var(G), !, throw(error(instantiation_error, solve/2)).
solve(true, fakta(true)) :- !.
solve(\+ G, tidak(G)) :- !, \+ solve_body(G, _).
solve(findall(T, G, L), fakta(findall(T, G, L))) :- !, findall(T, solve_body(G, _), L).
solve(G, bukti(Id, G, Subs)) :-
    ada_aturan(G), !,
    aturan(Id, G, Body),
    solve_body(Body, Subs).
solve(G, fakta(G)) :-
    predicate_property(G, defined),
    call(G).

solve_body(true, []) :- !.
solve_body((A, B), [PA|PB]) :- !, solve(A, PA), solve_body(B, PB).
solve_body(G, [P]) :- solve(G, P).

ada_aturan(G) :-
    callable(G),
    functor(G, N, A), functor(H, N, A),
    \+ \+ aturan(_, H, _).

% Kelas tanpa aturan dibaca sebagai keanggotaan yang diasersikan langsung (rdf_type).
tujuan_kelas(I, K, G) :-
    atom(K),
    G0 =.. [K, I],
    (   ada_aturan(G0) -> G = G0 ; G = triple(I, rdf_type, K) ).

% BAGIAN C - Predikat Kelas: classify/2, explain/2, why_not/2

classify(I, K) :- tujuan_kelas(I, K, G), once(solve(G, _)).

explain(classify(I, K), Bukti) :- tujuan_kelas(I, K, G), once(solve(G, Bukti)).

% why_not
why_not(classify(I, K), Alasan) :-
    tujuan_kelas(I, K, G),
    \+ solve(G, _),
    (   ada_aturan(G)
    ->  findall(gagal(Id, F), (aturan(Id, G, Body), gagal_pertama(Body, F)), Alasan)
    ;   Alasan = [gagal(tipe, G)]
    ).

gagal_pertama(Body, F) :- konj_daftar(Body, Gs), cari_gagal(Gs, [], F).

% prefiks terpanjang
cari_gagal([G|Gs], Awal, F) :-
    append(Awal, [G], Pre), daftar_konj(Pre, K),
    (   \+ solve_body(K, _)
    ->  (   Awal == [] -> true ; daftar_konj(Awal, KA), once(solve_body(KA, _)) ),
        F = G
    ;   cari_gagal(Gs, Pre, F)
    ).

konj_daftar((A, B), [A|T]) :- !, konj_daftar(B, T).
konj_daftar(G, [G]).

daftar_konj([G], G) :- !.
daftar_konj([G|Gs], (G, R)) :- daftar_konj(Gs, R).