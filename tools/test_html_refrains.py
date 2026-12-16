import copy
from pathlib import Path
import re
import unittest

import make_pdf
from generate_html import render_song_body, song_page, build_song_filenames
from html_refrains import expand_refrains, lyric_key, marker, split_blocks


def refrains(lines):
    return [b for b in expand_refrains(lines) if b.kind == "chorus"]


class RefrainTests(unittest.TestCase):
    def test_explicit_references_disable_automatic_repetition(self):
        lines = ['[C]One', '', 'Refren:', '[G]Sing', '', '[C]Two', '',
                 'Refren', '', '[C]Three']
        result = refrains(lines)
        self.assertEqual(len(result), 2)
        self.assertTrue(all(b.lines == ['[G]Sing'] for b in result))

    def test_chorus_before_first_verse_and_last_verse(self):
        self.assertEqual(len(refrains(['R:', 'Sing', '', 'One', '', 'Two'])), 3)

    def test_inline_legacy_and_numbered_verse_markers(self):
        blocks = expand_refrains(['1.', 'One', 'CHORUS: Sing', '2.', 'Two'])
        self.assertEqual(len([b for b in blocks if b.kind == 'chorus']), 2)
        self.assertEqual([b.lines for b in blocks if b.kind == 'chorus'], [['Sing'], ['Sing']])

    def test_named_stanzas_are_not_interludes(self):
        lines = ['Strofa 1:', 'One', 'Refren:', 'Sing', 'Strofa 2:', 'Two']
        self.assertEqual(len(refrains(lines)), 2)

    def test_line_mode_keeps_chords_with_lyrics(self):
        blocks = expand_refrains(['Refren (după fiecare vers):', '[G]Sing', '',
                                 'C', 'One', 'Dm', 'Two'])
        self.assertEqual([(b.kind, b.lines) for b in blocks if b.kind != 'blank'], [
            ('chorus', ['[G]Sing']), ('verse', ['C', 'One']),
            ('chorus', ['[G]Sing']), ('verse', ['Dm', 'Two']), ('chorus', ['[G]Sing'])])

    def test_line_mode_from_note_and_repeated_opening_line(self):
        lines = ['C', 'One', 'C', 'One', 'Refren:', '[G]Sing', '', '[Dm]Two',
                 make_pdf.ProseLine('Notă: Refrenul se repetă după fiecare vers.')]
        self.assertEqual(len(refrains(lines)), 2)

    def test_line_mode_preserves_embedded_multiline_chorus(self):
        lines = ['Refren (după fiecare vers):', '[G]Sing', '[C]Along', '',
                 '[Am]One', '[Dm]Sing', '[G]Along', '[C]Two']
        result = refrains(lines)
        self.assertEqual([b.lines for b in result],
                         [['[G]Sing', '[C]Along'], ['[Dm]Sing', '[G]Along'], ['[G]Sing', '[C]Along']])

    def test_a_matching_last_line_is_part_of_the_stanza(self):
        lines = ['Refren:', '||: [C]Cântăm! :||', '', '[C]One', '[G]Cântăm.', '',
                 '[C]Two', '', '[Dm]Cântăm']
        self.assertEqual([b.lines for b in refrains(lines)],
                         [['||: [C]Cântăm! :||'], ['||: [C]Cântăm! :||'], ['[Dm]Cântăm']])

    def test_verse_without_refrain_is_untouched(self):
        lines = ['[C]One', '', '[G]Two']
        self.assertEqual(expand_refrains(lines)[0].lines, lines)

    def test_numbered_refrains_resolve_without_inventing_an_order(self):
        lines = ['Refren 1:', '[C]First', '', 'Refren 2:', '[G]Second', '',
                 '[Am]Verse', '', 'Refren 2', 'Refren 1']
        result = refrains(lines)
        self.assertEqual([b.lines for b in result],
                         [['[C]First'], ['[G]Second'], ['[G]Second'], ['[C]First']])

    def test_repeat_counts_are_not_refrain_numbers(self):
        for label in ['Refren x2:', 'Refren 2X:', 'Chorus 2x', 'R:']:
            with self.subTest(label=label):
                self.assertEqual(marker(label)[0], '')
        self.assertEqual(marker('Refren 1 x2:')[:2], ('1', 2))
        self.assertEqual(marker('R1:')[0], '1')
        self.assertEqual(marker('Refren 2X:')[1], 2)

    def test_tabs_prose_outros_and_interludes_are_not_stanzas(self):
        tab = make_pdf.TabLine('E|--0--|')
        note = make_pdf.ProseLine('Notă: ritm 4/4')
        lines = ['Intro: C G', 'C', 'One', '', 'Refren:', '[G]Sing', '',
                 'C G', '', tab, note, 'Outro:', '[G]Ending']
        result = expand_refrains(lines)
        self.assertEqual(len([b for b in result if b.kind == 'chorus']), 1)
        self.assertTrue(any(tab is l for b in result for l in b.lines))
        self.assertTrue(any(note is l for b in result for l in b.lines))

    def test_outro_reference_and_empty_colon_reference(self):
        for ending in ['Outro: refren', 'Refren:']:
            lines = ['One', '', 'Refren:', '[G]Sing', '', 'Two', '', ending]
            self.assertEqual(len(refrains(lines)), 2)

    def test_unknown_reference_stays_visible(self):
        lines = ['One', 'Refren 2 + 1']
        self.assertEqual(expand_refrains(lines)[0].lines, lines)

    def test_headings_delimit_adjacent_definitions_and_references(self):
        lines = ['Intro:', 'C G', 'Bridge 1 x2:', 'Cross over', 'Outro:', 'Farewell',
                 'Intro', 'Bridge 1', 'Bridge 1 x3', 'Outro']
        self.assertEqual([(b.section, b.count, b.lines) for b in expand_refrains(lines)], [
            ('intro', None, ['C G']), ('bridge', 2, ['Cross over']),
            ('outro', None, ['Farewell']), ('intro', None, ['C G']),
            ('bridge', 2, ['Cross over']), ('bridge', 3, ['Cross over']),
            ('outro', None, ['Farewell'])])

    def test_intro_reference_copies_tablature_and_its_chords(self):
        tab = make_pdf.TabLine('E|--0--|')
        lines = [make_pdf.ProseLine('Intro:'), tab, 'Am G', '', 'Intro x2']
        blocks = expand_refrains(lines)
        self.assertEqual([b.lines for b in blocks if b.section == 'intro'], [[tab], [tab]])
        rendered = render_song_body({'converted': False, 'body': lines})
        self.assertEqual(rendered.count('E|--0--|'), 2)
        self.assertIn('Intro ×2:', rendered)

    def test_intro_chords_in_prose_can_be_transposed_and_recalled(self):
        songs = make_pdf.parse(str(Path(__file__).parent.parent / 'Caiet-chitara.md'))[1]
        song = next(s for s in songs if s['title'] == 'Singur de Crăciun')
        intro = next(b.lines[0] for b in expand_refrains(song['body']) if b.section == 'intro')
        self.assertIsInstance(intro, make_pdf.ProseLine)
        self.assertEqual(intro, '`Am` `G` `C` `Dm` `E` `E`')
        self.assertEqual(render_song_body(song).count('<span class="prose" data-beats="24">Intro:'), 2)
        transposed = make_pdf.transpose_song(song, 'Bm')
        transposed_intro = next(line for line in transposed['body'] if line.startswith('Intro:'))
        self.assertEqual(transposed_intro, 'Intro: `Bm` `A` `D` `Em` `F#` `F#`')
        self.assertEqual(render_song_body(transposed).count(
            '<span class="prose" data-beats="24">Intro: <span class="ch" data-chord="Bm">Bm</span>'), 2)

    def test_bridge_references_do_not_disable_the_automatic_refrain(self):
        lines = ['One', '', 'Refren:', 'Sing', '', 'Bridge:', 'Cross over', '',
                 'Two', '', 'Bridge']
        self.assertEqual([b.lines for b in refrains(lines)], [['Sing'], ['Sing']])

    def test_inline_chorus_keeps_its_native_chord_row(self):
        lines = ['One', '', 'C   G', 'CHORUS: Sing along', '', 'Two']
        self.assertEqual([b.lines for b in refrains(lines)],
                         [['C   G', 'Sing along'], ['C   G', 'Sing along']])

    def test_html_repeats_keep_transposable_chords_and_input_immutable(self):
        song = {'converted': True, 'body': ['[C]One', '', 'Refren:', '[G]Sing', '', '[C]Two']}
        before = copy.deepcopy(song)
        rendered = render_song_body(song)
        self.assertEqual(rendered.count('data-chord="G"'), 2)
        self.assertEqual(rendered.count('class="chorus"'), 2)
        self.assertEqual(song, before)

    def test_derulare_times_the_intro_and_lyrics_but_skips_explanatory_notes(self):
        body = ['Intro: C G', '', make_pdf.TabLine('E|--0--|'),
                make_pdf.ProseLine('Notă despre ritm.'), '1.', 'C G',
                'Am venit să colindăm', '', 'Refren:', '[Am]Cântăm a[G]cum', '',
                '2.', 'Colinde', '', 'Refren']
        for converted in (False, True):
            with self.subTest(converted=converted):
                rendered = render_song_body({'converted': converted, 'body': body})
                self.assertIn('data-meter="4/4"', rendered)
                self.assertEqual(re.findall(r'data-beats="(\d+)"', rendered),
                                 ['8', '8', '8', '4', '8'])
                if not converted:
                    self.assertRegex(rendered, r'data-chord-row>.*?</span><span class="ln" data-beats="8"')

    def test_derulare_reads_the_meter_and_counts_marked_beats(self):
        body = [make_pdf.ProseLine('Notă: Acordaj standard, măsura 3/4.'),
                'Scurt', '[C]Cân^tăm a[G]cum ^', '[C]Mai ^cântăm']
        for converted in (False, True):
            with self.subTest(converted=converted):
                rendered = render_song_body({'converted': converted, 'body': body})
                self.assertIn('data-meter="3/4"', rendered)
                self.assertEqual(re.findall(r'data-beats="([^"]+)"', rendered), ['3', '12', '6'])
        rendered = render_song_body({'converted': True, 'body': [
            make_pdf.ProseLine('Măsura: 6/8'), '[C]Cân^tăm a[G]cum ^']})
        self.assertIn('data-meter="6/8"', rendered)
        self.assertIn('data-beats="12"', rendered)

    def test_derulare_quick_chord_changes_share_a_measure(self):
        body = ['Măsura 3/4', '[C]Cân^=[G]=[C]tăm']
        rendered = render_song_body({'converted': True, 'body': body})
        self.assertEqual(re.findall(r'data-beats="([^"]+)"', rendered), ['6'])

    def test_derulare_repeats_a_progression_written_as_an_intro_note(self):
        body = [make_pdf.ProseLine('Intro x2: `C` `G`'), '[C]Cântăm']
        rendered = render_song_body({'converted': True, 'body': body})
        self.assertEqual(re.findall(r'data-beats="([^"]+)"', rendered), ['8', '4'])
        self.assertEqual(re.findall(r'data-repeat-marks="([^"]*)"', rendered), ['[[0,0]]', '[[0,2]]'])

    def test_derulare_translates_counted_sections_and_locates_existing_repeat_bars(self):
        body = ['1.x2', 'C G', 'Am venit', '', 'Refren x2:', '[Am]Cântăm acum', '',
                'Refren x3', '', '2.', '[E]Te găsesc ||: în [G]prag :||']
        for converted in (False, True):
            with self.subTest(converted=converted):
                rendered = render_song_body({'converted': converted, 'body': body})
                self.assertNotIn('1.x2', rendered)
                self.assertIn(':|| ×3', rendered)
                marks = re.findall(r'data-repeat-marks="([^"]*)"', rendered)
                self.assertEqual(marks, ['[[0,0],[8.0,2]]', '[[0,0],[4.0,2]]',
                                         '[[0,0],[4.0,3]]', '[[4.0,0],[8.0,2]]'])

    def test_actual_carols_and_stable_storage_identity(self):
        songs = make_pdf.parse(str(Path(__file__).parent.parent / 'Caiet-chitara.md'))[1]
        by_title = {s['title']: s for s in songs}
        expected = {'Astăzi s-a născut Hristos': 4, 'Seara de Crăciun': 14,
                    'Zoriori de ziuă': 10, 'Domn Domn să-nălțăm': 5,
                    'Coborât-o coborât': 15, 'Pe strada din Viflaim': 10,
                    'Ostașii luminii colindă': 3,
                    'Iarăși flori dalbe': 20, 'Last Christmas': 6}
        for title, count in expected.items():
            with self.subTest(title=title):
                self.assertEqual(len(refrains(by_title[title]['body'])), count)
        ostașii = expand_refrains(by_title['Ostașii luminii colindă']['body'])
        self.assertEqual([b.kind for b in ostașii if b.kind in ('verse', 'chorus')],
                         ['verse', 'verse', 'chorus'] * 3)
        domn = expand_refrains(by_title['Domn Domn să-nălțăm']['body'])
        self.assertEqual([b.kind for b in domn if b.kind in ('verse', 'chorus')],
                         ['chorus'] + ['verse', 'chorus'] * 4)
        self.assertTrue(all(len(lyric_key(b.lines)) == 4 for b in domn if b.kind == 'verse'))
        eleanor = by_title['Eleanor Rigby']
        self.assertEqual([b.key for b in refrains(eleanor['body'])], ['1', '2', '2', '1', '2'])
        self.assertIn('vocea a II-a', render_song_body(eleanor))
        balada = render_song_body(by_title['Balada fulgerată de vânt'])
        self.assertEqual(re.findall(r'data-beats="([^"]+)"', balada)[:6],
                         ['20', '12', '20', '12', '20', '12'])
        self.assertIn('data-repeat-marks="[[12.0,2]]"', balada)
        self.assertEqual(balada.count('data-repeat-marks="[[0,0]]"'), 6)
        self.assertEqual(balada.count('data-repeat-marks='), 12)
        song = by_title['Seara de Crăciun']
        before = copy.deepcopy(song)
        page = song_page(song, build_song_filenames(songs), None, None, songs)
        self.assertIn('data-song-key="Seara de Crăciun || ', page)
        self.assertIn('autoscroll.js', page)
        self.assertEqual(song, before)

    def test_songbook_section_references_use_the_documented_syntax(self):
        songs = make_pdf.parse(str(Path(__file__).parent.parent / 'Caiet-chitara.md'))[1]
        canonical = re.compile(r'(Intro|Refren|Bridge|Outro)( \d+)?( x[1-9]\d*)?(:.*)?')
        for song in songs:
            blocks = [b for b in split_blocks(song['body']) if b.section]
            definitions = {(b.section, b.key) for b in blocks if b.kind != 'reference'}
            for block in blocks:
                match = canonical.fullmatch(block.header)
                self.assertIsNotNone(match, (song['title'], block.header))
                if block.kind == 'reference':
                    self.assertIsNone(match[4], (song['title'], block.header))
                    self.assertIn((block.section, block.key), definitions, song['title'])


if __name__ == '__main__':
    unittest.main()
