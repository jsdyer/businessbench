import csv
from html import escape
from datetime import datetime
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from chart import chart_data, location_chart, revenue_chart
from build import BASE, build, margin, money, read_data, regional_margins
from collectors.ised import dataset, discover, number, urls_for, revenue_edges


class PublishedBenchmarks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.meta = read_data(ROOT)
        build(ROOT)
        cls.site = ROOT / "dist"

    def test_every_page_uses_the_project_mark(self):
        mark = self.site / "bench.svg"
        self.assertTrue(mark.is_file())
        for path in self.site.rglob("*.html"):
            icon = re.search(r'<link rel="icon" href="([^"?]+)', path.read_text())
            self.assertIsNotNone(icon, path)
            self.assertEqual((path.parent / icon[1]).resolve(), mark)

    def test_dataset_describes_the_financial_cohort_and_download(self):
        page = (self.site / "index.html").read_text()
        self.assertIn('./records/5415/?area=12#financial-profile', page)
        self.assertIn('./records/722511/?area=00#financial-profile', page)
        graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page).group(1))["@graph"]
        item, = (node for node in graph if node["@type"] == "Dataset")
        self.assertIn(str(self.meta["year"]), item["description"])
        self.assertIn("$30,000 to $5 million", item["description"])
        self.assertIn("incorporated and unincorporated", item["description"])
        self.assertEqual(item["isBasedOn"], self.meta["source"])
        self.assertEqual(item["distribution"]["contentUrl"], BASE + "data/benchmarks.csv")
        self.assertTrue((self.site / "data/benchmarks.csv").is_file())

    def test_no_indexable_dead_ends_or_alias_duplicates(self):
        urls = [
            e.text
            for e in ET.parse(self.site / "sitemap.xml").iter()
            if e.tag.endswith("}loc")
        ]
        self.assertEqual(
            set(urls),
            {BASE, BASE + "compare/", BASE + "fees.html", BASE + "rent-and-profit/", BASE + "records/"}
            | {BASE + "records/" + code + "/" for code in self.rows},
        )
        self.assertEqual(len(urls), len(set(urls)))
        directory = (self.site / "records/index.html").read_text()
        for code, row in self.rows.items():
            route = "records/" + code + "/"
            self.assertIn('href="./' + code + '/"', directory)
            page = (self.site / route / "index.html").read_text()
            self.assertIn(f'<link rel="canonical" href="{BASE}{route}">', page)
            self.assertIn(money(row["areas"]["00"]["mean"][0]), page)
            self.assertEqual(page.count('id="industry-find"'), 1)
            self.assertLess(page.index('id="industry-find"'), page.index('id="financial-profile"'))
            self.assertIn(f'<h1 class="industry-name">{escape(row["name"])}</h1>', page)
            self.assertEqual(page.count('<h1'), 1)
            self.assertIn('href="../../records/"', page)
            for alias in row["aliases"]:
                self.assertNotIn(alias, self.rows)

    def test_two_industries_use_the_published_profiles(self):
        data = json.loads((self.site / 'data/compare.json').read_text())
        self.assertEqual({r['code'] for r in data['rows']}, set(self.rows))
        for row in data['rows']:
            areas = self.rows[row['code']]['areas']
            self.assertEqual(set(row['areas']), set(areas))
            for key, group in row['areas'].items():
                self.assertEqual(group, {k:areas[key][k] for k in ['n','q','mean','profitable']})
        page = (self.site / 'compare/index.html').read_text()
        self.assertIn(BASE + 'compare/', page)
        self.assertIn('National example', page)
        self.assertIn('compare/?left=54192', (self.site / 'index.html').read_text())

    def test_rent_scenarios_follow_all_saved_regions(self):
        inputs = json.loads((self.site / 'data/rent.json').read_text())
        self.assertEqual({r['code'] for r in inputs['rows']}, set(self.rows))
        for row in inputs['rows']:
            source = self.rows[row['code']]['areas']
            self.assertEqual(set(row['areas']), set(source))
            for area, values in row['areas'].items():
                self.assertEqual(values['rent'], source[area]['mean'][5])
                self.assertEqual(values['profit'], source[area]['mean'][2])
                self.assertEqual(values['grades'], [source[area]['q'][5], source[area]['q'][2]])
        page = (self.site / 'rent-and-profit/index.html').read_text()
        self.assertIn(BASE + 'rent-and-profit/', page)
        self.assertIn(self.meta['resources']['expenses'], page)
        self.assertIn(str(self.meta['year']), page)
        self.assertIn('What if rent rose 30%', page)

    def test_national_restaurant_location_counts_are_separate_from_financial_cohort(self):
        page = (self.site / 'records/7225/index.html').read_text()
        data = json.loads((ROOT / 'data/restaurant-locations.json').read_text())
        table = page.split('<table id="restaurant-count">')[1].split('</table>')[0]
        for pair in data["counts"].values():
            for number in pair:
                self.assertIn(f">{number:,}</td>", table)
        self.assertIn(data["reference_period"], table)
        self.assertIn("With employees", table)
        self.assertIn("Without employees", table)
        self.assertIn('records/industry-7225/', page)
        self.assertIn('href="../7225/#restaurant-count"',
                      (self.site / "records/722511/index.html").read_text())

    def test_chart_handles_losses_suppression_and_expenses_over_revenue(self):
        national = {"mean": [1000, 600, 400, 300, 300], "q": ["A"] * 5}
        region = {"mean": [800, None, -166, None, 966], "q": ["B"] * 5}
        areas = {"00": national, "35": region}
        chart = chart_data(areas)
        self.assertEqual(chart["35"]["values"], [None, 120.75, -20.75])
        self.assertEqual((chart["35"]["low"], chart["35"]["high"]), (-30, 130))
        static = revenue_chart({"name": "Example", "areas": areas}, 2024, chart)
        self.assertIn("$40.00", static)
        self.assertNotIn("nan", static)
        self.assertIn("0 locations", location_chart(
            {"7225": [0, 5], "722511": [0, 1], "722512": [0, 4]}, "Test edition"))

    def test_search_preview_and_regional_comparison_use_the_saved_cohort(self):
        for code in ("44111", "54194", "8111", "722511"):
            page = (self.site / f"records/{code}/index.html").read_text()
            self.assertIn(f"(NAICS {code}) · Canadian profit margins", page.split("</title>")[0])
            desc = page.split('name="description" content="')[1].split('"')[0]
            self.assertIn(str(self.meta["year"]), desc)
            self.assertIn("$30,000 to $5 million", desc)
            row = self.rows[code]["areas"]["00"]
            if "E" not in (row["q"][0], row["q"][2]) and margin(row) is not None:
                self.assertIn(f"{margin(row):.1f}%", desc)
            else:
                self.assertNotIn("Net margin was", desc)
            self.assertIn('href="#regional-margins"', page)
            self.assertEqual(page.count('data-region="'), len(self.rows[code]["areas"]))

    def test_margin_scale_handles_losses_missing_data_and_cautions(self):
        def row(profit, grade="B"):
            return dict(n=10, mean=[1000, None, profit], q=["A", None, grade])
        chart = regional_margins(dict(name="Example", areas={
            "00": row(300), "35": row(-100, "E"), "59": row(None)}), 2024)
        self.assertIn("Margin <strong>-10.0%</strong>", chart)
        self.assertIn('class="loss" style="left:0.0000%;width:25.0000%"', chart)
        self.assertIn("Use with caution (grade E)", chart)
        self.assertIn("Margin <strong>Unavailable</strong>", chart)
        self.assertEqual(chart.count('class="margin-track"'), 2)
        self.assertIn("0.0%", regional_margins(dict(name="Zero", areas={"00":row(0), "35":row(0)}), 2024))
        self.assertIn("Canadian benchmark only", regional_margins(dict(name="One", areas={"00":row(0)}), 2024))

    def test_download_uses_source_units_and_suppression(self):
        with (self.site / "data/benchmarks.csv").open(newline="") as csv_file:
            rows = list(csv.DictReader(csv_file))
        self.assertEqual(len(rows), sum(len(p["areas"]) for p in self.rows.values()))
        report = next(
            r for r in rows if r["naics"] == "7225" and r["geography"] == "Canada"
        )
        actual = self.rows["7225"]["areas"]["00"]
        self.assertEqual(report["reference_year"], str(self.meta["year"]))
        self.assertEqual(report["revenue_cad"], str(actual["mean"][0]))
        self.assertEqual(report["profit_quality"], actual["q"][2])
        self.assertEqual(report["revenue_25th_cutoff_cad"], str(actual["revenue_edges"][1]))
        self.assertEqual(report["bottom_quartile_mean_profit_cad"], str(actual["quartile_profits"][0]))
        for row in rows:
            self.assertEqual(row["minimum_revenue_cad"], "30000")
            self.assertEqual(row["maximum_revenue_cad"], "5000000")
        self.assertTrue(any(row["revenue_25th_cutoff_cad"] == "" for row in rows))

    def test_size_groups_are_readable_without_javascript(self):
        page = (self.site / "records/7225/index.html").read_text()
        self.assertIn('href="#by-revenue"',page)
        self.assertEqual(page.count("data-group-margin"),4)
        if self.meta["year"] == 2024:
            self.assertIn("$30,000–$258,000",page)
            self.assertIn("data-group-profit>-$13,000",page)
            self.assertIn("data-group-margin>-9.6%",page)

    def test_margin_preserves_zero_and_missing_figures(self):
        self.assertEqual(margin({"mean": [500, 0, 0]}), 0)
        self.assertIsNone(margin({"mean": [500, 0, None]}))

    def test_home_example_uses_real_data_and_has_public_provenance(self):
        root = (self.site / "index.html").read_text()
        featured = json.loads((ROOT / "config/profiles.json").read_text())["featured"]
        national = self.rows[featured]["areas"]["00"]
        self.assertIn(f"{national['n']:,} businesses · Canada", root)
        self.assertIn(self.meta["source"], root)
        self.assertIn('type="application/ld+json"', root)
        self.assertEqual(root.count('rel="canonical"'), 1)
        self.assertNotRegex(root, r'<input[^>]* name="(?:revenue|expenses)"')
        status = json.loads((self.site / "data/status.json").read_text())
        self.assertEqual(status["checked_at"], self.meta["checked_at"])
        self.assertIsNotNone(datetime.fromisoformat(status["checked_at"]).tzinfo)
        self.assertEqual(status["industry_count"], len(self.rows))


class SourceParsing(unittest.TestCase):
    def test_cutoffs_preserve_suppression_and_validate_adjacent_ranges(self):
        self.assertEqual(revenue_edges(["30","9999","9999","340","340","850","850","5000"]),
                         [30000,None,340000,850000,5000000])
        with self.assertRaises(ValueError):
            revenue_edges(["30","249","250","340","340","850","850","5000"])
        with self.assertRaises(ValueError):
            revenue_edges(["30","450","450","340","340","850","850","5000"])

    def test_source_numbers_preserve_signed_profit_and_zero(self):
        self.assertEqual(number("-3.4", 1000), -3400)
        self.assertEqual(number("0.0", 1000), 0)
        for missing in ["", "9999", "99999.9", "999999", "9999.9"]:
            self.assertIsNone(number(missing, 1000))
        with self.assertRaises(ValueError):
            number("nan")

    def test_discovery_chooses_latest_official_named_edition(self):
        items = [
            {
                "title": "Financial Performance Data (2024)",
                "organization": {"name": "ic"},
            },
            {
                "title": "Financial Performance Data 2025",
                "organization": {"name": "ic"},
            },
            {
                "title": "Financial Performance Data 2099",
                "organization": {"name": "other"},
            },
        ]
        self.assertEqual(discover(items), (2025, items[1]))
        with self.assertRaises(ValueError):
            urls_for({"resources": []}, 2025)

    def test_parser_keeps_year_and_rejects_malformed_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "expenses"
            file.write_text("inc,year\n3,2023\n2\n3,2024\n")
            self.assertEqual(
                list(dataset(file, [(0, "inc"), (1, "year")], 2024)), [["3", "2024"]]
            )
            with self.assertRaisesRegex(ValueError, "malformed"):
                list(dataset(file, [(0, "inc")], 2025))
            with self.assertRaisesRegex(ValueError, "changed field"):
                list(dataset(file, [(0, "different")], 2024))


if __name__ == "__main__":
    unittest.main()
