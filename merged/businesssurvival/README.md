# Business Survival

[Open Business Survival](https://coolcode.ca/businessbench/businesssurvival/) · By Jeffrey Dyer

How many of 100 new Canadian businesses are still operating ten years later? Compare sectors, starting sizes and report editions.

<!-- coolcode:guide -->
Move the year slider to see how many of 100 Canadian businesses remain active. Compare starting workforce sizes or switch to the separate 2002 study for seven years of industry estimates. The edition year identifies the publication.
The reference tables open the comparison at the exact duration and groups shown. Check the ownership figure’s narrower coverage before comparing it with the national rate.
<!-- /coolcode:guide -->

## Sources and interpretation

ISED Key Small Business Statistics figures 4–6 give Canadian averages over available entry cohorts by duration. The 2022–2025 publications can overlap and differ in scope. Separate breakdowns cannot be combined to estimate a subgroup. The 2023 sector text table differs substantially from adjacent editions. We preserve its published values. Statistics Canada [table 2](https://www150.statcan.gc.ca/n1/pub/11-622-m/2012028/t002-eng.htm) estimates survival for 2002 entrants by industry. It has a different denominator. We convert probabilities to percentages, add 100 at entry and omit unavailable utilities and summary statistics. No rate predicts the outcome of a particular firm. Figures are adapted under the Open Government Licence – Canada and Statistics Canada Open Licence, linked on the page.

## Reference pages

The offline build runs `scripts/guides.py` before the shared navigation pass. The four pages cover Canada by sector, starting workforce, ownership and the separate 2002 industry study. Check each figure, its scope and group names before revising the edition or introducing a new comparison in `PAGES` and `interpretation`. The links use the same edition, group index, series names and duration as the interactive view. Keep the 2002 study separate. Run the commands below, review the linked selections and update the hub use cases before releasing a changed route.

## Expand or customize

Set examples, edition, age and shortcut years in web/data/settings.json. Each group in survival.json needs a source URL and equal-length percentage series beginning at 100. Keep earlier editions. To rebuild, download the linked ISED English report HTML into a temporary directory as ised22 through ised25, and the Statistics Canada table as industry. Install beautifulsoup4 for import only and run python3 scripts/import_tables.py DIRECTORY. To add a reviewed edition extend the year range, check header order, scope, units and anchors against the source, then update the page and defaults. Editions are curated because methods, captions and definitions vary. No unattended collection is configured.

## Build, test and publish

Use Python 3.12 and Node 24. The ordinary build requires no network. Install browser test support once with `python3 -m pip install -r tests/browser-requirements.txt` and `python3 -m playwright install chromium`.

```sh
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 tests/browser_smoke.py
python3 -m http.server 8000 --directory dist
```

Use the commands above in this module for local checks. Publish through the [Business Bench build](../../README.md) at the repository root. That build sets the final URLs for the chart and all reference pages. Preserve the `businesssurvival` section ID.

## Privacy

No account, ads or saved profiles. Controls run in the browser. A shared link can include selections in its fragment. The shared counter receives aggregate tool events without the entered values. Following a source or related search opens its destination.
