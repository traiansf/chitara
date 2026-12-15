"""Recognize and expand refrains for the website only; never change PDF input."""
from dataclasses import dataclass, field
import re
import unicodedata

import make_pdf


def normalized(text):
    text = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


# A definition ends at a blank line or the next section heading. A bare
# Refren/R/Chorus is a reference, unless it introduces the first definition.
MARKER = re.compile(
    r"^(?:refren|chorus|r(?=\s|\d|:|$))\s*(?P<id>\d+(?![\dx×]))?\s*"
    r"(?P<count>(?:[x×]\s*\d+|\d+\s*[x×]))?\s*"
    r"(?:\((?:dupa fiecare|after each) (?P<mode>vers|strofa|line|stanza)\))?"
    r"\s*(?P<colon>:)?\s*(?P<inline>.*)$", re.I)
SECTION = re.compile(
    r"^(?:intro|outro|coda|bridge|punte|solo|instrumental|interludiu|"
    r"prerefren|pre-chorus|strofa|verse)\b", re.I)
VERSE = re.compile(r"^(?:\d{1,2}\.|(?:strofa|verse)\s*\d*\s*:?)$", re.I)


@dataclass
class Block:
    kind: str
    lines: list = field(default_factory=list)
    key: str = ""
    count: int = 1
    mode: str = ""
    header: str = ""


def marker(line):
    if not make_pdf.is_text(line):
        return None
    match = MARKER.fullmatch(normalized(line.strip()))
    if not match or (match['inline'] and not match['colon']):
        return None
    count = int(re.search(r"\d+", match['count'])[0]) if match['count'] else 1
    # Keep implausible instructions verbatim instead of creating huge pages.
    if not 1 <= count <= 16:
        return None
    inline = line.split(":", 1)[1].strip() if match['colon'] else ""
    return match['id'] or "", count, match['mode'] or "", inline, bool(match['colon'])


def split_blocks(lines):
    blocks, current = [], None
    known = set()
    for line in lines:
        if not make_pdf.is_text(line):
            blocks.append(Block("other", [line]))
            current = None
        elif not line.strip():
            blocks.append(Block("blank", [line]))
            current = None
        elif (m := marker(line)):
            key, count, mode, inline, colon = m
            definition = colon or key not in known
            leading_chords = []
            if inline and current and current.lines and make_pdf.is_chord_line(current.lines[-1]):
                leading_chords = [current.lines.pop()]
            current = Block("chorus" if definition else "reference",
                            leading_chords + ([inline] if inline else []), key, count, mode, line)
            blocks.append(current)
            if definition:
                known.add(key)
            else:
                current.lines = [line]
                current = None
        elif VERSE.fullmatch(normalized(line.strip())):
            current = Block("verse", [line])
            blocks.append(current)
        elif SECTION.match(normalized(line.strip())):
            current = Block("section", [line])
            blocks.append(current)
            # A one-line intro chord progression is followed by the lyrics,
            # sometimes without a blank separator in the older transcriptions.
            if ":" in line and make_pdf.is_chord_line(line.split(":", 1)[1]):
                current = None
        else:
            if current is None:
                current = Block("verse")
                blocks.append(current)
            current.lines.append(line)
    for block in blocks:
        if block.kind == "chorus" and not block.lines:
            block.kind = "reference"
            block.lines = [block.header]
    return [b for b in blocks if b.lines]


def lyric_key(lines):
    """Compare lyrics even when chords, repeat bars or punctuation differ."""
    lyrics = []
    for line in lines:
        if not make_pdf.is_text(line) or make_pdf.is_chord_line(line):
            continue
        if VERSE.fullmatch(normalized(line.strip())):
            continue
        text = make_pdf.INLINE_CHORD_RE.sub("", line)
        text = re.sub(r"[×x]\s*\d+\s*$", "", text)
        text = re.sub(r"[^\w]+", "", normalized(text))
        if text:
            lyrics.append(text)
    return lyrics


def lyric_units(lines):
    """Keep chords-above-lyrics attached when inserting after each lyric."""
    units, pending = [], []
    for line in lines:
        pending.append(line)
        if not make_pdf.is_chord_line(line) and not VERSE.fullmatch(normalized(line.strip())):
            units.append(pending)
            pending = []
    if pending:
        units.append(pending)
    return units


def expand_refrains(lines):
    """Return renderable blocks, leaving the parser's original list untouched.

    One unambiguous refrain defaults to repetition after each stanza. Named
    or differing refrains use explicit references only. Existing sung text
    is recognized before adding a copy, including refrains embedded in verses.
    """
    # Older transcriptions sometimes run every stanza and refrain together.
    # Without stanza separators or numbering there is no reliable endpoint
    # for the definition: retain that arrangement rather than copy its tail.
    if not any(not l.strip() and make_pdf.is_text(l) for l in lines) and not any(
            make_pdf.is_text(l) and VERSE.fullmatch(normalized(l.strip())) for l in lines):
        return [Block("original", list(lines))]
    blocks = split_blocks(lines)
    definitions = [b for b in blocks if b.kind == "chorus" and lyric_key(b.lines)]
    if not definitions:
        return [Block("original", list(lines))]
    first = definitions[0]
    signatures = {(b.key, tuple(lyric_key(b.lines))) for b in definitions}
    automatic = len(signatures) == 1
    # Unsupported arrangements must retain their original instructions.
    if any(make_pdf.is_text(l) and re.match(r"(?i)^(refren|chorus)\b", l.strip())
           and not marker(l) for l in lines):
        automatic = False
    line_mode = first.mode in ("vers", "line") if first.mode else any(
        re.search(r"(?:dupa fiecare vers|fiecare vers .*urmat de)", normalized(l))
        for l in lines if isinstance(l, make_pdf.ProseLine))
    refrain_lyrics = lyric_key(first.lines)
    # Label exact, already-written refrains without changing their chords.
    for b in blocks:
        if b.kind == "verse" and lyric_key(b.lines) == refrain_lyrics:
            b.kind = "chorus"
            b.key = first.key

    def copy_chorus(b, count=None):
        return Block("chorus", list(b.lines), b.key,
                     b.count if count is None else count, b.mode)

    result, known = [], {b.key: b for b in reversed(definitions)}
    for i, block in enumerate(blocks):
        following = next((b for b in blocks[i + 1:] if b.kind != "blank"), None)
        if block.kind == "chorus":
            known[block.key] = block
            result.append(block)
        elif block.kind == "reference" and block.key in known:
            result.append(copy_chorus(known[block.key], block.count))
        elif block.kind == "section" and len(block.lines) == 1 and re.fullmatch(
                r"outro:\s*(?:refren|chorus)", normalized(block.lines[0].strip())):
            result.append(copy_chorus(first))
        elif block.kind == "verse" and automatic:
            units = lyric_units(block.lines) if line_mode else [block.lines]

            def embedded_chorus_end(start):
                if not line_mode:
                    return None
                lyrics = []
                for end in range(start, len(units)):
                    lyrics.extend(lyric_key(units[end]))
                    if len(lyrics) >= len(refrain_lyrics):
                        return end + 1 if lyrics == refrain_lyrics else None
                return None

            j = 0
            while j < len(units):
                end = embedded_chorus_end(j)
                if end is not None:
                    result.append(Block("chorus", [l for u in units[j:end] for l in u], first.key))
                    j = end
                    continue
                unit = units[j]
                result.append(Block("verse", list(unit)))
                lyrics = lyric_key(unit)
                next_lyrics = lyric_key(units[j + 1]) if j + 1 < len(units) else []
                already_present = lyrics[-len(refrain_lyrics):] == refrain_lyrics
                follows = j + 1 == len(units) and following and (
                    following.kind in ("chorus", "reference") or
                    (following.kind == "section" and re.fullmatch(
                        r"outro:\s*(?:refren|chorus)", normalized(following.lines[0].strip()))))
                repeated_line = line_mode and next_lyrics == lyrics
                if (lyrics and not already_present and not follows and not repeated_line
                        and embedded_chorus_end(j + 1) is None):
                    result.append(copy_chorus(first))
                j += 1
        else:
            result.append(block)
    return result
