% Menjalankan kasus CQ Milestone 1 sebagai kueri classify/2 dan mencetak hasilnya sebagai JSON per baris.
% Pemakaian (dari folder ini): swipl jalankan_kueri.pl kasus_cq.json CQ1 CQ2 ...
:- use_module(library(http/json)).
:- use_module(library(time)).
:- ['kb.pl'].
:- initialization(main, main).

main :-
    current_prolog_flag(argv, [Berkas|Ids]),
    open(Berkas, read, S), json_read_dict(S, Kasus), close(S),
    forall(( member(K, Kasus), atom_string(Id, K.id), memberchk(Id, Ids) ), uji(K)).

uji(K) :-
    retractall(triple(_, _, _)),
    forall(member([S, P, O], K.fakta),
           ( maplist(term_to_atom_, [S, P, O], [S1, P1, O1]), assertz(triple(S1, P1, O1)) )),
    atom_string(I, K.kueri.individu), atom_string(Kl, K.kueri.kelas),
    (   catch(call_with_time_limit(5, classify(I, Kl)), _, fail) -> H = true ; H = false ),
    format(atom(Q), "classify(~w, ~w)", [I, Kl]),
    json_write_dict(current_output, _{id: K.id, kueri: Q, hasil: H, harapan: K.harapan}, [width(0)]), nl.

term_to_atom_(Teks, T) :- term_to_atom(T, Teks).
