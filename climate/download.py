"""Fetch and strictly verify four complete ERA5-Land series. No fallback products."""
import csv
import hashlib
import json
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from urllib.request import urlopen

DATA = Path(__file__).resolve().parents[1] / 'data'
CITIES = {'Baku': (40.4093, 49.8671), 'Ganja': (40.6828, 46.3606),
          'Sheki': (41.1919, 47.1706), 'Lankaran': (38.7543, 48.8506)}
START, END = date(1991, 1, 1), date(2025, 12, 31)
FIELDS = ['temperature_2m_' + s for s in ('min', 'mean', 'max')]
ENDPOINT = 'https://archive-api.open-meteo.com/v1/archive?'


def request(city):
    lat, lon = CITIES[city]
    url = ENDPOINT + urlencode(dict(latitude=lat, longitude=lon, start_date=START,
                                    end_date=END, daily=','.join(FIELDS), models='era5_land',
                                    timezone='Asia/Baku', cell_selection='land',
                                    temperature_unit='celsius'))
    for attempt in range(4):
        try:
            with urlopen(url, timeout=150) as response:
                payload = response.read()
            break
        except OSError:
            if attempt == 3:
                raise
            time.sleep(10 * (attempt + 1))
    obj = json.loads(payload)
    daily = obj.pop('daily')
    obj.pop('generationtime_ms', None)
    if (obj['timezone'] != 'Asia/Baku' or abs(obj['latitude']-lat) > .2
            or abs(obj['longitude']-lon) > .2
            or any(obj['daily_units'][field] != '°C' for field in FIELDS)):
        raise ValueError(f'Unexpected location, timezone or units for {city}')
    obj.update(url=url, requested=[lat, lon], retrieved_utc=datetime.now(timezone.utc).isoformat(),
               response_sha256=hashlib.sha256(payload).hexdigest())
    return daily, obj


def rows(city, daily):
    size = (END - START).days + 1
    if any(len(daily[k]) != size for k in ['time', *FIELDS]):
        raise ValueError(f'Incomplete response for {city}')
    for i, d in enumerate(daily['time']):
        lo, avg, hi = [daily[k][i] for k in FIELDS]
        if d != (START + timedelta(days=i)).isoformat() or None in (lo, avg, hi) or not -80 <= lo <= avg <= hi <= 65:
            raise ValueError(f'Invalid record at {city} {d}')
        yield city, d, lo, avg, hi


def main():
    DATA.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=DATA) as tmp:
        out = Path(tmp) / 'daily.csv'
        meta = {'model': 'era5_land', 'locations': {}}
        with out.open('w', encoding='utf8', newline='') as f:
            writer = csv.writer(f, lineterminator='\n')
            writer.writerow(['city', 'date', 'tmin', 'tmean', 'tmax'])
            for city in CITIES:
                print(f'Fetching {city}', flush=True)
                daily, info = request(city)
                writer.writerows(rows(city, daily))
                meta['locations'][city] = info
                time.sleep(2)
        meta['csv_sha256'] = hashlib.sha256(out.read_bytes()).hexdigest()
        manifest = Path(tmp) / 'provenance.json'
        manifest.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
        for path in [out, manifest]:
            path.replace(DATA / path.name)
    print(meta['csv_sha256'])


if __name__ == '__main__':
    main()
