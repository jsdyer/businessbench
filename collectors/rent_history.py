"""Extract comparable per-band values from ISED's annual revenue and expense tables."""
import gzip
from hashlib import sha256
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from . import ised
else:
    import ised

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'data/rent-history'
COLUMNS = {10: 'wages and benefits', 45: 'labour and commissions', 73: 'rent', 129: 'net profit/loss'}


def keyed(file, fields, year, keys, expected=None):
    headers = [(0, 'incorporation status'), (1, 'naics code'), (2, 'province'), *fields]

    def rows():
        for row in ised.dataset(file, headers, year):
            # Earlier national codes were numeric zero in both tables.
            if row[2] == "0" and 2018 <= year <= 2022:
                row[2] = '00'
            yield row

    return ised.joined_rows(rows(), file.name, keys, expected)


def descriptors(file, year):
    names, repeated = {}, set()
    for row in ised.dataset(file, [(0, 'naics code'), (1, 'description english'), (3, 'year')], year):
        if (year == 2019 and row[0] in ('31-33', '44-45', '48-49')
                and row[0] in names and row[0] not in repeated
                and row[1].strip().casefold() == names[row[0]].casefold()):
            repeated.add(row[0])
            continue  # The 2019 table repeats the three ranges with different capitalization.
        if not row[1].strip() or row[0] in names:
            raise ValueError('Invalid annual industry descriptor')
        names[row[0]] = row[1].strip()
    return names


def extract(files, year):
    names = descriptors(files['names'], year)
    if 2018 <= year <= 2021:
        # The 2018 file only lists 2017 names. Later releases reissue
        # year-stamped labels. Use only two agreeing labels for the exact year.
        earlier = descriptors(files['names_2022'], year)
        later = descriptors(files['names_2024'], year)
    headers = [(3, 'whole industry'), (4, 'whole industry low revenue'), (5, 'whole industry high revenue'),
               (14, 'whole industry total revenue'), (34, 'year')]
    for i, name in enumerate(ised.QUARTILES):
        headers.extend([(6+2*i, name+' low revenue range'), (7+2*i, name+' high revenue range'),
                        (16+i, name+' total revenue')])
    bad_bounds = []
    keys, groups, recovered, excluded = set(), {}, set(), []
    for code, area, row in keyed(files['revenue'], headers, year, keys):
        n, mean = ised.number(row[3]), ised.number(row[14],1000)
        if n is None and mean is None:
            continue
        # Four 2021 industry/region means exceed the published $5m ceiling.
        # Withhold their bands, retaining the identifiers for audit.
        if year==2021 and (code,area,mean) in {
                ('326','15',5844100),('3261','15',6441000),
                ('32616','00',6129300),('326160','00',6129300)}:
            excluded.append([code,area,mean])
            continue
        if (not n or not n.is_integer() or n <= 0 or not mean or not 30000 <= mean <= 5000000
                or row[4:6] != ['30','5000']):
            raise ValueError(f'Invalid annual revenue band {code} {area}')
        if 2018 <= year <= 2021 and code not in names:
            if code not in earlier or earlier[code].casefold() != later.get(code,'').casefold():
                raise ValueError(f'Unresolved annual descriptor for {code}')
            names[code] = earlier[code]
            recovered.add(code)
        try:
            bounds = ised.revenue_edges(row[6:14])
        except ValueError:
            if year != 2019:
                raise
            bad_bounds.append([code, area, *row[6:14]])
            continue
        group = groups.setdefault(code, {'name':names[code], 'areas':{}})
        group['areas'][area] = {'bounds':bounds,
                                'sales':[ised.number(v,1000) for v in row[16:20]]}
    headers = [(136,'year')]
    for pos, field in COLUMNS.items():
        headers.extend([(pos, field), (pos+1,'quality indicator')])
        headers.extend((pos+2+i,name+' '+field) for i,name in enumerate(ised.QUARTILES))
    for code, area, row in keyed(files['expenses'], headers, year, set(), keys):
        item = groups.get(code,{}).get('areas',{}).get(area)
        if item is None:
            continue
        for label, pos in zip(('wages','labour','rent','profit'), COLUMNS):
            item[label] = [ised.number(v,1000) for v in row[pos+2:pos+6]]
        # Indicators are for the industry totals, not published quartile grades.
        item['caution'] = any(row[pos+1] == 'E' for pos in COLUMNS)
    print(year, len(keys), 'combined-status keys reconciled,', len(groups), 'industry codes,',len(recovered),'recovered annual descriptors',flush=True)
    return groups, len(keys), sorted(recovered), excluded, sorted(bad_bounds)


def validate(snapshot):
    year, groups = snapshot['year'], snapshot['groups']
    if len(groups) < 100 or len(groups) != snapshot['codes']:
        raise ValueError('Unexpected number of industry codes')
    # Rows with contradictory or out-of-range published cutoffs must never
    # become bands. Pin their source values and geography to the audited set.
    bad_bounds = snapshot.get('excluded_bounds', [])
    if bad_bounds:
        digest = sha256(json.dumps(sorted(bad_bounds)).encode()).hexdigest()
        if year != 2019 or digest != "afddc494e8d7db418c46c32f7c702de60f20f6db319fc4e211d0abd97599a3d0":
            raise ValueError('Unreviewed annual revenue limits')
    elif year == 2019:
        raise ValueError('Check corrections to the 2019 revenue limits before publishing')
    excluded = snapshot['excluded'] + bad_bounds
    if any(area in groups.get(code, {}).get('areas', {}) for code, area, *_ in excluded):
        raise ValueError('Excluded annual benchmark published')
    if len(set(snapshot['recovered'])) != len(snapshot['recovered']):
        raise ValueError('Duplicate annual descriptor recovery')
    records = 0
    for code, group in groups.items():
        if not group['name'].strip() or not group['areas']:
            raise ValueError('Missing industry name or regions')
        for area, values in group['areas'].items():
            records += 1
            edges = values['bounds']
            known = [x for x in edges if x is not None]
            fields = [values[k] for k in ('sales','rent','profit','wages','labour')]
            if (type(values['caution']) is not bool or area not in ised.GEO or len(edges) != 5 or sorted(known) != known
                    or any(type(x) is not int or not 30000 <= x <= 5000000 for x in known)
                    or any(len(series)!=4 or any(x is not None and type(x) is not int for x in series)
                           for series in fields)):
                raise ValueError(f'Invalid annual benchmark {year} {code} {area}')
    if records != snapshot['records'] or records + len(excluded) > snapshot['matched']:
        raise ValueError('Unreconciled annual geography totals')


def save(files, meta, target=OUTPUT):
    year = meta['year']
    groups, matched, recovered, excluded, bad_bounds = extract(files, year)
    result = {**meta, 'matched':matched, 'recovered':recovered, 'excluded':excluded, 'excluded_bounds':bad_bounds, 'groups':groups, 'codes':len(groups),
              'records':sum(len(g['areas']) for g in groups.values())}
    validate(result)
    target.mkdir(parents=True,exist_ok=True)
    path = target / f'{year}.json.gz'
    if path.exists():
        old = json.loads(gzip.decompress(path.read_bytes()))
        validate(old)
        for code, group in old['groups'].items():
            if group['areas'].keys() - groups.get(code,{}).get('areas',{}).keys():
                raise ValueError(f'Lost previous rent history in {year} for {code}')
            for area, previous in group['areas'].items():
                current = groups[code]['areas'][area]
                for k in ('bounds','sales','profit','rent','wages','labour'):
                    if any(a is not None and b is None for a,b in zip(previous[k],current[k])):
                        raise ValueError(f'Lost annual {k} in {year} for {code} in {area}')
    pending = path.with_suffix('.tmp')
    pending.write_bytes(gzip.compress(json.dumps(result, separators=(',',':')).encode(),mtime=0))
    pending.replace(path)


def main():
    import argparse
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('year',type=int)
    year = args.parse_args().year
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        ised.fetch(ised.SEARCH, base/'catalog',16*1024*1024)
        data = json.loads((base/'catalog').read_text())['result']['results']
        entries = [item for item in data if item['title'] == f'Financial Performance Data ({year})']
        if len(entries)!=1 or ised.discover(entries)[0]!=year:
            raise ValueError('Expected one annual ISED source')
        item = entries[0]
        urls = ised.urls_for(item,year)
        files = {name:base/name for name in ('names','revenue','expenses')}
        if 2018 <= year <= 2021:
            for edition in (2022,2024):
                extra = [r for r in data if r['title']==f'Financial Performance Data ({edition})']
                if len(extra)!=1 or ised.discover(extra)[0]!=edition:
                    raise ValueError('Missing additional historical descriptors')
                key = 'names_'+str(edition)
                urls[key] = ised.urls_for(extra[0],edition)['names']
                files[key] = base/str(edition)/'names'
                files[key].parent.mkdir()
        for name, dest in files.items():
            ised.fetch(urls[name],dest,90*1024*1024)
        save(files, {'year':year, 'source':'https://open.canada.ca/data/en/dataset/'+item['id'],
                     'resources':urls, 'checked_at':datetime.now(timezone.utc).isoformat(timespec='seconds')})


if __name__ == '__main__':
    main()
