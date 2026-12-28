from collections import Counter
import csv
import gzip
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
from build import industry_tree, location_links, BASE, build, margin, money, read_data, regional_margins
from collectors.ised import group_means, joined_rows, check_previous, dataset, discover, number, urls_for, revenue_edges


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
            expected = (self.site / "businesssurvival/mark.svg"
                        if path.is_relative_to(self.site / "businesssurvival") else mark)
            self.assertEqual((path.parent / icon[1]).resolve(), expected)

    def test_survival_pages_share_one_section_and_keep_the_source_tables(self):
        folder = self.site / "businesssurvival"
        for source in (ROOT / "merged/businesssurvival/web/data").glob("*.json"):
            self.assertEqual((folder / "data" / source.name).read_bytes(), source.read_bytes())
        for path in folder.rglob("*.html"):
            target = BASE + path.relative_to(self.site).as_posix().removesuffix("index.html")
            page = path.read_text()
            self.assertIn(f'rel="canonical" href="{target}"', page)
            self.assertEqual(page.count('data-tool-id="businesssurvival"'), 1)
            self.assertEqual(page.count('/assets/tool-metrics.js'), 1)
            self.assertNotIn("merged/businesssurvival/tree/main", page)
        self.assertIn("businessbench/tree/main/merged/businesssurvival/web/data",
                      (folder / "index.html").read_text())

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
            | {BASE + "records/" + code + "/" for code in self.rows}
            | {BASE + "businesssurvival/" + path for path in (
                "", "starting-employees/", "industry-2002/", "business-ownership/",
                "business-survival-rates-canada/")},
        )
        self.assertEqual(len(urls), len(set(urls)))
        directory = (self.site / "records/index.html").read_text()
        names = Counter(row["name"].casefold() for row in self.rows.values())
        descriptions = set()
        for code, row in self.rows.items():
            route = "records/" + code + "/"
            self.assertIn('href="./' + code + '/"', directory)
            page = (self.site / route / "index.html").read_text()
            self.assertIn(f'<link rel="canonical" href="{BASE}{route}">', page)
            self.assertIn(money(row["areas"]["00"]["mean"][0]), page)
            self.assertEqual(page.count('id="industry-find"'), 1)
            self.assertLess(page.index('id="industry-find"'), page.index('id="financial-profile"'))
            label = row["name"]
            if names[label.casefold()] > 1:
                label += f" (NAICS {code})"
            self.assertIn(f'<h1 class="industry-name">{escape(label)}</h1>', page)
            self.assertIn(f'href="./{code}/">{escape(label)}</a>', directory)
            desc = page.split('name="description" content="')[1].split('"')[0]
            self.assertNotIn(desc, descriptions)
            descriptions.add(desc)
            self.assertEqual(page.count('<h1'), 1)
            self.assertIn('href="../../records/"', page)
            for alias in row["aliases"]:
                self.assertNotIn(alias, self.rows)

    def test_profile_links_use_published_hierarchy_and_sector_ranges(self):
        parents, children = industry_tree(self.rows)
        self.assertEqual(parents["311"], "31-33")
        self.assertEqual(parents["722511"], "7225")
        for code in self.rows:
            page = (self.site / "records" / code / "index.html").read_text()
            block = page.split('id="related-industries"')[1].split("</section>")[0]
            targets = set(re.findall(r'href="../../records/([0-9-]+)/"', block))
            self.assertNotIn(code, targets)
            self.assertTrue(targets <= self.rows.keys())
            self.assertTrue(set(children.get(code, [])) <= targets)
            if parents[code]:
                self.assertIn(parents[code], targets)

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

    def test_rent_history_matches_codes_bands_and_december_locations(self):
        profiles=json.loads((self.site/'data/rent-history/72.json').read_text())
        groups=profiles['722511']['years']
        self.assertTrue({str(x) for x in range(2018,2025)} <= set(groups))
        self.assertEqual(groups['2018']['59']['bounds'],[30000,233000,511000,1065000,5000000])
        self.assertEqual(groups['2019']['59']['rent'][2],73000)
        self.assertEqual(groups['2020']['59']['profit'][2],15800)
        self.assertNotIn('counts',groups['2020']['59'])
        self.assertEqual(groups['2021']['00']['bounds'][2],421000)
        self.assertEqual(groups['2024']['00']['bounds'][2],587000)
        self.assertEqual(groups['2024']['00']['profit'][2],14400)
        self.assertEqual(groups['2024']['00']['rent'][2],78200)
        self.assertIn('edition=33100495&industry=7225&a=5915004&b=5915022',groups['2021']['59']['counts'])
        self.assertNotIn('counts',groups['2021']['12'])
        self.assertEqual(profiles['722511']['sector'],'Accommodation and food services')
        inputs=json.loads((self.site/'data/rent.json').read_text())
        self.assertEqual(inputs['editions'][0]['year'],self.meta['year'])
        self.assertEqual({code for p in (self.site/'data/rent-history').glob('*.json')
                          for code in json.loads(p.read_text())}, set(self.rows))

    def test_recovered_names_and_impossible_means_are_auditable(self):
        from collectors.rent_history import validate
        snapshot = json.loads(gzip.decompress((ROOT/'data/rent-history/2021.json.gz').read_bytes()))
        validate(snapshot)
        self.assertIn('111110',snapshot['recovered'])
        self.assertIn('111110',snapshot['groups'])
        self.assertEqual(len(snapshot['excluded']),4)
        for code,area,value in snapshot['excluded']:
            self.assertGreater(value,5000000)
            self.assertNotIn(area,snapshot['groups'].get(code,{}).get('areas',{}))
        snapshot['groups']['722511']['areas']['00']['sales'].pop()
        with self.assertRaisesRegex(ValueError,'Invalid annual benchmark'):
            validate(snapshot)

    def test_annual_descriptor_duplicates_are_narrowly_scoped(self):
        from collectors.rent_history import descriptors
        with tempfile.TemporaryDirectory() as tmp:
            names = Path(tmp)/'names'
            header = 'naics code,description english,description french,year\n'
            rows = '31-33,Manufacturing,,2019\n31-33,manufacturing,,2019\n'
            names.write_text(header + rows)
            self.assertEqual(descriptors(names,2019),{'31-33':'Manufacturing'})
            for extra in ['31-33,manufacturing,,2019\n','31-33,mining,,2019\n',
                          '11,Test,,2019\n11,Test,,2019\n']:
                names.write_text(header + rows + extra)
                with self.assertRaisesRegex(ValueError,'descriptor'):
                    descriptors(names,2019)

    def test_audited_rejections_and_group_means(self):
        from collectors.rent_history import validate
        from history import inconsistent_bands
        snapshot = json.loads(gzip.decompress((ROOT/'data/rent-history/2019.json.gz').read_bytes()))
        validate(snapshot)
        self.assertEqual(len(snapshot['excluded_bounds']),203)
        snapshot['excluded_bounds'][0][2] = '12345'
        with self.assertRaisesRegex(ValueError,'Unreviewed'):
            validate(snapshot)
        self.assertEqual(inconsistent_bands([30000,60000,None,150000,5000000],
                                            [61000,58999,152000,None]),[1,2])
        status=json.loads((self.site/'data/status.json').read_text())
        editions=json.loads((self.site/'data/rent-editions.json').read_text())
        self.assertEqual(status['rent_history'],editions)
        self.assertEqual([e['year'] for e in editions],list(range(self.meta['year'],2017,-1)))
        if self.meta['year']==2024:
            self.assertEqual(editions[0]['profile_bands_withheld'],45)
            row=json.loads((self.site/'data/rent-history/51.json').read_text())['513']['years']['2024']['00']
            self.assertEqual(row['withheld'],[0])
            self.assertIsNone(row['sales'][0])
            self.assertIsNone(row['profit'][0])
            self.assertIsNotNone(row['sales'][1])
            self.assertIn('Mean outside range',(self.site/'records/513/index.html').read_text())
            with (self.site/'data/benchmarks.csv').open(newline='') as f:
                result=next(r for r in csv.DictReader(f) if r['naics']=='513' and r['geography']=='Canada')
                self.assertEqual(result['bottom_quartile_mean_revenue_cad'],'')
                self.assertEqual(result['bottom_quartile_mean_profit_cad'],'')

    def test_local_examples_use_reviewed_groups_and_the_selected_region(self):
        data = json.loads((ROOT / "config/main-street.json").read_text())
        links = location_links(data, self.rows)
        self.assertIn("Same industry", links["7225"]["scope"])
        self.assertIn("Broader industry", links["722511"]["scope"])
        self.assertNotIn("72", links)
        self.assertEqual(links["722511"]["choices"]["59"]["url"],
            "https://coolcode.ca/mainstreetcensus/?edition=33101176&industry=7225&a=5915004&b=5915022#result")
        for code, choices in links.items():
            self.assertEqual(set(choices["choices"]), set(self.rows[code]["areas"]))
            self.assertIn(code[:4], data["groups"])
        data["examples"]["59"][0]["id"] = "3506008"
        with self.assertRaisesRegex(ValueError, "municipality"):
            location_links(data, self.rows)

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
        self.assertEqual(status["cohorts_by_area"]["00"], len(self.rows))
        self.assertEqual(sum(status["cohorts_by_area"].values()), status["regional_cohorts"])
        for area, count in status["cohorts_by_area"].items():
            self.assertEqual(count, sum(area in p["areas"] for p in self.rows.values()))


    def test_outcome_export(self):
        payload=json.loads((self.site / 'data/outcomes.json').read_text())
        self.assertEqual(len(payload['profiles']),len(self.rows))
        if self.meta['year']==2024:
            self.assertEqual(payload['profiles']['51223'][1]['00'],
                             [334,80.2,-8400,'A',[110400,'C'],[-490600,'B']])
            self.assertIsNone(payload['profiles']['518'][1]['12'][-1])
            with (self.site / 'data/benchmarks.csv').open() as f:
                row=next(r for r in csv.DictReader(f) if r['naics']=='51223' and r['geography']=='Canada')
                self.assertEqual(row['non_profitable_group_mean_cad'],'-490600')


class SourceParsing(unittest.TestCase):
    def test_missing_values_and_unexpected_signs(self):
        row=['']*41
        row[16:18]=['110.4','C']
        row[34:36]=['9999.9','A']
        self.assertEqual(group_means(row),[[110400,'C'],None])
        row[34]='0'
        self.assertEqual(group_means(row)[1],[0,'A'])
        for value,grade in [('3','C'),('-3','?')]:
            row[34:36]=[value,grade]
            with self.assertRaises(ValueError):
                group_means(row)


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

    def test_join_is_order_independent_and_catches_equal_length_replays(self):
        rows = [["3","7225","00"], ["3","7225","59"]]
        expected = {("7225","00"), ("7225","59")}
        self.assertEqual(len(list(joined_rows(rows[::-1],"profits",set(),expected))),2)
        for corrupt, reason in [
            ([rows[0], rows[0]], "repeated"),
            ([rows[0]], "missing"),
            ([rows[0], ["3","7225","12"]], "matching revenue"),
            ([rows[0], ["","7225","59"]], "status"),
        ]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                list(joined_rows(corrupt,"profits",set(),expected))

    def test_same_year_lost_region_stops_refresh_even_if_all_tables_match(self):
        import gzip
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            old = [{"code":"7225","aliases":["72251"],"areas":{"00":{},"59":{}}}]
            (folder/"72.json.gz").write_bytes(gzip.compress(json.dumps(old).encode()))
            (folder/"edition.json").write_text(json.dumps({"shards":["72.json.gz"]}))
            split = [{"code":code,"aliases":[],"areas":{"00":{},"59":{}}} for code in ("7225","72251")]
            check_previous(folder, split)
            del split[1]["areas"]["59"]
            with self.assertRaisesRegex(ValueError,"72251, area 59"):
                check_previous(folder, split)

    def test_parser_keeps_year_and_rejects_malformed_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "expenses"
            file.write_text("inc,code,area,year\n2\n,411190,00,2024\n3,54192,00,2024\n")
            self.assertEqual(
                list(dataset(file, [(0, "inc"), (3, "year")], 2024)),
                [["2", "411190", "00", "2024"], ["3", "54192", "00", "2024"]]
            )
            with self.assertRaisesRegex(ValueError, "malformed"):
                list(dataset(file, [(0, "inc")], 2025))
            with self.assertRaisesRegex(ValueError, "changed field"):
                list(dataset(file, [(0, "different")], 2024))
            file.write_text("inc,code,area,year\n2\n,7225,59,2024\n")
            with self.assertRaisesRegex(ValueError, "split record"):
                list(dataset(file, [(0, "inc")], 2024))
            file.write_text("inc,code,area,year\n3,7225,59,2023\n")
            with self.assertRaisesRegex(ValueError, "unexpected year"):
                list(dataset(file, [(0, "inc")], 2024))


if __name__ == "__main__":
    unittest.main()
