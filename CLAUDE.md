# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Depozitul e un caiet de cântece cu acorduri, compilat din cinci culegeri
scanate. `README.md` descrie caietul ca obiect de citit; fișierul de față
descrie cum e construit și cum se lucrează la el.

## Ideea centrală

**`Caiet-chitara.md` e și artefactul, și formatul de lucru.** Nu există bază
de date și nici sursă intermediară din care să se regenereze: uneltele vii
parsează Markdown-ul și îl rescriu pe loc. Orice modificare de conținut se
face în el, direct sau printr-o unealtă, apoi se regenerează PDF-ul.

Un cântec arată așa:

````
#### Miruna (I)

**Pasărea Colibri** · muzica/versuri: … · Sursa: Cărticica Karban, p. 88 · [tabulaturi.ro](…)

**Chitară:** Am x02210 · E 022100

**Ukulele:** Am 2000 · E 4442

```text
…versuri și acorduri…
```
````

După rândurile de digitații, corpul cântecului are trei feluri de părți,
în orice ordine: blocuri ` ```text ` (versuri și acorduri), blocuri
` ```tab ` (tabulatură, cu rândurile aliniate pe aceleași coloane:
acorduri, marcaje de ciupit ca `P O P D`, silabe sub note) și text liber
în afara blocurilor (note: „Notă: măsura e 3/4…"), care e Markdown
obișnuit și nu trece prin nicio procesare de acorduri. Doar ` ```text `
se randează cu acorduri transpozabile; digitațiile (`add_*_chords.py`)
iau acordurile și din rândurile de acorduri ale blocurilor ` ```tab `,
fiindcă unele se cântă doar acolo (intro-uri, riff-uri). Un exemplu cu
toate trei: *Vara*. Într-o notă, un acord se scrie între apostroafe
inverse (`` `C7` ``): apare evidențiat ca acord, cu digitația în tooltip
pe site, și se transpune odată cu restul cântecului, atât pe site
(`chords.js`), cât și în caietul transpus cu `--lista`. În PDF-ul
caietului întreg, nota rămâne ca în caiet.

**Identitatea stabilă a unui cântec e `titlu || Sursa, p. N`** — unică pe toate
cele 675. Cântecele n-au număr de ordine (sunt alfabetice în fiecare
secțiune și titlurile sunt deja unice); ancora e derivată din titlu și se
poate schimba dacă alt cântec cu titlu identic i-o ia înainte alfabetic
(rar — doar câteva perechi de titluri identice azi), deci nu construi nimic
în afara caietului care indexează după ancoră.

## Structura cărții

Patru părți; părțile I, II și IV au subsecțiuni, III nu. Nivelurile de
titlu contează:

| Nivel | Ce e |
|---|---|
| `## Partea a II-a — Repertoriu românesc` | parte |
| `### I.1 — De munte și de drum` | subsecțiune (părțile I, II și IV) |
| `#### Titlu` | cântec |

`tools/categorii.json` ține încadrarea fiecărui cântec: cheia stabilă →
`{"sectiune": "I.1"…"IV.4", "motiv": …}`. `tools/reorganize_parts.py` e singurul
lucru care atribuie ancore, cuprins și index pe artiști; e idempotent,
deci **a muta un cântec înseamnă o linie schimbată în JSON plus o re-rulare**,
nu o editare manuală a caietului.

`reorganize_parts.py` copie neatinse introducerea (tot ce e înaintea
`## Cuprins`) și anexa cu digitațiile — pe acelea le editezi de mână.

## Comenzi

```bash
python3 tools/reorganize_parts.py          # rearanjează după categorii.json
python3 tools/make_pdf.py                  # regenerează PDF-ul (~2 min; mai rapid cu cache cald, vezi mai jos)
python3 tools/make_pdf.py --lista Lista-mea.md --out Caietul-meu.pdf  # caiet din listă, transpus
python3 tools/add_guitar_chords.py         # recalculează digitațiile de chitară
python3 tools/add_ukulele_chords.py        # idem, ukulele
python3 tools/add_guitar_chords.py --check # verifică fiecare digitație contra notelor ei
python3 tools/replace_song_block.py '#### Miruna' continut.txt
python3 tools/collapse_repeated_chords.py  # comprimă acordurile repetate în ^
tools/run.sh                               # reface caietul de la zero (vezi mai jos)
make pdf                                   # = python3 tools/make_pdf.py
make html                                  # regenerează site-ul HTML interactiv (docs/)
```

Cere `python3` cu **pymupdf** (`fitz`), **poppler** (`pdftotext`),
un **Chrome/Chromium** headless pentru PDF (`chrome_binary()` din
`make_pdf.py` îl caută pe PATH, apoi — pe Windows — Chrome sau Edge în
locurile standard; `$CHROME` îl impune) și fonturile **DejaVu Sans** și
**Iosevka Fixed**. Merge și pe Windows, fără WSL (Git Bash dă `make` și
`pdftotext`); acolo e nevoie de `PYTHONUTF8=1` în mediu (`Makefile` îl
setează singur), altfel Python scrie în consolă cu cp1252.

`make_pdf.py --lista` face un caiet mic, doar din cântecele unei liste
Markdown — un titlu `# …`, apoi câte un rând `- Titlu [Dm]` pe cântec —
în ordinea listei, după un cuprins, fiecare transpus ca să înceapă cu
acordul dintre paranteze drepte (`tools/transpose.py`, perechea Python a
transpunerii din `chords.js`; bemoli în tonalitățile cu bemoli, ex. Bb în
Dm și F). Se transpun acordurile din blocurile ` ```text ` și rândurile
de digitații, iar pe rândul de sub titlu apare „transpus: Em → Dm";
tabulatura rămâne ca în caiet, iar acordurile din note se transpun. Titlurile se potrivesc întregi
(fără să conteze literele mari); unul care lipsește din caiet oprește
rularea. Fără `--out`, PDF-ul ia numele listei.

## Cele două generații de unelte

`tools/` amestecă unelte vii cu pași istorici. Distincția contează:

**Vii** — citesc și rescriu caietul curent: `reorganize_parts.py`,
`dedup_lib.py` (parserul comun), `make_pdf.py`, `add_guitar_chords.py`,
`add_ukulele_chords.py`, `replace_song_block.py`, `normalize_verses.py`,
`restore_diacritics.py`, `generate_html.py`, `collapse_repeated_chords.py`,
`transpose.py` (folosit de `make_pdf.py --lista`).

`generate_html.py` citește caietul cu parserul din `make_pdf.py` și
generează integral `docs/` — un site static (o pagină per cântec, cu
butoane de transpunere a acordurilor) publicat pe GitHub Pages de
workflow-ul `.github/workflows/pages.yml` (vezi „PDF-urile" mai jos).
Sursa lui vie e `tools/html_assets/` (motorul JS `chords.js`, testat cu `node --test tools/html_assets/chords.test.js`,
plus `nav.js`/`site.css`), copiată neschimbată în `docs/assets/` la
fiecare rulare; `docs/` însuși nu se editează manual, la fel ca PDF-ul.
Cuprinsul din bara laterală nu e scris în fiecare pagină: stă o singură
dată în `docs/assets/toc.js` (generat de `emit_toc()`), iar `nav.js` îl
construiește la încărcare. Astfel, un cântec adăugat, scos, mutat sau
redenumit rescrie doar `toc.js`, pagina lui și linkurile ←/→ ale
vecinilor, nu tot site-ul.

Pagina de start a site-ului (`docs/index.html`) nu e README-ul convertit:
textul ei stă în `tools/acasa.html`, un fragment HTML scris pentru cine
folosește site-ul (cuprinsul, filtrul, transpunerea, digitațiile la hover,
semnele de deasupra versului, PDF-urile), în care `landing_html()` umple
locurile `{{…}}` cu numere luate din caietul curent (cântece, părți,
artiști, variante, liste, cântece pe sursă). Un `{{…}}` necunoscut sau o
sursă din `SOURCE_PDFS` nenumărată opresc `make html`.

Listele din `LISTS` (`generate_html.py`: `Caietul-meu.md`,
`Colindele-mele.md`) au fiecare un minisit, `docs/<numele listei, cu
litere mici>/`, care conține doar un `index.html` și un `toc.js`
(`emit_list_toc()`): paginile cântecelor sunt cele din `docs/songs/`,
deschise cu `?lista=<nume>`. Pe o astfel de pagină, `nav.js` încarcă
`toc.js`-ul listei și face cuprinsul, ←/→ și linkul acasă după listă,
iar `chords.js` (`setListTranspose()`) pornește cântecul transpus ca în
PDF-ul listei, cu bemoli în tonalitățile cu bemoli (`usesFlats()`,
perechea lui `transpose.uses_flats`); butoanele de transpunere pleacă de
acolo. Potrivirea titlurilor e aceeași ca la `make_pdf.py --lista`
(`match_list()`), deci un titlu care lipsește din caiet oprește și
`make html`. O schimbare la o listă cere și `make html`, nu doar
regenerarea PDF-ului ei.

Pe site, orice cântec cu măcar un acord inline (`s["converted"]`, testat de
`has_inline_chords()` din `make_pdf.py`) — inclusiv perechile native
acord-deasupra-versului din același cântec, ca pagina să nu sară între două
stiluri — se randează cu font proporțional (`'DejaVu Sans'`, nu monospace),
nu în `<pre>`: `generate_html.py` refolosește direct din `make_pdf.py`
`classify_converted_rows()` și `measured_spacing()`, aceeași împărțire pe
rânduri și aceeași rezolvare a înghesuielii (lățimea reală a glifelor
DejaVu Sans Bold, măsurată cu pymupdf — un număr de caractere n-are
legătură fixă cu lățimea într-un font proporțional) cu care `make_pdf.py`
randează cântecele astea în PDF. Fiecare acord stă într-o ancoră de lățime
zero (`.pf-a`) chiar la poziția ei naturală din text, nu la un offset
calculat de la începutul rândului — CSS obișnuit (poziționare absolută
relativă la ancoră), nu `left:Nch` ca la restul site-ului (cântecele cu
acorduri native deasupra versului, care rămân în `<pre>` monospace); asta
lasă răsfrângerea rândului pe navigator (redimensionare, zoom, sidebar) să
ducă acordurile cu ea automat, fără recalcul. Diferă de PDF doar prin ce
ține de interactivitate — fiecare acord poartă `data-chord`, ca
transpunerea și tooltipul de digitație (`chords.js`) să funcționeze la fel
ca la cântecele native; spațiile dintre acorduri stau în `.pf-sp`, pe care
`respaceRow()` din `chords.js` le recalculează după fiecare transpunere,
fiindcă un acord transpus poate ieși mai lat (G → G#) — și prin faptul că nu are nevoie de `fs_fit_prop()`/
`wrap_count_prop()`: la tipar rândurile trebuie împărțite dinainte, la o
lățime de pagină fixă, cât la site navigatorul le împarte live, la orice
lățime de fereastră.

**Istorice** — au construit caietul și rulează *înaintea* reorganizării, pe
structura plată în trei părți cu cântecele la `###`: `extract_*.py`,
`build_data.py`, `compile_caiet.py`, `karban_merge.py`, `dedup_songs.py`,
`karban_*.py`. `reorganize_parts.py` acceptă ambele niveluri de titlu, deci
ordinea lanțului e: pasul istoric, apoi reorganizarea. `merged_songs.json` nu
e în depozit, așa că `compile_caiet.py` nu poate rula fără a re-rula întâi
extractoarele. `karban_merge.py` cere explicit un caiet dinainte de
încorporarea lui Karban.

Ce face fiecare grup:

- **extragere** — fiecare culegere are propriile capcane: una folosește un
  cifru de font, alta compune diacriticele din literă plus sedilă, alta așază
  strofele pe două coloane (`reconstruct_two_col.py`, `polish_two_col.py`).
- **normalizare** — `restore_diacritics.py` reface ă, ș și ț în textul lui
  Karban, care scrie doar â și î; se sprijină pe dicționarul hunspell din
  `tools/data/`, expandat la formele flexionate de `ro_wordlist.py`.
- **duplicate** — `chord_seq.py` compară succesiunile de acorduri, inclusiv
  transpuse; `dedup_songs.py` și `karban_dedup.py` grupează repetările. Două
  variante se contopesc doar dacă au aceeași succesiune în aceeași tonalitate;
  altfel rămân alături, numerotate `(I)`, `(II)`, `(III)`.
  Când dintr-un set de variante numerotate rămâne una singură (după o ștergere
  sau o contopire), aceea se redenumește fără numeral: `Titlu (I)` → `Titlu`,
  atât în caiet, cât și în cheia din `tools/categorii.json`.
- **tipărire** — `make_pdf.py` construiește PDF-ul cu Chrome headless,
  micșorând fontul până când fiecare cântec încape pe o pagină, iar cele lungi
  trec pe două coloane.

`tools/run.sh` reface caietul din PDF-urile din `surse/`, care sunt în depozit.

## Verificare

**Nu există suită de teste.** După orice unealtă care rescrie caietul, dovada e:

- **675 de cântece** înainte și după, aceleași chei stabile — nimic pierdut,
  nimic duplicat;
- **corpurile identice caracter cu caracter**, dacă unealta nu trebuia să le
  atingă;
- **fiecare ancoră** din cuprins și din indexul pe artiști nimerește un titlu
  real (ancorele sunt slug-uri în stil GitHub, cu sufix numeric la coliziune);
- `make_pdf.py` nu trebuie să tipărească niciun rând `atenție:` (bloc
  ` ``` ` neînchis sau deschis înaintea închiderii altuia — Markdown-ul
  cântecelor următoare s-ar strica pe GitHub);
- `make_pdf.py` trebuie să tipărească **`problem songs: none`** — e
  autoverificarea lui că fiecare cântec ocupă exact o pagină, ținând cont de
  paginile de separator dinaintea fiecărei secțiuni;
- `reorganize_parts.py` rulat de două ori la rând nu schimbă niciun octet.

## De reținut

- În PDF, rândurile de digitații de sub titlu (Chitară/Ukulele) sunt la
  12pt; la un cântec cu multe acorduri scad până la 8pt ca să încapă pe
  un rând, iar sub 8pt trec pe mai multe rânduri (`fingering_layout()`
  din `make_pdf.py`) — aceeași mărime pentru ambele rânduri ale unui
  cântec.
- În PDF, un rând cu acorduri plutitoare (font proporțional) care nu
  încape pe lățimea coloanei se rupe, și fiecare bucată a lui primește
  deasupra spațiul pentru acorduri, ca un rând întreg (`PF_ROW_H_EM`,
  `.pf` din `make_pdf.py`) — altfel acordurile de pe continuare ar
  pluti peste textul de deasupra. Rândurile care nu se rup rămân
  exact ca înainte, iar `prop_height_fn()` socotește la fel.
- Editarea introducerii sau a oricărui cântec cere regenerarea PDF-ului;
  introducerea intră în prima pagină a lui. E scrisă pentru cititorul
  PDF-ului (acordurile mereu deasupra versului, `^` desenat ca `/`), nu
  pentru cel al Markdown-ului — notația `[Am]`/`^` se explică în README —
  și trebuie să încapă pe o pagină. Linkurile din ea sunt adrese complete
  (`https://…`): `mini_md()` le pierde pe cele relative.
- `make_pdf.py` ține un cache pe disc (`tools/_pdf_work/song_layout_cache.json`,
  în afara git-ului) cu așezarea în pagină deja calculată a
  fiecărui cântec (`cached_song_page()`), fiindcă acel calcul — nu
  Chrome — e partea cea mai costisitoare a rulării. Cheia cache-ului
  include textul cântecului *și* octeții proprii ai `make_pdf.py`, deci
  orice modificare a codului de randare invalidează automat tot cache-ul,
  fără nimic manual de reținut. Excepția: o schimbare de care depinde
  randarea dar care nu se vede în octeții fișierului (fonturile DejaVu
  din sistem, alt font monospațiat servit de fontconfig) — atunci
  crește-i manual `CACHE_VERSION` de la începutul lui `make_pdf.py`
  ca să forțezi invalidarea. `--lista PATH` ține cache-ul lui separat
  (`song_layout_cache.lista-<hash>.json`, după calea listei), pornit
  din cel principal — majoritatea cântecelor unei liste nu sunt
  transpuse și au aceeași cheie ca în caiet — dar salvat la fișierul lui
  propriu, ca o rulare cu `--lista` să nu restrângă cache-ul principal
  la doar cântecele din listă.
- **Înainte de orice commit la `Caiet-chitara.md` care schimbă acordurile
  unui cântec (nu doar versurile), rulează `add_guitar_chords.py` și
  `add_ukulele_chords.py`** — rândurile **Chitară:**/**Ukulele:** nu se
  actualizează singure la o editare manuală, iar `--check` verifică doar
  că digitațiile deja scrise sună acordul din numele lor, nu că acoperă
  acordurile chiar folosite în cântec; un rând rămas din acordurile vechi
  trece de `--check` nedetectat. Ambele unelte sunt idempotente și rulează
  pe tot caietul, deci e sigur să le rulezi mereu, chiar și când nu ești
  sigur ce cântece s-au schimbat.
- **PDF-urile (`Caiet-chitara.pdf`, `Caietul-meu.pdf`, `Colindele-mele.pdf`)
  nu sunt în git** (`.gitignore`): PDF-ul nu se stochează ca diferență, și
  câte o copie nouă la fiecare commit umflase istoria la ~450 MB. La fiecare
  push pe `main`, `.github/workflows/pages.yml` le construiește (`make pdf`,
  `make al-meu`, `make colindele`, cu Iosevka Fixed 34.9.0 și pymupdf
  fixate la versiunile de pe mașina locală) și le publică pe Pages lângă
  `docs/`, la `https://traiansf.github.io/chitara/<nume>.pdf`. Jobul pică
  dacă `make_pdf.py` nu tipărește `problem songs: none` sau tipărește un
  `atenție:`. Local le regenerezi doar ca să le vezi; nu le comite.
  Pagina principală a site-ului și minisitul fiecărei liste au câte un
  link către PDF-ul lor; o listă nouă în `LISTS` cere și un pas de
  construire a PDF-ului ei în workflow (plus o regulă în `.gitignore`).
- **`README.md` și pagina de start a site-ului (`tools/acasa.html`) se
  țin în pas.** Au cititori diferiți: README descrie caietul pentru cine
  citește depozitul pe GitHub (Markdown-ul, notația inline `[Am]`),
  `acasa.html` descrie site-ul și PDF-ul cum le vede cititorul lor
  (acordurile mereu deasupra versului). Dar ce au în comun — ce conține
  caietul, listele, sursele, drepturile — trebuie să spună același lucru:
  o schimbare într-unul cere aceeași schimbare în celălalt. Numerele de pe
  site se completează singure; cele din README nu, deci după orice
  adăugare, ștergere sau mutare de cântece actualizează-le în README
  (cântece, tabelul părților, artiști, variante, cântece pe sursă, cântece
  pe listă) cu valorile din `docs/index.html` regenerat.
- **Înainte de orice push, regenerează site-ul (`make html`) și include
  `docs/` în commit.** `docs/` e încă în git și se publică așa cum e,
  deci un push fără regenerare lasă site-ul în urma caietului (PDF-urile
  se refac singure).
- Acordurile apar în două notații: pe rândul de deasupra versului, aliniate pe
  silabă, sau în text între paranteze drepte (`[Am]Om bun`) la cântecele lui
  Karban. Uneltele trebuie să le trateze pe amândouă.
- În notația inline, un acord identic cu cel imediat anterior de pe același
  rând (fie el o bătaie în plus fără silabă nouă, fie o vocală prelungită pe
  mai multe lovituri, ex. `Dia[Dm]a[Dm]na`) se scrie `^` în loc să repete
  `[Dm]`; `tools/collapse_repeated_chords.py` face conversia automat. Nu
  se confundă cu `/` de pe rândul de acorduri (deasupra versului), care
  înseamnă altceva: o digitație alternativă pentru acordul precedent.
- Tot în notația inline, un acord opțional (se cântă sau nu, după gust) se
  scrie între paranteze rotunde în interiorul celor drepte: `Ia, [(G)]hai`.
  Apare deasupra versului tot în paranteze, `(G)` — și în PDF, și pe site,
  unde se transpune ca oricare altul (`data-chord` e acordul gol, `G`;
  parantezele le desenează `site.css`, clasa `.ch.opt`). Intră în
  rândurile de digitații și nu devine niciodată `^`; nici acordul de după
  el nu se comprimă în `^` peste el (`[D]…[(G)]…[D]` rămâne așa).
- Tot în notația inline există marcaje care nu sunt acorduri, dar plutesc
  deasupra versului ca ele (fără să conteze literele mari; `INLINE_MARK`
  din `make_pdf.py`): `[no chord]`, `[no chords]`, `[N.C.]` sau `[NC]` apar
  ca `N.C.`, `[riff]` apare ca `riff`, iar un riff cu nume
  (`[Riff 3 + Turnaround]`) și `[Solo]` apar cum sunt scrise. Nu se transpun, nu
  intră în rândurile de digitații și nu au tooltip pe site. Nici ele nu devin
  `^` și nici acordul de după ele nu se comprimă peste ele.
- Blocurile ` ```tab ` se randează separat, mereu monospațiat și fără
  rupere de rând — și în cântecele cu font proporțional: în PDF își
  micșorează doar propriul font cât să încapă în coloană, pe site se
  derulează orizontal. Acordurile din ele nu se transpun (cifrele din tab
  nu se pot transpune). Un cântec cu tabulatură doar înaintea versurilor
  și/sau după ele (`tab_frame()` din `make_pdf.py`) are în PDF partea
  aceea pe toată lățimea paginii, iar versurile pe una sau două coloane —
  dacă asta nu micșorează versurile, sau dacă altfel tab-ul n-ar încăpea
  într-o coloană fără să fie micșorat; nu și când l-ar coborî sub 7pt, iar
  așezarea obișnuită nu.
  Cântecele cu tab și între strofe rămân pe așezarea obișnuită. Notele din
  afara blocurilor apar ca text obișnuit, cu font proporțional.
  `replace_song_block.py` înlocuiește doar primul bloc ` ```text ` al
  cântecului.
- `tools/data/ro_forms.txt` e generat (27 MB) și ignorat de git.
- Mesajele de commit și documentația sunt în română; docstring-urile și
  comentariile din cod, în engleză.

## Licențe ale uneltelor

Dicționarul hunspell românesc din `tools/data/` aparține echipei Rospell și e
tri-licențiat GPL 2.0 / LGPL 2.1 / MPL 1.1 — vezi
[`tools/data/PROVENIENTA.md`](tools/data/PROVENIENTA.md).
