"""Reproducible descriptive summaries. All means start from daily 2 m means."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t

from .download import CITIES, DATA, START, END

ROOT = DATA.parent
RESULTS = ROOT / 'results'
SEASONS = ['DJF', 'MAM', 'JJA', 'SON']


def validate(df):
    if set(df.city) != set(CITIES) or df.isna().any().any():
        raise ValueError('Unexpected cities or missing fields')
    expected = pd.date_range(START, END)
    for city, g in df.groupby('city'):
        if not expected.equals(pd.DatetimeIndex(g.date)):
            raise ValueError(f'Calendar mismatch or duplicates in {city}')
    if not (df.tmin.ge(-80) & df.tmin.le(df.tmean) & df.tmean.le(df.tmax) & df.tmax.le(65)).all():
        raise ValueError('Invalid temperature values')


def load():
    path = DATA / 'daily.csv'
    manifest = json.loads((DATA / 'provenance.json').read_text(encoding='utf8'))
    if manifest['model'] != 'era5_land' or hashlib.sha256(path.read_bytes()).hexdigest() != manifest['csv_sha256']:
        raise ValueError('Product or digest mismatch')
    d = pd.read_csv(path, parse_dates=['date'])
    validate(d)
    d['year'] = d.date.dt.year
    d['month'] = d.date.dt.month
    d['season'] = np.array(SEASONS)[(d.month % 12) // 3]
    d['season_year'] = d.year + (d.month == 12)
    d['hot'] = d.tmax >= 35
    return d


def trend(g):
    """OLS slope and approximate 95% Newey-West interval (Bartlett, three lags)."""
    x = g.year.to_numpy(dtype=float)
    x = (x - x.mean()) / 10
    y = g.temp.to_numpy()
    b = x @ y / (x @ x)
    score = x * (y - y.mean() - b*x)
    n = len(y)
    meat = score @ score + 2*sum((1-k/4)*(score[k:] @ score[:-k]) for k in range(1, 4))
    half = t.ppf(.975, n-2) * np.sqrt(meat*n/(n-2)) / (x @ x)
    return dict(n=n, slope=b, low=b-half, high=b+half)


def summarize(d):
    annual = d.groupby(['city', 'year']).agg(temp=('tmean', 'mean'), hot=('hot', 'sum'),
                                             peak=('tmax', 'max'), days=('date', 'size')).reset_index()
    annual['period'] = 'Annual'
    # Label December by the following year and drop both partial winters.
    s = d.groupby(['city','season_year','season']).agg(temp=('tmean','mean'),
                                                       days=('date','size')).reset_index()
    s = s.rename(columns={'season_year':'year','season':'period'}).query('days >= 90')
    panel = pd.concat([annual[['city','year','period','temp','days']],s], ignore_index=True)
    norm = panel.query('year <= 2020').groupby(['city','period']).temp.mean().rename('normal')
    panel = panel.join(norm, on=['city','period'])
    panel['anomaly'] = panel.temp - panel.normal
    trends = pd.DataFrame([dict(city=c, period=p, **trend(g.sort_values('year')))
                           for (c,p),g in panel.groupby(['city','period'])])
    annual['decade'] = annual.year // 10 * 10
    heat = annual.groupby(['city','decade']).agg(first=('year','min'),last=('year','max'),
             events=('hot','sum'),per_year=('hot','mean'),years=('year','size')).reset_index()
    monthly = d.groupby(['city','month']).agg(min_mean=('tmin','mean'),temp=('tmean','mean'),
                 max_mean=('tmax','mean'),p95_max=('tmax',lambda x:x.quantile(.95))).reset_index()
    stats = d.groupby('city').agg(days=('date','size'),mean=('tmean','mean'),sd=('tmean','std'),
                minimum=('tmin','min'),maximum=('tmax','max'),hot_days=('hot','sum')).reset_index()
    stats['first_peak'] = stats.city.map(d.loc[d.groupby('city').tmax.idxmax()].set_index('city').date)
    return dict(annual=annual, panel=panel, trends=trends, heat=heat, monthly=monthly, stats=stats)


def save(tables):
    RESULTS.mkdir(exist_ok=True)
    for name, df in tables.items():
        df.to_csv(RESULTS / f'{name}.csv', index=False, float_format='%.8f', lineterminator='\n')
