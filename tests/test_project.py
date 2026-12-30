"""Regression checks use only downloaded data and saved forecasts."""
import json
import unittest

import numpy as np
import pandas as pd

from climate.analysis import load, validate, summarize, RESULTS, ROOT
from climate.models import design, metrics, split, climatology, PROTOCOLS, WINDOWS


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = load()
        cls.t = summarize(cls.d)
        cls.p = pd.read_csv(RESULTS / 'predictions.csv', parse_dates=['date'])
        cls.s = pd.read_csv(RESULTS / 'scores.csv')

    def test_calendar(self):
        self.assertEqual(len(self.d), 51136)
        self.assertTrue(self.d.groupby('city').size().eq(12784).all())
        self.assertEqual(self.d.date.dt.is_leap_year.sum(), 9*366*4)

    def test_missing_and_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            validate(self.d.iloc[1:])
        with self.assertRaises(ValueError):
            validate(pd.concat([self.d, self.d.iloc[:1]]))

    def test_normal_and_winter(self):
        p = self.t['panel']
        ref = p[p.year <= 2020].groupby(['city','period'])
        self.assertTrue(ref.anomaly.mean().abs().lt(1e-10).all())
        self.assertTrue(p[p.period=='DJF'].groupby('city').size().eq(34).all())
        self.assertTrue(p[p.period=='DJF'].days.isin([90,91]).all())
        winter = self.d.query("city=='Baku' and '1991-12-01'<=date<='1992-02-29'")
        row = p.query("city=='Baku' and year==1992 and period=='DJF'").iloc[0]
        self.assertAlmostEqual(row.temp, winter.tmean.mean())

    def test_heat_denominators(self):
        h = self.t['heat']
        np.testing.assert_allclose(h.events, h.per_year*h.years)
        self.assertEqual(h.years.unique().tolist(), [9,10,6])
        self.assertEqual(h.events.sum(), self.d.tmax.ge(35).sum())

    def test_features_invariant_to_future_removal(self):
        g = self.d.query("city=='Sheki'")
        for lag in PROTOCOLS.values():
            x,y = design(g,lag)
            for stage,(start,end) in WINDOWS.items():
                fit,check = split(x,stage,lag)
                cutoff = pd.Timestamp(start)-pd.Timedelta(days=lag)
                self.assertEqual(x.index[fit].max(), cutoff)
                self.assertEqual(x.index[check].min(),pd.Timestamp(start))
                self.assertEqual(x.index[check].max(),pd.Timestamp(end))
                self.assertFalse((fit & check).any())
                short,_ = design(g[g.date<=start],lag)
                pd.testing.assert_series_equal(short.iloc[-1],x.loc[start])
                hist = g[g.date<=cutoff].tail(30)
                self.assertEqual(x.loc[start,'tmax'], hist.tmax.iloc[-1])
                self.assertAlmostEqual(x.loc[start,'month_mean'],hist.tmean.mean())
                self.assertAlmostEqual(x.loc[start,'week_max_mean'],hist.tmax.tail(7).mean())
                self.assertEqual(y.loc[start],g[g.date==start].tmax.iloc[0])

    def test_all_saved_metrics(self):
        self.assertEqual(len(self.s),100)
        for r in self.s.itertuples():
            g=self.p[(self.p.protocol==r.protocol)&(self.p.stage==r.stage)]
            if r.city!='Pooled':
                g=g[g.city==r.city]
            for k,v in metrics(g.actual,g[r.model]).items():
                self.assertAlmostEqual(v,getattr(r,k),places=6)

    def test_baselines_and_targets(self):
        for (c,protocol,stage),g in self.p.groupby(['city','protocol','stage']):
            lag=PROTOCOLS[protocol]
            x,y=design(self.d[self.d.city==c],lag)
            fit,check=split(x,stage,lag)
            self.assertTrue(x.index[check].equals(pd.DatetimeIndex(g.date)))
            np.testing.assert_allclose(g.actual,y.loc[check])
            np.testing.assert_allclose(g.Persistence,x.loc[check,'tmax'])
            np.testing.assert_allclose(g.Climatology,climatology(y.loc[fit],x.index[check]))

    def test_dashboard_matches_results(self):
        payload=(ROOT/'docs'/'data.js').read_text(encoding='utf8')
        obj=json.loads(payload.split('=',1)[1].strip().rstrip(';'))
        np.testing.assert_allclose([r['mae'] for r in obj['scores']],self.s.mae,atol=1e-6)
        np.testing.assert_allclose([r['slope'] for r in obj['trends']],self.t['trends'].slope,atol=1e-6)


if __name__ == '__main__':
    unittest.main()
