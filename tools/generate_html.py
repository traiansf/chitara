#!/usr/bin/env python3
"""Generate the interactive HTML site (docs/) from Caiet-chitara.md.

Reuses tools/make_pdf.py's parser and the fingering tables from
add_guitar_chords.py / add_ukulele_chords.py — this tool never re-derives
chord data, it only re-renders what those already validated.

Usage: python3 tools/generate_html.py
"""
import collections
import html
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).parent))
import make_pdf
import transpose
import add_guitar_chords
import add_ukulele_chords
from html_refrains import SECTION, VERSE, expand_refrains, marker, normalized

MD = str(Path(__file__).resolve().parent.parent / "Caiet-chitara.md")
OUT_DIR = Path(__file__).resolve().parent.parent / "docs"
ASSETS_SRC = Path(__file__).parent / "html_assets"
SURSE_DIR = Path(__file__).resolve().parent.parent / "surse"
# the song lists that also get a mini-site, docs/<stem, lowercased>/ —
# the same lists make_pdf.py --lista turns into PDFs
LISTS = [Path(__file__).resolve().parent.parent / n
         for n in ("Caietul-meu.md", "Colindele-mele.md")]

# Same guitar silhouette as html_assets/favicon.svg, inlined (not <img>) so
# the home-link icon on every song page needs no extra request.
HOME_ICON_SVG = (
    '<svg viewBox="0 0 64 64" width="26" height="26" aria-hidden="true">'
    '<g fill="#7a3b1e">'
    '<rect x="27" y="2" width="10" height="9" rx="2"/>'
    '<circle cx="24" cy="4.5" r="2"/><circle cx="24" cy="8.5" r="2"/>'
    '<circle cx="40" cy="4.5" r="2"/><circle cx="40" cy="8.5" r="2"/>'
    '<rect x="30" y="10" width="4" height="21"/>'
    '<circle cx="32" cy="34" r="10"/><circle cx="32" cy="49" r="14"/>'
    '</g><circle cx="32" cy="47" r="4.5" fill="#fdfdfb"/>'
    '</svg>'
)


def emit_chords_data(path):
    data = {
        "NOTES": add_guitar_chords.NOTES,
        "ALIAS": add_guitar_chords.ALIAS,
        "FINGERINGS": {
            "guitar": add_guitar_chords.FINGERINGS,
            "ukulele": add_ukulele_chords.FINGERINGS,
        },
    }
    Path(path).write_text(
        "const CHORDS_DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n",
        encoding="utf-8")


# inline_tokens / layout_floating / INLINE_CHORD_RE live in make_pdf.py —
# make_pdf's own proportional-font rendering (for the PDF) needs the same
# token/crowding logic, and make_pdf is the lower-level module generate_html
# already imports from, so it's the natural shared home.
INLINE_CHORD_RE = make_pdf.INLINE_CHORD_RE
inline_tokens = make_pdf.inline_tokens
layout_floating = make_pdf.layout_floating
classify_converted_rows = make_pdf.classify_converted_rows
measured_spacing = make_pdf.measured_spacing
keep_multispace = make_pdf.keep_multispace


def inline_chord_span(label, attrs="", cls=""):
    """The <span> for an inline chord's label. data-chord is the bare
    chord even for an optional one ("(G)", see make_pdf.split_optional),
    so transposing and the fingering tooltip treat it like any other;
    its "opt" class has site.css draw the parentheses around whatever
    name chords.js writes into it. A marker (make_pdf.is_mark) gets no
    data-chord: chords.js leaves it alone and it has no fingering tooltip."""
    if make_pdf.is_mark(label):
        classes = " ".join(c for c in ("ch mark", cls) if c)
        return f'<span class="{classes}"{attrs}>{html.escape(label, quote=False)}</span>'
    chord, optional = make_pdf.split_optional(label)
    classes = " ".join(c for c in ("ch", "opt" if optional else "", cls) if c)
    attr = html.escape(chord, quote=True)
    text = html.escape(chord, quote=False)
    return f'<span class="{classes}" data-chord="{attr}"{attrs}>{text}</span>'


def render_tab_interactive(lines, meter=None):
    """A tablature block (make_pdf.tab_blocks) as its own monospace box
    that never wraps — site.css lets it scroll sideways on a narrow screen
    instead. Chord rows inside are coloured but carry no data-chord: the
    fret numbers under them can't be transposed, so neither are they."""
    rows = "".join(
        f'<span class="ln{" tab-ch" if make_pdf.is_chord_line(ln) else ""}">'
        f'{html.escape(ln, quote=False)}</span>' for ln in lines)
    beats = sum(chord_row_beats(ln, meter) for ln in lines if make_pdf.is_chord_line(ln)) if meter else 0
    return f'<span class="tab"{timing_attrs(beats)}>{rows}</span>'


def render_prose_interactive(text, meter):
    """A paragraph of plain text from outside the fences (a note), as in
    make_pdf.render_prose: ordinary wrapping text, its `code` chord names
    shown as chords. They are ordinary "ch" chords, so chords.js transposes
    them with the rest of the song — a note that says "`A` durează..." must
    name the chord in the key the reader is playing in (see make_pdf.note_html
    for the PDF, which keeps notes as written)."""
    def span(c):
        attr = html.escape(c, quote=True)
        return f'<span class="ch" data-chord="{attr}">{html.escape(c, quote=False)}</span>'
    section = marker(text)
    beats = 0
    if section and section[4] and section[-1] in ("intro", "bridge", "outro"):
        chords = re.findall(r"`([^`]+)`", section[3])
        beats = sum(bool(make_pdf.CHORD_RE.fullmatch(c)) for c in chords) * quarter_notes_per_measure(meter)
    return f'<span class="prose"{timing_attrs(beats)}>{make_pdf.note_html(text, span)}</span>'


REPEAT_BAR = re.compile(r"\|\|:|:\|\|(?:\s*×(?P<count>\d+))?")
TIME_SIGNATURE = r"([1-9]\d?)/([1248]|16|32)\b"
METER_NOTE = re.compile(r"\b(?:masura|time signature)\s*:?\s*(?:de\s+)?" + TIME_SIGNATURE)


def song_meter(song):
    notes = [song.get("meta", ""), *(
        line for line in song["body"] if isinstance(line, make_pdf.ProseLine))]
    for note in notes:
        if match := METER_NOTE.search(normalized(note)):
            return int(match[1]), int(match[2])
    for line in song["body"]:
        if make_pdf.is_text(line):
            text = normalized(line.strip())
            match = METER_NOTE.match(text) or re.fullmatch(TIME_SIGNATURE, text)
            if match:
                return int(match[1]), int(match[2])
    return 4, 4


def lyric_text(lyric):
    text = INLINE_CHORD_RE.sub("", lyric)
    cue = normalized(text.strip())
    if (VERSE.fullmatch(cue) or SECTION.match(cue) or marker(cue) or METER_NOTE.match(cue)
            or re.fullmatch(r"(?:[x×]\s*\d+|\d+\s*[x×])", cue)):
        return ""
    return text


def quarter_notes_per_measure(meter):
    return meter[0] * 4 / meter[1]


def measure_positions(tokens, text="", *, native=False):
    measures = []
    alternate = False
    for col, label in tokens:
        if native and label == "/":
            alternate = True
            continue
        if native and label in make_pdf.SKIP_TOKENS:
            continue
        if alternate:
            alternate = False
            continue
        if make_pdf.is_mark(label) and not label.startswith("N.C."):
            continue
        # Chords linked by = share the same measure.
        if measures and not native and text[col - 1:col] == "=":
            continue
        measures.append(col)
    return measures


def chord_row_beats(line, meter):
    return len(measure_positions(make_pdf.two_row_tokens(line), native=True)) * quarter_notes_per_measure(meter)


def timing_attrs(beats, marks=()):
    attrs = f' data-beats="{beats:g}"' if beats else ""
    if marks:
        attrs += f' data-repeat-marks="{json.dumps(marks, separators=(",", ":"))}"'
    return attrs


def lyric_timing_attrs(lyric, meter, tokens=(), *, native=False):
    """Estimate time in quarter notes and locate repeat bars on that timeline."""
    text = lyric_text(lyric)
    has_lyrics = bool(re.search(r"[^\W\d_]", text))
    measures = measure_positions(tokens, text, native=native)
    beats = max(int(has_lyrics), len(measures)) * quarter_notes_per_measure(meter)
    marks, previous = [], 0
    for bar in REPEAT_BAR.finditer(text):
        before = REPEAT_BAR.sub("", text[:bar.start()]).strip()
        after = REPEAT_BAR.sub("", text[bar.end():]).strip()
        earlier = sum(col < bar.start() for col in measures)
        if not before:
            offset = 0
        elif not after:
            offset = beats
        elif 0 < earlier < len(measures):
            offset = beats * earlier / len(measures)
        else:
            offset = beats * len(before) / (len(before) + len(after))
        previous = max(previous, round(offset, 4))
        repeats = 0 if bar[0] == "||:" else max(1, int(bar["count"] or 2))
        marks.append((previous, repeats))
    return timing_attrs(beats, marks)


def render_pre_interactive(body_lines, meter, *, time_tabs=False):
    """Like make_pdf.render_pre, but every chord token gets its own
    <span data-chord="..."> (not one span per whole chord-only line), so
    each can be rewritten independently by chords.js on transpose."""
    ends = dict(make_pdf.tab_blocks(body_lines))
    out, skip_to = [], 0
    for i, ln in enumerate(body_lines):
        if i < skip_to:
            continue
        if i in ends:
            out.append(render_tab_interactive(body_lines[i:ends[i]], meter if time_tabs else None))
            skip_to = ends[i]
            continue
        if isinstance(ln, make_pdf.ProseLine):
            out.append(render_prose_interactive(ln, meter))
            continue
        if not ln.strip():
            out.append('<span class="bl"></span>')
            continue
        if make_pdf.is_chord_line(ln):
            pieces, pos = [], 0
            for m in re.finditer(r"\S+", ln):
                pieces.append(html.escape(ln[pos:m.start()], quote=False))
                tok = m.group(0)
                esc_tok = html.escape(tok, quote=False)
                if tok in make_pdf.SKIP_TOKENS:
                    pieces.append(esc_tok)
                else:
                    # data-chord is inside a double-quoted attribute, so it
                    # needs full escaping (quote=True); the visible text
                    # only needs text-node escaping (quote=False) — using
                    # the same escaped value for both would let a literal
                    # '"' in a token break out of the attribute
                    attr = html.escape(tok, quote=True)
                    pieces.append(
                        f'<span class="ch" data-chord="{attr}">{esc_tok}</span>')
                pos = m.end()
            pieces.append(html.escape(ln[pos:], quote=False))
            following = body_lines[i + 1] if i + 1 < len(body_lines) else ""
            if (make_pdf.is_text(following) and not make_pdf.is_chord_line(following)
                    and re.search(r"[^\W\d_]", lyric_text(following))):
                timing = " data-chord-row"
            else:
                timing = timing_attrs(chord_row_beats(ln, meter))
            out.append(f'<span class="ln"{timing}>{"".join(pieces)}</span>')
            continue

        matches = list(INLINE_CHORD_RE.finditer(ln))
        if not matches:
            # No inline chord or collapsed-repeat on this line: leave
            # verbatim, including any literal "^" — that's the unrelated
            # pre-existing tab-notation up-stroke marker (documented in the
            # annex), not our collapsed-repeat marker, which never appears
            # without a chord on the same line (collapse_repeated_chords.py
            # never collapses the first chord of a line).
            prev = body_lines[i - 1] if i else ""
            tokens = (make_pdf.two_row_tokens(prev)
                      if (make_pdf.is_text(prev) and make_pdf.is_chord_line(prev)
                          and re.search(r"[^\W\d_]", lyric_text(ln))) else ())
            timing = lyric_timing_attrs(ln, meter, tokens, native=True)
            out.append(f'<span class="ln"{timing}>{html.escape(ln, quote=False)}</span>')
            continue

        # Lift each chord (and "^", shown as the customary lead-sheet "/"
        # for "hold/restrike the previous chord") onto its own floated row
        # above the lyrics, positioned by explicit left offset (in ch units,
        # from the start of the line) rather than inline brackets, so the
        # song reads like the chords-above-lyrics songs. All floats anchor
        # off one zero-width, zero-height marker at the very start of the
        # line (.ln-anchor) — it sits inline at the text's own baseline, so
        # "bottom" on a float measures from that baseline, not from the
        # bottom of the .ln block (which would include the padding-top
        # reserved for the float row, pushing floats down into the text).
        # layout_floating nudges a crowded label's column right (e.g. the
        # "=" quick-chord-change shorthand, ^=[Bm]=[A]) and reports how many
        # literal spaces to insert into the lyric text at that point too,
        # so the chord stays glued above the syllable it belongs to instead
        # of drifting away from it.
        lyric, floats, pos = [], [], 0
        tokens = inline_tokens(ln)
        for (spaces_before, left, label), m in zip(
                layout_floating(tokens), matches):
            lyric.append(html.escape(ln[pos:m.start()], quote=False))
            if spaces_before:
                lyric.append(" " * spaces_before)
            pos = m.end()
            style = f'style="left:{left}ch"'
            if label != "/":
                floats.append(inline_chord_span(label, f" {style}", "float"))
            else:
                floats.append(f'<span class="rep float" {style}>/</span>')
        lyric.append(html.escape(ln[pos:], quote=False))

        out.append(
            f'<span class="ln has-float"{lyric_timing_attrs(ln, meter, tokens)}><span class="ln-anchor">'
            f'{"".join(floats)}</span>{"".join(lyric)}</span>')
    return "".join(out)


def render_prop_interactive(tokens, lyric):
    """HTML counterpart of make_pdf.render_prop_row: same natural-position
    anchor (.pf-a, an inline span of zero width sitting right where the
    chord occurs in the text) and the same measured_spacing() nbsp padding
    to keep crowded labels apart, using real DejaVu Sans glyph widths
    (pymupdf) rather than a character count, which is meaningless in a
    proportional font. Unlike make_pdf's print-only pf-c/pf-r spans, chord
    labels here carry data-chord and the "ch"/"rep" classes chords.js and
    the fingering tooltip already look for, so transpose keeps working."""
    layout = measured_spacing(tokens, lyric)
    pieces, pos, prev_label = [], 0, None
    for (col, label), (spaces_before, _) in zip(tokens, layout):
        pieces.append(html.escape(keep_multispace(lyric[pos:col], prev_label), quote=False))
        # nbsp, not a plain space: outside <pre>, normal HTML whitespace
        # rules would collapse repeated plain spaces to one. Always emitted,
        # even empty, in its own .pf-sp span: chords.js (respaceRow) redoes
        # this padding after a transpose changes the labels' widths.
        pieces.append(f'<span class="pf-sp">{" " * spaces_before}</span>')
        pos, prev_label = col, label
        if label == "/":
            pieces.append('<span class="pf-a"><span class="rep">/</span></span>')
        else:
            pieces.append(f'<span class="pf-a">{inline_chord_span(label)}</span>')
    pieces.append(html.escape(keep_multispace(lyric[pos:], prev_label), quote=False))
    return "".join(pieces)


def render_interlude_interactive(tokens):
    """A chord-only row with no lyric under it (see
    make_pdf.classify_converted_rows), rendered plainly in place — nothing
    to float above. Skips SKIP_TOKENS (the "/" alt-voicing marker, a
    section cue like "FC") the same way render_pre_interactive's
    is_chord_line branch does: those aren't chords, so no data-chord/
    transpose treatment."""
    pieces = []
    for t in tokens:
        if t in make_pdf.SKIP_TOKENS:
            pieces.append(html.escape(t, quote=False))
        else:
            attr = html.escape(t, quote=True)
            text = html.escape(t, quote=False)
            pieces.append(f'<span class="ch" data-chord="{attr}">{text}</span>')
    return " ".join(pieces)


def render_converted_interactive(body_lines, meter, *, time_tabs=False):
    """Rendering for a song with inline [Chord]/^ notation anywhere (see
    make_pdf.has_inline_chords / s["converted"]): a non-monospace,
    proportional-font layout sharing make_pdf's classify_converted_rows()
    split and floating-anchor technique, instead of render_pre_interactive's
    monospace <pre> + left:Nch positioning (meaningless once characters
    stop being a fixed width). Any native chords-above-lyrics pairs mixed
    into the same song get converted to the same floating representation
    too, so the page never flips between two rendering styles mid-song —
    exactly like make_pdf.render_converted_body for the PDF."""
    out = []
    for kind, data in classify_converted_rows(body_lines, separate_native=True):
        if kind == "blank":
            out.append('<p class="pf-bl"></p>')
        elif kind in ("pair", "native-pair"):
            tokens, lyric = data
            timing = lyric_timing_attrs(lyric, meter, tokens, native=kind == "native-pair")
            out.append(f'<p class="pf"{timing}>{render_prop_interactive(tokens, lyric)}</p>')
        elif kind == "interlude":
            beats = chord_row_beats(" ".join(data), meter)
            out.append(f'<p class="pf-plain"{timing_attrs(beats)}>{render_interlude_interactive(data)}</p>')
        elif kind == "tab":
            out.append(render_tab_interactive(data, meter if time_tabs else None))
        elif kind == "prose":
            out.append(render_prose_interactive(data, meter))
        else:
            out.append(f'<p class="pf-plain"{lyric_timing_attrs(data, meter)}>{html.escape(data, quote=False)}</p>')
    return "".join(out)


FINGERING_RE = re.compile(r"^\*\*(Chitară|Ukulele):\*\* (.+)$")
INSTRUMENT_KEY = {"Chitară": "guitar", "Ukulele": "ukulele"}


def render_fingering_line(line):
    m = FINGERING_RE.match(line)
    if not m:
        return ""
    label, rest = m.group(1), m.group(2)
    key = INSTRUMENT_KEY[label]
    spans = []
    for pair in rest.split(" · "):
        chord, _, fingering = pair.rpartition(" ")
        # attribute values need full escaping (default quote=True); the
        # visible text only needs text-node escaping (quote=False)
        spans.append(
            f'<span class="fingering" data-chord="{html.escape(chord)}" '
            f'data-fingering="{html.escape(fingering)}" '
            f'data-instrument="{key}">{html.escape(pair, quote=False)}</span>')
    return f'<div class="fingering-line"><b>{label}:</b> ' + " · ".join(spans) + "</div>"


def build_song_filenames(songs):
    """Stable filenames, derived from the title slug rather than the
    running number — moving a song (which shifts every number after it)
    no longer renames the other 737 files. Collisions get a numeric
    suffix, same convention as dedup_lib.gh_slug's anchor collisions,
    though none exist today: every title is already unique (variant-
    numbered or artist-suffixed)."""
    seen = collections.Counter()
    filenames = {}
    for s in songs:
        base = make_pdf.slug(s["title"])
        n = seen[base]
        seen[base] += 1
        filenames[id(s)] = f"{base}.html" if n == 0 else f"{base}-{n}.html"
    return filenames


def song_filename(s, filenames):
    return filenames[id(s)]


def search_key(title):
    """Diacritic/case-insensitive key for the sidebar filter — same
    normalization dedup_lib.sortkey uses for alphabetical ordering, minus
    the leading-punctuation strip (a filter should match anywhere)."""
    t = unicodedata.normalize("NFD", title.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


PART_LABEL = {}  # sec_key -> "I.1 — De munte și de drum" / "Partea a II-a — ..."
def _init_part_labels():
    import reorganize_parts as rp
    for pkey, roman, name, subs in rp.PARTS:
        for sec, subname in (subs or [(pkey, None)]):
            PART_LABEL[sec] = f"{sec} — {subname}" if subname else f"{roman} — {name}"
_init_part_labels()


def emit_toc(path, songs, filenames):
    """The sidebar's song list, written once as a script every page loads,
    instead of being inlined into each of the ~700 pages: adding, removing,
    moving or renaming a song then rewrites only this file (plus the
    prev/next links of its neighbours), not every page of the site. A
    script rather than a fetched fragment, so the site also works opened
    from file:// ."""
    parts = []
    for s in songs:
        label = PART_LABEL.get(s["part"], s["part"])
        if not parts or parts[-1][0] != label:
            parts.append((label, []))
        parts[-1][1].append([song_filename(s, filenames), s["title"], search_key(s["title"])])
    data = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
    path.write_text("// generated by tools/generate_html.py — do not edit\n"
                    f"window.TOC = {data};\n", encoding="utf-8")


def render_sidebar(current_file=None, root="", lista=None):
    """Empty shell; nav.js fills it from assets/toc.js, or from a list's
    <slug>/toc.js on a list's mini-site (lista here, or ?lista=<slug> in
    a song page's URL). Only the page's own (title-derived, stable)
    filename is baked in, to mark it current; root is the way up to
    docs/."""
    cur = f' data-current="{html.escape(current_file)}"' if current_file else ""
    lst = f' data-lista="{lista}"' if lista else ""
    return (f'<nav class="sidebar" data-root="{root}"{cur}{lst}>'
            '<input type="search" class="sidebar-filter" '
            'placeholder="Filtrează…" aria-label="Filtrează cântecele">'
            '</nav>')


def song_page(s, filenames, prev_s, next_s, songs):
    body = render_song_body(s)
    source = re.search(r"Sursa: ([^·]+)", s["meta"])
    song_key = s["title"] + " || " + (source[1].strip() if source else "?")
    fingerings = "".join(render_fingering_line(s[k]) for k in ("gtr", "uke") if s[k])
    nav_links = []
    if prev_s:
        nav_links.append(f'<a href="{song_filename(prev_s, filenames)}">← {html.escape(prev_s["title"])}</a>')
    if next_s:
        nav_links.append(f'<a href="{song_filename(next_s, filenames)}">{html.escape(next_s["title"])} →</a>')
    return f"""<!doctype html>
<html lang="ro"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(s["title"])} — Caiet de cântece</title>
<link rel="icon" type="image/svg+xml" href="../assets/favicon.svg">
<link rel="stylesheet" href="../assets/site.css">
</head><body>
<a class="home-link" href="../index.html" title="Pagina de pornire" aria-label="Pagina de pornire">{HOME_ICON_SVG}</a>
<button type="button" class="sidebar-toggle">☰ Cuprins</button>
{render_sidebar(song_filename(s, filenames), root="../")}
<main data-song-key="{html.escape(song_key, quote=True)}">
<h1>{html.escape(s["title"])}</h1>
{f'<div class="meta">{link_sources(make_pdf.mini_md(s["meta"]))}</div>' if s["meta"] else ""}
{fingerings}
<div class="song-controls">
<div class="transpose-controls">
<button type="button" data-action="down">▼ semiton</button>
<span class="offset-label">0</span>
<button type="button" data-action="up">▲ semiton</button>
<button type="button" data-action="reset">reset</button>
</div>
<div class="autoscroll-controls" role="group" aria-label="Derulare automată" hidden>
<button type="button" class="autoscroll-toggle" aria-pressed="false">▶ Derulare automată</button>
<div class="autoscroll-tempo-controls">
<label for="autoscroll-tempo">Tempo</label>
<select id="autoscroll-tempo"></select>
</div>
<span class="autoscroll-status" role="status"></span>
</div>
</div>
{body}
<div class="song-nav">{" ".join(nav_links)}</div>
</main>
<script src="../assets/chords-data.js"></script>
<script src="../assets/chords.js"></script>
<script src="../assets/toc.js"></script>
<script src="../assets/nav.js"></script>
<script src="../assets/autoscroll.js"></script>
</body></html>"""


def repeat_bars(block):
    """Draw a counted stanza or section as a single pass between repeat bars."""
    lines = block.lines
    if not block.count or block.count < 2:
        return lines
    sung = [i for i, line in enumerate(lines) if make_pdf.is_text(line)
            and not make_pdf.is_chord_line(line) and re.search(r"[^\W\d_]", lyric_text(line))]
    if not sung:
        return lines

    lines = list(lines)
    if block.kind == "verse":
        heading = lines[0].strip()
        match = VERSE.fullmatch(heading)
        if match and match["repeat"]:
            lines[0] = heading[:match.start("repeat")].rstrip() + (":" if heading.endswith(":") else "")
    first, last = sung[0], sung[-1]
    lines[first] = "||: " + lines[first]
    if first and make_pdf.is_text(lines[first - 1]) and make_pdf.is_chord_line(lines[first - 1]):
        lines[first - 1] = "    " + lines[first - 1]
    lines[last] += " :||" + (f" ×{block.count}" if block.count != 2 else "")
    return lines


def render_song_body(song):
    """Render expanded song sections while preserving the original body."""
    renderer = render_converted_interactive if song["converted"] else render_pre_interactive
    meter = song_meter(song)
    tag = "div" if song["converted"] else "pre"
    cls = ' class="pf-body"' if song["converted"] else ""
    parts, pending = [], []

    def flush():
        while pending and make_pdf.is_text(pending[0]) and not pending[0].strip():
            pending.pop(0)
        while pending and make_pdf.is_text(pending[-1]) and not pending[-1].strip():
            pending.pop()
        if pending:
            parts.append(f'<{tag}{cls}>{renderer(pending, meter)}</{tag}>')
            pending.clear()

    for block in expand_refrains(song["body"]):
        lines = repeat_bars(block)
        if block.kind not in ("chorus", "section") or (
                block.kind == "section" and not block.section):
            pending.extend(lines)
            continue
        flush()
        label = (block.section or "refren").capitalize()
        if block.key:
            label += f" {block.key}"
        description = label + (f" ×{block.count}" if block.count and block.count != 1 else "")
        marks_chord_repeat = lines is block.lines and block.count and block.count > 1
        if lines is block.lines:
            label = description
        if marks_chord_repeat:
            parts.append(f'<span hidden{timing_attrs(0, [(0, 0)])}></span>')
        if block.kind == "section":
            if len(lines) == 1 and isinstance(lines[0], make_pdf.ProseLine):
                lines = [make_pdf.ProseLine(f"{label}: {lines[0]}")]
            else:
                lines = [f"{label}:", *lines]
            parts.append(f'<{tag}{cls}>{renderer(lines, meter, time_tabs=True)}</{tag}>')
        else:
            parts.append('<section class="chorus" aria-label="' + description + '">'
                         f'<div class="chorus-label">{label}</div>'
                         f'<{tag}{cls}>{renderer(lines, meter)}</{tag}></section>')
        if marks_chord_repeat:
            parts.append(f'<span hidden{timing_attrs(0, [(0, block.count)])}></span>')
    flush()
    return f'<div class="song-body" data-meter="{meter[0]}/{meter[1]}">' + "".join(parts) + '</div>'


def book_stats(songs):
    """Counts derived fresh from the current book — never hand-maintained,
    so they can't go stale the way the same numbers in README.md/CLAUDE.md
    quietly did across a session of song moves."""
    part_counts = collections.Counter(s["part"] for s in songs)
    artists = collections.Counter()
    for s in songs:
        m = re.match(r"^\*\*(.+?)\*\*", s["meta"] or "")
        if m:
            artists[m.group(1)] += 1
    n_variants = sum(1 for s in songs if re.search(r" \([IVX]+\)$", s["title"]))
    return {
        "part_counts": part_counts,
        "n_artists": len(artists),
        "n_attributed": sum(artists.values()),
        "n_variants": n_variants,
    }


def content_counts_table(stats):
    import reorganize_parts as rp
    counts = stats["part_counts"]
    rows = []
    for pkey, roman, name, subs in rp.PARTS:
        if subs:
            total = sum(counts[sec] for sec, _ in subs)
            rows.append(f"<tr><td><b>{roman} — {name}</b></td><td><b>{total}</b></td></tr>")
            for sec, subname in subs:
                rows.append(f"<tr><td class='indent'>{sec} — {subname}</td><td>{counts[sec]}</td></tr>")
        else:
            rows.append(f"<tr><td>{roman} — {name}</td><td>{counts[pkey]}</td></tr>")
    return "<table>" + "".join(rows) + "</table>"


LANDING_PATH = Path(__file__).resolve().parent / "acasa.html"

# Source name as written in a song's byline -> scan under surse/. The printed
# page in the caiet is the 1-based PDF page in all five (checked against the
# songs' titles), so a citation links to #page=<printed page>.
SOURCE_PDFS = {
    "Cărticica Karban": "Eugen Karban - carticica-de-cantece-pentru-chitara-200.pdf",
    "Colinde Karban": "Eugen Karban - culegere-de-colinde-si-cantece-de-iarna-100.pdf",
    "Caiet cabană RO": "Caietrom.pdf",
    "Caiet cabană EN": "Caieteng.pdf",
    "Caiet Christian Adventure": "caiet-christian-adventure.pdf",
}
SOURCE_CITE_RE = re.compile(
    "(" + "|".join(re.escape(n) for n in SOURCE_PDFS) + r"), p\. (\d+(?:, \d+)*)"
)


def link_sources(meta_html):
    """Wraps each 'Name, p. N[, M]' citation in an already rendered byline in
    a link to that page of the scanned PDF, copied to docs/surse/ (the first
    page, when a song spans several). Runs after make_pdf.mini_md, so the
    relative href is not mangled by its https-only link rule."""
    def sub(m):
        name, pages = m.group(1), m.group(2)
        first = pages.split(",")[0]
        href = f"../surse/{quote(SOURCE_PDFS[name])}#page={first}"
        return f'<a href="{href}">{name}, p. {pages}</a>'
    return SOURCE_CITE_RE.sub(sub, meta_html)


def source_counts(songs):
    """How many songs cite each source in their byline (a song citing
    several counts once for each)."""
    counts = collections.Counter()
    for s in songs:
        m = re.search(r"Sursa: (.*)", s["meta"] or "")
        if m:
            counts.update({re.sub(r", p\..*", "", c).strip()
                           for c in m.group(1).split(" · ")})
    return counts


def list_pdf(slug):
    """The PDF make_pdf.py --lista builds from a list, published next to
    docs/ by .github/workflows/pages.yml."""
    return next(p.with_suffix(".pdf").name for p in LISTS if list_slug(p) == slug)


def lists_table(lists):
    rows = "".join(
        f'<tr><td><a href="{slug}/index.html">{html.escape(heading)}</a></td>'
        f"<td>{len(picked)} de cântece</td>"
        f'<td>🖨️ <a href="{list_pdf(slug)}">{list_pdf(slug)}</a></td></tr>'
        for slug, heading, picked in lists)
    return f"<table>{rows}</table>"


def landing_html(songs, stats, lists):
    """The front page's body: tools/acasa.html, a hand-written description
    of the site (not of Caiet-chitara.md, which README.md describes), with
    its {{...}} placeholders filled from the current book, so no count on
    it can go stale. An unknown placeholder, or a source in SOURCE_PDFS the
    page doesn't count, stops the build rather than ship a hole."""
    text = re.sub(r"<!--.*?-->\s*", "", LANDING_PATH.read_text(encoding="utf-8"),
                  count=1, flags=re.DOTALL)
    by_source = source_counts(songs)
    missing = [n for n in SOURCE_PDFS if "{{sursa:" + n + "}}" not in text]
    assert not missing, f"{LANDING_PATH.name} nu numără sursele: {missing}"
    values = {
        "cântece": str(len(songs)),
        "artiști": str(stats["n_artists"]),
        "atribuite": str(stats["n_attributed"]),
        "variante": str(stats["n_variants"]),
        "tabel-părți": content_counts_table(stats),
        "tabel-liste": lists_table(lists),
        "linkuri-liste": " · ".join(
            f'<a href="{slug}/index.html">{html.escape(heading)}</a>'
            for slug, heading, _ in lists),
    }
    def fill(m):
        key = m.group(1)
        if key.startswith("sursa:"):
            assert key[6:] in by_source, f"{LANDING_PATH.name}: sursă necunoscută {key}"
            return str(by_source[key[6:]])
        assert key in values, f"{LANDING_PATH.name}: {{{{{key}}}}} necunoscut"
        return values[key]
    return re.sub(r"\{\{([^}]+)\}\}", fill, text).strip()


def index_page(songs, filenames, lists):
    stats = book_stats(songs)
    return f"""<!doctype html>
<html lang="ro"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Caiet de cântece pentru chitară</title>
<link rel="icon" type="image/svg+xml" href="assets/favicon.svg">
<link rel="stylesheet" href="assets/site.css">
</head><body>
<button type="button" class="sidebar-toggle">☰ Cuprins</button>
{render_sidebar(root="")}
<main>
<h1>Caiet de cântece pentru chitară</h1>
{landing_html(songs, stats, lists)}
</main>
<script src="assets/toc.js"></script>
<script src="assets/nav.js"></script>
</body></html>"""


def list_slug(path):
    return path.stem.lower()


def read_lists(songs):
    """[(slug, heading, [(song, starting chord)])] for each of LISTS."""
    out = []
    for path in LISTS:
        heading, entries = make_pdf.read_list(path)
        out.append((list_slug(path), heading, make_pdf.match_list(entries, songs)))
    return out


def emit_list_toc(path, slug, heading, picked, filenames):
    """A list mini-site's song list, the counterpart of emit_toc: nav.js
    builds the sidebar of a song page opened as ?lista=<slug> from it,
    and chords.js starts that song transposed as make_pdf.py --lista
    would print it — `offset` semitones up from the caiet, spelled for
    `key` (the list's starting chord); `first` is the song's own first
    chord, which further transposing re-derives the spelling from."""
    songs = []
    for s, key in picked:
        first = make_pdf.first_chord(s["body"])
        n = transpose.interval(first, key) if first else 0
        songs.append({"file": song_filename(s, filenames), "title": s["title"],
                      "search": search_key(s["title"]), "offset": n,
                      "first": first, "key": key,
                      "moved": f"{first} → {transpose.transpose_chord(first, n, transpose.uses_flats(key))}"
                               if n else None})
    data = json.dumps({"title": heading, "songs": songs},
                      ensure_ascii=False, separators=(",", ":"))
    path.write_text("// generated by tools/generate_html.py — do not edit\n"
                    f"(window.LISTE = window.LISTE || {{}})[{json.dumps(slug)}] = {data};\n",
                    encoding="utf-8")


def list_index_page(slug, heading, picked, filenames):
    items = "".join(
        f'<li><a href="../songs/{song_filename(s, filenames)}?lista={slug}">'
        f'{html.escape(s["title"])}</a> <span class="list-key">[{html.escape(key)}]</span></li>'
        for s, key in picked)
    pdf = list_pdf(slug)
    return f"""<!doctype html>
<html lang="ro"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(heading)} — Caiet de cântece</title>
<link rel="icon" type="image/svg+xml" href="../assets/favicon.svg">
<link rel="stylesheet" href="../assets/site.css">
</head><body>
<a class="home-link" href="../index.html" title="Tot caietul" aria-label="Tot caietul">{HOME_ICON_SVG}</a>
<button type="button" class="sidebar-toggle">☰ Cuprins</button>
{render_sidebar(root="../", lista=slug)}
<main>
<h1>{html.escape(heading)}</h1>
<p>{len(picked)} cântece din <a href="../index.html">caiet</a>, fiecare în tonalitatea dintre paranteze
(acordul cu care începe).</p>
<p>🖨️ <a href="../{pdf}">{pdf}</a> — lista pentru tipărit, transpusă la fel</p>
<ol class="list-songs">{items}</ol>
</main>
<script src="toc.js"></script>
<script src="../assets/nav.js"></script>
</body></html>"""


def main():
    intro, songs, index_lines, annex_lines = make_pdf.parse(MD)

    assert songs, "no songs parsed from Caiet-chitara.md"
    filenames = build_song_filenames(songs)
    filename_values = list(filenames.values())
    assert len(set(filename_values)) == len(filename_values), "duplicate song filenames"

    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    (OUT_DIR / "songs").mkdir(parents=True)
    (OUT_DIR / "assets").mkdir()
    (OUT_DIR / ".nojekyll").write_text("", encoding="utf-8")

    for i, s in enumerate(songs):
        prev_s = songs[i - 1] if i > 0 else None
        next_s = songs[i + 1] if i + 1 < len(songs) else None
        (OUT_DIR / "songs" / song_filename(s, filenames)).write_text(
            song_page(s, filenames, prev_s, next_s, songs), encoding="utf-8")

    lists = read_lists(songs)
    (OUT_DIR / "index.html").write_text(index_page(songs, filenames, lists), encoding="utf-8")
    for slug, heading, picked in lists:
        assert slug not in ("songs", "assets", "surse"), slug
        (OUT_DIR / slug).mkdir()
        emit_list_toc(OUT_DIR / slug / "toc.js", slug, heading, picked, filenames)
        (OUT_DIR / slug / "index.html").write_text(
            list_index_page(slug, heading, picked, filenames), encoding="utf-8")

    for name in ("chords.js", "nav.js", "autoscroll.js", "site.css", "favicon.svg"):
        shutil.copy(ASSETS_SRC / name, OUT_DIR / "assets" / name)
    emit_chords_data(OUT_DIR / "assets" / "chords-data.js")
    emit_toc(OUT_DIR / "assets" / "toc.js", songs, filenames)

    # GitHub's PDF viewer ignores #page=N, so the site serves the scans itself
    (OUT_DIR / "surse").mkdir()
    for name in sorted(set(SOURCE_PDFS.values())):
        shutil.copy(SURSE_DIR / name, OUT_DIR / "surse" / name)

    for name in filename_values:
        assert (OUT_DIR / "songs" / name).exists(), f"missing {name}"

    print(f"{len(songs)} cântece generate în {OUT_DIR}")


if __name__ == "__main__":
    main()
