# LibreOffice Jawa Tools

Piranti basa Jawa kanggo LibreOffice: pamriksa ejaan (spellchecker) lan
pamenggal tembung (hyphenation).

> Status: **1.0.0**. Kamus dibangun saka 44.018 lema Bausastra Jawa
> (Poerwadarminta, 1939). Aturan afiks, tes regresi, lan paket OXT wis
> lumaku. Penugasan flag isih terus diaudit.

## Isi paket

- `jv_ID.dic` — kamus Hunspell, diasilake saka `data/lexicon.tsv`.
- `jv_ID.aff` — aturan afiks basa Jawa.
- `hyph_jv_ID.dic` — pola pamenggal tembung.
- `data/lexicon.tsv` — sumber utama lema + flag.
- `data/bausastra.tsv` — asil parsing 28 bagean Bausastra.
- `data/accents.tsv` — peta taling/pepet (é/ê) saka tandha Bausastra.
- `data/raw/` — HTML sumber sing disimpen kanggo reproduksibilitas.
- `data/manual.tsv` — tembung fungsi lan wujud tartamtu sing diowahi manual.
- `scripts/` — skrip kanggo njupuk, ngimpor, mbangun, lan mriksa.
- `tests/` — tes regresi kanggo wujud sing ditampa lan ditolak.

## Build

```sh
make fetch   # njupuk 28 kaca sastra.org, banjur nulis data/bausastra.tsv
make import  # mbangun data/lexicon.tsv saka bausastra + manual
make accents # mbangun data/accents.tsv saka kaca sing wis di-cache
make build   # ngasilake jv_ID.dic lan hyph_jv_ID.dic
make test    # validasi struktur + tes panampa/penolakan + cakupan korpus
make oxt     # ngasilake dist/KamusBasaJawa-<versi>.oxt
make clean   # mbusak build/ lan dist/
```

`make fetch` mbutuhake jaringan. Yen `www.sastra.org` nolak sambungan,
skrip bakal nyoba arsip web. Yen kaca mentah wis ana ing `data/raw/`,
`python3 scripts/fetch_sastra.py --parse` mung ngolah ulang cache.

Tes lookup mbutuhake `spylls`:

```sh
python3 -m pip install -r requirements-dev.txt
```

Tanpa `spylls`, validasi struktur lan tes hyphenation tetep lumaku, nanging
tes lookup lan cakupan korpus dilewati.

## Sumber data

- **Bausastra Jawa**, W.J.S. Poerwadarminta (Wolters, Groningen/Batavia,
  1939), 28 bagean sing didigitalake dening
  [sastra.org](https://www.sastra.org/bahasa-dan-budaya/kamus-dan-leksikon/).
- Mung wujud lema (headword) sing dijupuk. Definisi, conto, lan teks
  gramatika ora dilebokake ing paket iki.
- Normalisasi: `ê`, `è`, lan `é` dadi `e`; apostrof dibusak; tembung
  rangkep/compound mawa tanda hubung tetep disimpen, lan bagean-bageane uga
  didaftarake.
- `data/extra_words.txt` minangka cadangan saka ekstraksi `words.js`
  sadurunge, uga saka Bausastra sing padha.
- `data/manual.tsv` ngemot tembung fungsi lan wujud sing dibutuhake dening
  tes nanging ora ana ing dhaptar lema 1939.

Cacahe: **44.018 lema**, **40.392** mawa flag afiks, lan **3.413** wujud
rangkep mawa tanda hubung.

## Morfologi lan flag

`jv_ID.aff` nganggo `FLAG long`, mula saben flag persis rong aksara. Ana 30
flag:

- Prefiks: `N0` (N- biasa), `N1` (nge-), `PN` (paN-), `D0` (di-), `T0`
  (tak-), `K0` (kok-), `KA` (ka-), `KE` (ke-), `SA` (sa-), `PA` (pa-), `PI`
  (pi-), `PR` (pra-), `A0` (a-), `MA` (ma-), `TA` (ta-), `KU` (kuma-).
- Sufiks: `S0` (-i), `S1` (-ake), `S2` (-aken), `S3` (-a), `S4` (-an), `S5`
  (-en), `S6` (-e/-ne), `S7` (-ane), `S8` (-na), `S9` (-ana), `SC` (-ku),
  `SD` (-mu), `SE` (-ipun), `SF` (-ing/-ning).

Alomorf N- lan paN- ditulis minangka aturan `PFX` sing kapisah. Konfiks
kayata `ka-` + `-an` (kabudayan), `paN-` + `-an` (panulisan), lan `pa-` +
`-an` (paguyuban) ditampa liwat kombinasi prefiks lan sufiks, dudu liwat
`CIRCUMFIX`.

Panugasan flag sengaja longgar: kamus luwih milih nampa wujud inflektif
sing umum tinimbang nolak kabeh. Akibate, sawetara wujud bisa ditampa
sanajan ora baku. Wujud sing mesthi salah dicathet ing `tests/reject.txt`.

## Taling lan pepet (é/ê)

Bausastra mbedakake **pepet** (`ê`) lan **taling** (`è`, `é`, lan `e` polos).
Kamus Hunspell sengaja nglipat kabeh dadi `e` liwat `ICONV` (kalebu
`ě`/`ĕ`), mula pangguna LibreOffice bisa nulis `wewe`, `wéwé`, `wêwê`,
utawa `wěwě` lan kabeh ditampa.
Iki pancen bener kanggo pamriksa ejaan: sing penting wujude tembung, dudu
pilihan aksen.

Nanging lapisan transliterasi (game, aksara Jawa) butuh pilihan aksen sing
bener. `data/accents.tsv` nyimpen peta kasebut saka tandha ing Bausastra:

- `wewe` → `wéwé` (taling)
- `kebo` → `kêbo` (pepet)
- `bebek` → `bébék` (taling; alternatif `bêbêk`)
- `gawe` → `gawé` (taling)

Kolom: `lemma`, `accented`, `alternatives`, `source`, `notes`. Yen ana
pirang-pirang bacaan, aturane: **taling menang**; yen padha-padha taling,
pilih sing paling akeh taling, banjur sing paling kerep, banjur urutan
abjad. Data iki ora dilebokake ing OXT amarga mung dibutuhake dening
lapisan transliterasi.

Cakupan: 20.490 lema, kalebu 99,6% saka tembung `words.js` sing ngemot
huruf `e` (18.807 saka 18.890). 83 tembung isih tanpa bacaan Bausastra;
umume mung ana ing `words.js` minangka cadangan, dudu lema Bausastra.

Kanggo game, peta sing prasaja bisa diasilake bebarengan:

```sh
python3 scripts/extract_accents.py --json data/accents.json
```

## Hyphenation

`hyph_jv_ID.dic` diasilake saka `data/lexicon.tsv` nganggo syllabifier
kanon `(C)(C)(C)V(C)(C)` lan prinsip onset maksimal. Contone:

- `mangan` → `ma-ngan`
- `tulisan` → `tu-li-san`
- `pambangunan` → `pam-ba-ngu-nan`
- `nggarap` → `ngga-rap`

Pola sing cendhak banget ora digawe supaya ora kebangeten mecah tembung.
Pola iki nutupi lema kanthi apik, nanging wujud turunan sing ora dadi lema
dhewe bisa uga ora duwe pola lengkap. Iki minangka watesan sing dingerteni,
dudu standar hyphenation resmi basa Jawa.

## Instalasi ing LibreOffice

1. Bukak **Tools → Extension Manager**.
2. Klik **Add**, banjur pilih `KamusBasaJawa-1.0.0.oxt`. File iki bisa
   diundhuh saka
   [GitHub Releases](https://github.com/lantip/spell-check-basa-jawa-libreoffice/releases/latest)
   utawa saka `dist/` yen mbangun dhewe.
3. Bukak LibreOffice maneh.
4. Pilih teks Jawa, banjur setel basa dadi **Javanese (jv-ID)** ing status
   bar utawa **Tools → Language → For Selection**.
5. Priksa ejaan nganggo **Tools → Spelling** (F7).
6. Kanggo hyphenation, gunakake **Format → Text → Hyphenation** utawa
   hyphenation otomatis ing **Tools → Language → Hyphenation**.

Yen basa Jawa durung katon ing dhaptar basa, instal paket basa LibreOffice
sing cocog utawa tambahake `jv-ID` minangka basa dokumen.

## Rilis

Rilis digawe kanthi tag `v<versi>`, contone `v1.0.0`. Workflow
`.github/workflows/release.yml` mbangun lan nguji kamus, mriksa versi ing
`description.xml`, banjur nggawe GitHub Release kanthi lampiran
`KamusBasaJawa-<versi>.oxt`.

Sadurunge tag, pesthekake `VERSION` ing `Makefile` lan `<version>` ing
`description.xml` padha. Banjur:

```sh
git tag -a v1.0.0 -m "Kamus Basa Jawa 1.0.0"
git push origin v1.0.0
```

Saben push lan pull request uga mbangun OXT minangka artifact Actions sing
bisa diundhuh sajrone 30 dina. Releases tetep dadi cara utama kanggo
pangguna amarga ora butuh akun GitHub lan ora kadaluwarsa.

## Watesan

- Panugasan flag longgar, mula ana kemungkinan overgeneration.
- Pola hyphenation mung digawe saka lema; wujud afiks sing ora dadi lema
  bisa uga ora kepecah kanthi lengkap.
- Ortografi 1939 wis dinormalisasi; ejaan modern, tembung silihan anyar, lan
  jeneng diri bisa uga ora ditemokake.
- Bausastra ngemot wujud dialek, kuna, lan sastra; ora kabeh minangka basa
  Jawa baku saiki.
- Paket iki ora ngemot definisi.
- Hyphenation durung divalidasi marang standar resmi; tes mung mbandhingake
  asil karo conto sing dikarepake.

## Lisensi

Kode, skrip build, aturan afiks, lan generator hyphenation: **MIT**
(ndeleng `LICENSE`). Data kamus asale saka Bausastra Jawa; atribusi lan
cathetan lisensi ana ing [`NOTICE.md`](NOTICE.md).

Proyek iki dudu proyek resmi LibreOffice.
