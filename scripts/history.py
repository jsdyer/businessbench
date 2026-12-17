"""Render annual comparisons only for matched industry codes, names, and regions."""
import gzip
import json
from datetime import datetime
import re
from collectors.rent_history import validate


def inconsistent_bands(edges, means):
    """Flag a published mean outside its own limits, allowing for source rounding."""
    return [i for i, value in enumerate(means)
            if value is not None and
            ((edges[i] is not None and value < edges[i] - 1000)
             or (edges[i + 1] is not None and value > edges[i + 1] + 1000))]


def prepare(root, profiles, meta, places):
    links = json.loads((root/'config/rent-history.json').read_text())
    editions, shards = [], {}
    for path in sorted((root/'data/rent-history').glob('*.json.gz'), reverse=True):
        data = json.loads(gzip.decompress(path.read_bytes()))
        year = data['year']
        if (path.name != f'{year}.json.gz' or year > meta['year']
                or not re.fullmatch(r'https://open.canada.ca/data/en/dataset/[0-9a-f-]{36}',data['source'])
                or datetime.fromisoformat(data['checked_at']).tzinfo is None):
            raise ValueError('Unrecognized rent history edition')
        validate(data)
        summary = {k:data[k] for k in ('year','source','checked_at','matched','records')}
        summary['recovered_descriptors'] = len(data['recovered'])
        summary['invalid_means_excluded'] = len(data['excluded'])
        summary['invalid_limits_excluded'] = len(data.get('excluded_bounds', []))
        summary['profile_bands_withheld'] = 0
        editions.append(summary)
        counts = links['counts'].get(str(year))
        for code, profile in profiles.items():
            sector = links['sectors'].get(code[:2])
            entry = shards.setdefault(code[:2],{}).setdefault(code,{'sector':sector, 'years':{}})
            group = data['groups'].get(code)
            if not group or group['name'].casefold() != profile['name'].casefold():
                continue
            entry['years'][year] = {}
            for area in profile['areas'].keys() & group['areas'].keys():
                row = group['areas'][area].copy()
                if year == meta['year']:
                    current = profile['areas'][area]
                    if (row['bounds'] != current['revenue_edges'] or row['sales'] != current['quartiles']
                            or row['profit'] != current['quartile_profits']):
                        raise ValueError(f'Current edition disagrees with history for {code} in {area}')
                # Reconcile raw values first. Suppress only the contradictory
                # quartile in the published files. Never edit source snapshots.
                bad = inconsistent_bands(row['bounds'], row['sales'])
                summary['profile_bands_withheld'] += len(bad)
                if bad:
                    row['withheld'] = bad
                    for field in ('sales', 'profit', 'wages', 'labour', 'rent'):
                        row[field] = [None if i in bad else x for i, x in enumerate(row[field])]
                if (counts and area in counts['coverage'].get(code[:4],[])
                        and area in places.get(code,{}).get('choices',{})):
                    place = places[code]['choices'][area]
                    if not re.fullmatch(r'\d{8}',counts['edition']):
                        raise ValueError('Invalid historical business count edition')
                    row['counts'] = re.sub(r'edition=\d+', 'edition='+counts['edition'], place['url'])
                    row['cities'] = place['title']
                entry['years'][year][area] = row
    if not editions or [e['year'] for e in editions] != list(range(meta['year'], 2017, -1)):
        raise ValueError('Missing rent history edition')
    return editions,shards


def mask_profile_bands(profiles):
    # Apply the same rule to the profile, margin calculator and CSV, including
    # profiles with no historical match. Run after the independent raw join.
    total = 0
    for profile in profiles.values():
        for row in profile['areas'].values():
            bad = inconsistent_bands(row['revenue_edges'], row['quartiles'])
            if bad:
                total += len(bad)
                row['withheld'] = bad
                for i in bad:
                    row['quartiles'][i] = row['quartile_profits'][i] = None
    return total
