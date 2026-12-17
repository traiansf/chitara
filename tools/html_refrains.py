"""Expand song section references and place refrains for the HTML view."""
from dataclasses import dataclass, field, replace
import re
import unicodedata

import make_pdf


def normalized(text):
    text = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


# A colon introduces a definition that runs to a blank line or another
# heading. The same label without a colon references that definition.
MARKER = re.compile(
    r"^(?P<section>refren|chorus|r(?=\s|\d|:|$)|bridge|punte|intro|outro)"
    r"\s*(?P<id>\d+(?![\dx×]))?\s*"
    r"(?P<count>(?:[x×]\s*\d+|\d+\s*[x×]))?\s*"
    r"(?:\((?:(?:dupa fiecare|after each) (?P<mode>vers|strofa|line|stanza)"
    r"|(?P<middle>la mijlocul (?:fiecarei )?strofe|in the middle of each stanza))\))?"
    r"\s*(?P<colon>:)?\s*(?P<inline>.*)$", re.I)
SECTION_ALIASES = {"chorus": "refren", "r": "refren", "punte": "bridge"}
SECTION = re.compile(
    r"^(?:intro|outro|coda|bridge|punte|solo|instrumental|interludiu|"
    r"prerefren|pre-chorus|strofa|verse)\b", re.I)
VERSE = re.compile(
    r"^(?:\d{1,2}\.|(?:strofa|verse)\s*\d*)(?:\s*(?P<repeat>[x×]\s*(?P<count>[1-9]\d*)))?\s*:?$",
    re.I,
)


@dataclass
class Block:
    kind: str
    lines: list = field(default_factory=list)
    key: str = ""
    count: int | None = 1
    mode: str = ""
    header: str = ""
    section: str = ""


def marker(line):
    if isinstance(line, make_pdf.TabLine):
        return None
    text = normalized(line.strip())
    if re.fullmatch(r"outro:\s*(?:refren|chorus)", text):
        text = "refren"
    match = MARKER.fullmatch(text)
    if not match or (match['inline'] and not match['colon']):
        return None
    count = int(re.search(r"\d+", match['count'])[0]) if match['count'] else None
    if count == 0:
        return None
    inline = line.split(":", 1)[1].strip() if match['colon'] else ""
    section = SECTION_ALIASES.get(match['section'], match['section'])
    mode = "middle" if match['middle'] else match['mode'] or ""
    return match['id'] or "", count, mode, inline, bool(match['colon']), section


def split_blocks(lines):
    blocks, current = [], None
    for line in lines:
        if (current and current.lines and isinstance(current.lines[-1], make_pdf.TabLine)
                and not isinstance(line, make_pdf.TabLine)):
            current = None
        if (m := marker(line)):
            key, count, mode, inline, colon, section = m
            leading_chords = []
            if (inline and current and current.lines and make_pdf.is_text(current.lines[-1])
                    and make_pdf.is_chord_line(current.lines[-1])):
                leading_chords = [current.lines.pop()]
            kind = "chorus" if section == "refren" else "section"
            body = leading_chords
            if inline:
                body.append(type(line)(inline))
            if not colon:
                kind = "reference"
                body = [line]
            current = Block(kind, body, key, count, mode, line, section)
            blocks.append(current)
            if (not colon or (inline and section != "refren" and (
                    make_pdf.is_chord_line(inline) or isinstance(line, make_pdf.ProseLine)))):
                current = None
        elif isinstance(line, make_pdf.TabLine) and current and current.section:
            current.lines.append(line)
        elif not make_pdf.is_text(line):
            blocks.append(Block("other", [line]))
            current = None
        elif not line.strip():
            blocks.append(Block("blank", [line]))
            current = None
        elif (verse := VERSE.fullmatch(normalized(line.strip()))):
            current = Block("verse", [line], count=int(verse["count"] or 1))
            blocks.append(current)
        elif SECTION.match(normalized(line.strip())):
            current = Block("section", [line])
            blocks.append(current)
        else:
            if current is None:
                current = Block("verse")
                blocks.append(current)
            current.lines.append(line)
    for block in blocks:
        if block.section and not block.lines:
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

    Explicit references control placement. A single refrain without references
    defaults to repetition after each stanza, or after each line, or in the
    middle of each stanza when its heading says so (`Refren (la mijlocul
    fiecărei strofe):`); a middle refrain written ahead of the stanzas is only
    a definition, not sung on its own. A matching line at the end of a stanza
    is part of that stanza.
    """
    blocks = split_blocks(lines)
    definitions = [b for b in blocks if b.section and b.kind != "reference"]
    if not definitions and not any(b.kind == "verse" and b.count > 1 for b in blocks):
        return [Block("original", list(lines))]
    choruses = [b for b in definitions if b.kind == "chorus"]
    first = choruses[0] if choruses else None
    signatures = {(b.key, tuple(lyric_key(b.lines) or b.lines)) for b in choruses}
    automatic = len(signatures) == 1 and not any(
        b.kind == "reference" and b.section == "refren" for b in blocks)
    # Unsupported arrangements must retain their original instructions.
    if any(make_pdf.is_text(l) and re.match(r"(?i)^(refren|chorus)\b", l.strip())
           and not marker(l) for l in lines):
        automatic = False
    line_mode = first.mode in ("vers", "line") if first and first.mode else any(
        re.search(r"(?:dupa fiecare vers|fiecare vers .*urmat de)", normalized(l))
        for l in lines if isinstance(l, make_pdf.ProseLine))
    middle_mode = automatic and first is not None and first.mode == "middle"
    refrain_lyrics = lyric_key(first.lines) if first else []
    # Label exact, already-written refrains without changing their chords.
    for b in blocks:
        if refrain_lyrics and b.kind == "verse" and lyric_key(b.lines) == refrain_lyrics:
            b.kind = "chorus"
            b.key = first.key

    result = []
    known = {(b.section, b.key): b for b in reversed(definitions)}
    for i, block in enumerate(blocks):
        identity = block.section, block.key
        if block.section and block.kind != "reference":
            known[identity] = block
            if not (middle_mode and block is first and not any(
                    b.kind == "verse" for b in blocks[:i])):
                result.append(block)
        elif block.kind == "reference" and identity in known:
            definition = known[identity]
            result.append(replace(definition, count=block.count or definition.count))
        elif block.kind == "verse" and middle_mode:
            units = lyric_units(block.lines)
            sung = [k for k, u in enumerate(units) if lyric_key(u)]
            if len(sung) < 2:
                result.append(block)
                continue
            split = sung[(len(sung) + 1) // 2 - 1] + 1
            result.append(replace(block, lines=[l for u in units[:split] for l in u]))
            result.append(first)
            result.append(replace(block, lines=[l for u in units[split:] for l in u]))
        elif block.kind == "verse" and automatic:
            following = next((b for b in blocks[i + 1:] if b.kind != "blank"), None)
            verse_line_mode = line_mode and block.count == 1
            units = lyric_units(block.lines) if verse_line_mode else [block.lines]

            def embedded_chorus_end(start):
                if not verse_line_mode or not refrain_lyrics:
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
                result.append(replace(block, lines=list(unit)))
                lyrics = lyric_key(unit)
                next_lyrics = lyric_key(units[j + 1]) if j + 1 < len(units) else []
                follows = j + 1 == len(units) and following and following.kind == "chorus"
                repeated_line = verse_line_mode and next_lyrics == lyrics
                if (lyrics and not follows and not repeated_line
                        and embedded_chorus_end(j + 1) is None):
                    result.append(first)
                j += 1
        else:
            result.append(block)
    return result
