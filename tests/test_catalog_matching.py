import unittest
from contextlib import redirect_stdout
from io import StringIO
import types
from pathlib import Path

# Test the actual Python program embedded in the deployed workflow.
workflow = (Path(__file__).resolve().parents[1] / '.github/workflows/sync.yml').read_text()
marker = "          cat > /tmp/sync.py <<'PYTHON_SCRIPT'\n"
start = workflow.index(marker) + len(marker)
end = workflow.index('          PYTHON_SCRIPT\n', start)
program = ''.join(line[10:] + '\n' for line in workflow[start:end].splitlines())
module = types.ModuleType('billboard_sync_under_test')
exec(compile(program, 'workflow-sync.py', 'exec'), module.__dict__)
select_song, catalog_title = module.select_song, module.catalog_title



def recording(title, artists, video_id='official'):
    return dict(title=title, artists=[{'name': a} for a in artists],
                videoId=video_id, album={'name': 'Official album'},
                videoType='MUSIC_VIDEO_TYPE_ATV')


class Search:
    def __init__(self, results):
        self.results = results

    def search(self, *args, **kwargs):
        return self.results


class MatchingTests(unittest.TestCase):
    def select(self, title, artist, results):
        with redirect_stdout(StringIO()):
            return select_song(Search(results), dict(title=title, artist=artist))

    def test_morgan_wallen_album_annotation_from_failed_run(self):
        selected = self.select('Last Thing You Need', 'Morgan Wallen', [recording(
            'Last Thing You Need (from GTAVI: The Album)',
            ['Morgan Wallen', 'Grand Theft Auto VI'])])
        self.assertEqual(selected['videoId'], 'official')

    def test_soundtrack_and_feature_with_comma_separated_chart_artists(self):
        selected = self.select('Flower In A Hurricane',
            'Justice, Tame Impala, SZA & King Gizzard & The Lizard Wizard', [recording(
                'Flower In A Hurricane [From GTAVI: Original Score] (feat. King Gizzard & the Lizard Wizard)',
                ['Justice', 'Tame Impala', 'SZA', 'Grand Theft Auto VI'])])
        self.assertEqual(selected['videoId'], 'official')

    def test_source_annotation_after_feature(self):
        selected = self.select('Dracula', 'Tame Impala & JENNIE', [recording(
            'Dracula (feat. JENNIE) [From Original Score]', ['Tame Impala'])])
        self.assertEqual(selected['videoId'], 'official')

    def test_missing_collaborator_still_rejected(self):
        with self.assertRaises(ValueError):
            self.select('Flower In A Hurricane', 'Justice, Tame Impala, SZA & King Gizzard & The Lizard Wizard',
                [recording('Flower In A Hurricane [From GTAVI: Original Score]', ['Justice', 'Tame Impala'])])

    def test_covers_and_different_performances_still_rejected(self):
        for suffix in ('(Live)', '(Acoustic)', '(Instrumental)', '(Karaoke)',
                       '(Remix)', '(Sped Up)', '(Slowed)', '(Demo)',
                       '(From Live Sessions)', '(From Acoustic Sessions)'):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                self.select('Last Thing You Need', 'Morgan Wallen', [recording(
                    'Last Thing You Need ' + suffix, ['Morgan Wallen'])])
        with self.assertRaises(ValueError):
            self.select('Last Thing You Need', 'Morgan Wallen', [recording(
                'Last Thing You Need (from GTAVI: The Album)', ['Cover Band'])])

    def test_real_parenthetical_title_preserved(self):
        self.assertEqual(catalog_title("See You On Monday (You're Lost)")[0],
                         "See You On Monday (You're Lost)")
        self.assertEqual(self.select("See You On Monday (You're Lost)", 'Tame Impala',
            [recording("See You On Monday (You're Lost)", ['Tame Impala'])])['videoId'], 'official')

    def test_unknown_suffix_not_removed(self):
        with self.assertRaises(ValueError):
            self.select('Last Thing You Need', 'Morgan Wallen', [recording(
                'Last Thing You Need (Alternate Take)', ['Morgan Wallen'])])

    def test_existing_dracula_and_band_credits(self):
        for title, artist, candidate in [
            ('Dracula', 'Tame Impala & JENNIE', recording('Dracula (feat. JENNIE)', ['Tame Impala'])),
            ('Monster Mash', 'Bobby "Boris" Pickett And The Crypt-Kickers', recording(
                'Monster Mash', ['Bobby "Boris" Pickett', 'The Crypt-Kickers']))]:
            self.assertEqual(self.select(title, artist, [candidate])['videoId'], 'official')


if __name__ == '__main__':
    unittest.main()
