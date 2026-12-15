import copy
from pathlib import Path
import unittest

import make_pdf
from generate_html import render_song_body, song_page, build_song_filenames
from html_refrains import expand_refrains, lyric_key, marker


def refrains(lines):
    return [b for b in expand_refrains(lines) if b.kind == "chorus"]


class RefrainTests(unittest.TestCase):
    def test_stanzas_and_explicit_references_do_not_double(self):
        lines = ['[C]One', '', 'Refren:', '[G]Sing', '', '[C]Two', '',
                 'Refren', '', '[C]Three']
        result = refrains(lines)
        self.assertEqual(len(result), 3)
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

    def test_already_present_chorus_with_other_chords_and_punctuation(self):
        lines = ['Refren:', '||: [C]Cântăm! :||', '', '[C]One', '[G]Cântăm.', '',
                 '[C]Two', '', '[Dm]Cântăm']
        self.assertEqual(len(refrains(lines)), 2)

    def test_verse_without_refrain_is_untouched(self):
        lines = ['[C]One', '', '[G]Two']
        self.assertEqual(expand_refrains(lines)[0].lines, lines)

    def test_numbered_refrains_resolve_without_inventing_an_order(self):
        lines = ['Refren 1:', '[C]First', '', 'Refren 2:', '[G]Second', '',
                 '[Am]Verse', '', 'Refren 2']
        result = refrains(lines)
        self.assertEqual([b.lines for b in result], [['[C]First'], ['[G]Second'], ['[G]Second']])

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

    def test_unseparated_transcription_is_not_guessed(self):
        lines = ['One', 'Refren:', 'Sing', 'Two', 'Refren']
        self.assertEqual(expand_refrains(lines)[0].lines, lines)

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

    def test_actual_carols_and_stable_storage_identity(self):
        songs = make_pdf.parse(str(Path(__file__).parent.parent / 'Caiet-chitara.md'))[1]
        by_title = {s['title']: s for s in songs}
        expected = {'Astăzi s-a născut Hristos': 4, 'Seara de Crăciun': 14,
                    'Zoriori de ziuă': 10, 'Domn Domn să-nălțăm': 1,
                    'Coborât-o coborât': 15, 'Pe strada din Viflaim': 10,
                    'Iarăși flori dalbe': 20, 'Last Christmas': 6}
        for title, count in expected.items():
            with self.subTest(title=title):
                self.assertEqual(len(refrains(by_title[title]['body'])), count)
        song = by_title['Seara de Crăciun']
        before = copy.deepcopy(song)
        page = song_page(song, build_song_filenames(songs), None, None, songs)
        self.assertIn('data-song-key="Seara de Crăciun || ', page)
        self.assertIn('autoscroll.js', page)
        self.assertEqual(song, before)


if __name__ == '__main__':
    unittest.main()
