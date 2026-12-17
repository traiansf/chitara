# Caiet de cântece pentru chitară

Un caiet de **678 de cântece** cu acorduri — de cabană, folk românesc,
repertoriu internațional și colinde — compilat din cinci culegeri tipărite și
scanate.

📖 **[Caiet-chitara.md](Caiet-chitara.md)** — caietul, cu cuprins, index pe
artiști și dicționar de acorduri
🖨️ **[Caiet-chitara.pdf](https://traiansf.github.io/chitara/Caiet-chitara.pdf)** — același caiet pentru tipărit,
un cântec pe pagină
🔗 **[Caiet-chitara-addendum.md](Caiet-chitara-addendum.md)** — 1755 de piese
ale acelorași artiști, cu linkuri către tabulaturi.ro
🎸 **[traiansf.github.io/chitara](https://traiansf.github.io/chitara/)** —
același caiet ca site interactiv (o pagină per cântec, cu butoane de
transpunere a acordurilor)
🎶 **[Caietul meu](https://traiansf.github.io/chitara/caietul-meu/)** și
**[Colinde](https://traiansf.github.io/chitara/colindele-mele/)** — selecții
din caiet, transpuse, fiecare cu PDF-ul ei (vezi [Liste](#liste))

## Ce conține

| Partea | Cântece |
|---|---|
| **Partea I — Cântece de cabană** | **175** |
| &nbsp;&nbsp;I.1 — De munte, de drum și de dor | 104 |
| &nbsp;&nbsp;I.2 — Populare și lăutărești | 18 |
| &nbsp;&nbsp;I.3 — Naționaliste și de dor de țară | 17 |
| &nbsp;&nbsp;I.4 — Studențești și de chef | 36 |
| **Partea a II-a — Repertoriu românesc** | **279** |
| &nbsp;&nbsp;II.1 — Folk | 200 |
| &nbsp;&nbsp;II.2 — Ne-folk | 70 |
| &nbsp;&nbsp;II.3 — Cântece de copii și de grădiniță | 9 |
| Partea a III-a — Repertoriu internațional | 92 |
| **Partea a IV-a — Colinde și cântece de iarnă** | **132** |
| &nbsp;&nbsp;IV.1 — Colinde românești | 72 |
| &nbsp;&nbsp;IV.2 — Colinde internaționale | 11 |
| &nbsp;&nbsp;IV.3 — Cântece de iarnă românești | 22 |
| &nbsp;&nbsp;IV.4 — Cântece de iarnă internaționale | 27 |

189 de artiști în index, 528 de cântece atribuite. Fiecare cântec poartă
digitațiile acordurilor lui, pentru chitară și pentru ukulele:

```
**Chitară:** Am x02210 · E 022100 · C x32010 · Dm xx0231 · G 320003
**Ukulele:** Am 2000 · E 4442 · C 0003 · Dm 2210 · G 0232
```

Cifrele sunt poziția pe corzi, de la coarda groasă la cea subțire; `x` =
coarda nu se cântă.

În PDF fiecare cântec stă pe o singură pagină: fontul se alege cât de mare
încape, iar cele lungi trec pe două coloane.

Acordurile stau fie pe rândul de deasupra versului, aliniate pe silaba unde se
schimbă, fie — la cântecele din Cărticica lui Karban — în text, între
paranteze drepte:

```
[Am]Om bun des[E]chide-ne [Am]poarta
[C]Dă-ne o [G]coajă și [E]nu ne goni
```

Un cântec care apare în mai multe surse cu acorduri sau versuri diferite e
păstrat de câte ori e nevoie, numerotat `(I)`, `(II)`, `(III)`, cu variantele
una lângă alta — 68 astfel de intrări. Se contopesc doar cele cu aceeași
succesiune de acorduri în aceeași tonalitate.

## Liste

O listă e o selecție din caiet, în ordinea dorită, cu fiecare cântec
transpus ca să înceapă cu un anumit acord. E un fișier Markdown simplu: un
titlu, apoi câte un rând pe cântec, cu titlul lui din caiet și acordul de
început între paranteze drepte:

```
# Caietul meu

- Alții mama nu mai face [C]
- Amintire cu haiduci [Am]
```

Fiecare listă are un minisit, cu aceleași pagini de cântec ca site-ul
mare, dar cu cuprinsul și navigarea doar prin listă, și cântecele pornite
din tonalitatea ei, și un PDF pentru tipărit:

| Listă | Cântece | Site | PDF |
|---|---|---|---|
| [Caietul-meu.md](Caietul-meu.md) | 201 | [caietul-meu](https://traiansf.github.io/chitara/caietul-meu/) | [Caietul-meu.pdf](https://traiansf.github.io/chitara/Caietul-meu.pdf) |
| [Colindele-mele.md](Colindele-mele.md) | 57 | [colindele-mele](https://traiansf.github.io/chitara/colindele-mele/) | [Colindele-mele.pdf](https://traiansf.github.io/chitara/Colindele-mele.pdf) |

O listă proprie se tipărește cu
`python3 tools/make_pdf.py --lista Lista-mea.md`, care scrie
`Lista-mea.pdf` alături.

PDF-urile nu sunt în depozit: un workflow GitHub Actions le reconstruiește
la fiecare modificare și le publică pe site.

## Secțiuni și repetiții

- Scrie `Intro:`, `Refren:`, `Bridge:` sau `Outro:` înaintea acordurilor
  și versurilor secțiunii. Primul rând poate sta și după `:`.
  Pentru un intro instrumental scris ca succesiune de acorduri, pune
  indicația în afara blocului `text`, cu fiecare acord între apostroafe
  inverse, ca în `` Intro: `C` `G` `Am` `F` ``. Pentru o secțiune
  de tabulatură, pune titlul pe un rând chiar înaintea blocului `tab`.
- Încheie secțiunea cu un rând gol sau cu un alt marcaj de secțiune.
  Desparte și strofele cu un rând gol ori numerotează-le pe rânduri separate
  (`1.`, `2.`).
- Pentru reluare, scrie același nume fără `:` pe un rând separat.
  Lasă un rând gol între o strofă și grupul de trimiteri la refren.
  Distinge variantele cu un număr, de exemplu `Refren 1:` și `Refren 2:`.
  Ca să cânți Refrenul 2 urmat de Refrenul 1, scrie `Refren 2` și apoi
  `Refren 1`, fiecare pe rândul său.
- Adaugă `x2`, `x3` etc. după numărul strofei sau numele secțiunii, ca în
  `1. x2`, `Refren 2 x2` sau `Bridge x2:`. În HTML, versurile respective
  apar între bare de repetiție (`||:` și `:||`). Două treceri sunt implicite
  pentru aceste bare, iar trei treceri se văd ca `:|| ×3`. Numărul de
  treceri scris la reluare are prioritate asupra celui din definiție.

Cu un singur refren și fără trimiteri la el, site-ul îl afișează după
fiecare strofă, inclusiv ultima. Dacă ai trimiteri la refren sau mai multe
refrene, site-ul urmează ordinea scrisă în cântec. Pentru un cântec în care
refrenul apare după fiecare vers, adaugă în afara blocului de versuri nota
„Refrenul se repetă după fiecare vers.” Intro-ul, bridge-ul și outro-ul se
reiau la trimiterile lor.

În HTML, acordurile rămân transpozabile și în secțiunile reluate.
Markdown-ul și PDF-ul afișează trimiterile în forma compactă.

## Derulare în HTML

Pentru un cântec cu măsură specificată, pune `Notă: Măsura 2/4.` pe un
rând separat după digitații și înaintea corpului cântecului. Dacă măsura
variază, indică secțiunile în aceeași notă, ca în `Notă: Măsura 4/4 la
strofe și la bridge, 3/4 la refren.`

Pe fiecare pagină de cântec, **Derulare automată** stă lângă butoanele de
transpunere, sau sub ele pe ecrane înguste, înaintea versurilor. Controalele
rămân accesibile în partea de sus în timpul derulării. Butonul pornește sau
pune pe pauză derularea. Pagina începe să avanseze când lectura trece de
mijlocul zonei vizibile a cântecului. De acolo, derularea aduce următorul
rând cu acordurile lui la acel reper. La reluări, pagina așteaptă până când
lectura trece de pasajul repetat. Alege un tempo de la Largo la Prestissimo. Valoarea inițială este
Andante. Pentru derulare, fiecare marcaj de acord, inclusiv `/` care
reia acordul anterior, ocupă o măsură. Acordurile legate prin `=`
împart o măsură, iar un vers fără marcaje primește o măsură. Site-ul
folosește prima măsură din notă pentru întregul cântec sau 4/4 când nota
lipsește. Regula se aplică și intro-urilor și pasajelor scrise doar cu
acorduri. Browserul memorează tempo-ul pentru fiecare cântec, inclusiv când
îl deschizi din altă listă. Derularea se oprește la finalul paginii, la
derulare manuală sau când schimbi fila.

Verificări: `python -m unittest discover -s tools -p test_html_refrains.py`
și `node --test tools/html_assets/chords.test.js tools/html_assets/autoscroll.test.js`.

## Surse

Caietul nu conține material propriu: e o compilație a cinci culegeri, cu
sursa și pagina notate la fiecare cântec. La unele cântece acordurile au fost
înlocuite cu variante văzute pe YouTube, așa că sursa notată acoperă
versurile, nu neapărat acordurile.

Culegerile scanate stau în [`surse/`](surse) — titlurile de mai jos duc direct
la ele. Un cântec poate avea mai multe surse, deci numerele nu se adună la
total; câteva cântece vin din alte locuri (Colinde ASCOR, Madrigal,
WikiSource, YouTube), notate la fiecare:

| Sursă | Cântece |
|---|---|
| **[Cărticică de cântece pentru chitară](surse/Eugen%20Karban%20-%20carticica-de-cantece-pentru-chitara-200.pdf)** — Eugen Karban, v2.0, [eugenkarban.de](http://www.eugenkarban.de) | 225 |
| **[Caiet Christian Adventure](surse/caiet-christian-adventure.pdf)** — red. Adelina Flavia Iancu | 183 |
| **[Caiet cabană RO](surse/Caietrom.pdf)** — *caiet_cantececabana_RO*, N. Raluca, C. Dragoș, P. Radu și mulți alții, 1998 | 176 |
| **[Caiet cabană EN](surse/Caieteng.pdf)** — *Caieteng*, 1998, aceeași echipă | 76 |
| **[Colinde, cântece de Crăciun și de iarnă](surse/Eugen%20Karban%20-%20culegere-de-colinde-si-cantece-de-iarna-100.pdf)** — Eugen Karban, 2008 | 100 |

Cele două volume ale lui **Eugen Karban** sunt distribuite de autor ca
*cardware*, cu cerința de a-i fi creditate. Transcrierile din ele îi aparțin
lui și celor care i-au trimis materiale, creditați individual în volumele
originale.

Drepturile asupra versurilor și muzicii aparțin autorilor și compozitorilor
respectivi. Acest depozit e o compilație de uz personal, nu o publicație.
