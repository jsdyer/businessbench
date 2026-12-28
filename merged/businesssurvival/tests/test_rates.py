import json
from pathlib import Path
import sys
import tempfile
import unittest
from html import unescape
from urllib.parse import parse_qs
import re
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build import build, ROOT
from guides import publish, PAGES


class Rates(unittest.TestCase):
    def test_saved_examples_and_complete_tables(self):
        build()
        dist = ROOT / 'dist'
        data = json.loads((dist / 'data/survival.json').read_text())
        for slug, title, _, label, age, a, b in PAGES.values():
            page = unescape((dist / slug / 'index.html').read_text())
            self.assertIn('href="./' + slug + '/"', (dist / 'index.html').read_text())
            self.assertIn('rel="canonical" href="https://coolcode.ca/businesssurvival/' + slug + '/"', page)
            self.assertEqual(page.count('<h1>'), 1)
            for fragment in re.findall('href="../#([^"]+)"', page):
                params = {k: v[0] for k, v in parse_qs(fragment).items()}
                source = data[params['edition']][int(params['group'])]
                self.assertEqual(source['label'], label)
                for key in ('a', 'b'):
                    self.assertIn(params[key], source['series'])
                self.assertEqual(int(params['years']), age)
                self.assertIn(source['source'], page)
            self.assertIn('<th scope="row">' + a + '</th>', page)
        self.assertIn('48.2% after ten', (dist / 'business-survival-rates-canada/index.html').read_text())
        self.assertIn('52%', (dist / 'industry-2002/index.html').read_text())
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'data').mkdir()
            data['2025'][0]['series']['Canada'][5] = -1
            (root / 'data/survival.json').write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                publish(root, {'url':'/businesssurvival/'})
