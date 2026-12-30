"""Rolling-origin feature availability, fixed estimators, chronological evaluation."""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.inspection import permutation_importance

from .analysis import load, save

SEED = 42
PROTOCOLS = {'Archive': 7, 'Same-day proxy': 1}
WINDOWS = {'Validation': ('2016-01-01','2020-12-31'), 'Test': ('2021-01-01','2025-12-31')}


def design(g, lag):
    """Index by target day. Shift source observations BEFORE any rolling operation."""
    if lag < 1:
        raise ValueError('Future or target information')
    s = g.set_index('date')[['tmax','tmin','tmean']].sort_index()
    if not s.index.equals(pd.date_range(s.index.min(),s.index.max())):
        raise ValueError('Daily time axis required')
    history = s.shift(lag)
    x = history.copy()
    x['previous_max'] = history.tmax.shift(1)
    x['week_max_mean'] = history.tmax.rolling(7).mean()
    x['week_max_sd'] = history.tmax.rolling(7).std()
    x['month_mean'] = history.tmean.rolling(30).mean()
    phase = 2*np.pi*(x.index.dayofyear-1)/np.where(x.index.is_leap_year,366,365)
    for k in (1,2):
        x[f'sin{k}'], x[f'cos{k}'] = np.sin(k*phase), np.cos(k*phase)
    x['year'] = x.index.year - 1991
    x = x.dropna()
    return x, s.tmax.loc[x.index]


def climatology(y, dates):
    """31-calendar-day circular mean, mapped onto a leap-year calendar."""
    def day(index):
        return pd.to_datetime('2000-'+index.strftime('%m-%d')).dayofyear.to_numpy()-1
    bins = day(y.index)
    def smooth(a):
        return sum(np.roll(a, step) for step in range(-15,16))
    mean = smooth(np.bincount(bins, weights=y, minlength=366))/smooth(np.bincount(bins, minlength=366))
    return mean[day(dates)]


def split(x, window, lag):
    start, end = WINDOWS[window]
    # Leave the same availability gap for labels when fitting at each boundary.
    return x.index <= pd.Timestamp(start)-pd.Timedelta(days=lag), (x.index >= start) & (x.index <= end)


def estimators():
    return {
        'Ridge': make_pipeline(StandardScaler(), Ridge(alpha=10)),
        'Random Forest': RandomForestRegressor(n_estimators=80, min_samples_leaf=8,
                  max_features=.8, n_jobs=3, random_state=SEED),
        'Gradient Boosting': GradientBoostingRegressor(n_estimators=100, learning_rate=.06,
                  max_depth=2, min_samples_leaf=15, random_state=SEED)
    }


def metrics(y,p):
    return dict(mae=mean_absolute_error(y,p),rmse=root_mean_squared_error(y,p),
                r2=r2_score(y,p),bias=np.mean(p-y),n=len(y))


def evaluate(d):
    scores, forecasts, importance, residuals = [], [], [], []
    for city, g in d.groupby('city'):
        for protocol, lag in PROTOCOLS.items():
            print(city, protocol, flush=True)
            x, y = design(g, lag)
            for stage in WINDOWS:
                fit, check = split(x,stage,lag)
                xx, yy = x.loc[check], y.loc[check]
                pred = {'Persistence': xx.tmax.to_numpy(),
                        'Climatology': climatology(y.loc[fit],xx.index)}
                tags = dict(city=city,protocol=protocol,stage=stage)
                for model, obj in estimators().items():
                    obj.fit(x.loc[fit],y.loc[fit])
                    pred[model] = obj.predict(xx)
                    if stage == 'Test':
                        imp = permutation_importance(obj, xx, yy, n_repeats=5,
                                      random_state=SEED, scoring='neg_mean_absolute_error')
                        for name, avg, sd in zip(xx.columns,imp.importances_mean,imp.importances_std):
                            importance.append(dict(**tags,model=model,feature=name,delta_mae=avg,sd=sd))
                forecasts.append(pd.DataFrame(dict(**tags,date=xx.index,actual=yy.to_numpy(),**pred)))
                for model, values in pred.items():
                    scores.append(dict(**tags,model=model,**metrics(yy,values)))
                    if stage == 'Test':
                        err = pd.Series(values-yy, index=xx.index)
                        for month, e in err.groupby(err.index.month):
                            residuals.append(dict(**tags,model=model,month=month,
                                                  bias=e.mean(),mae=e.abs().mean(),n=len(e)))
    f = pd.concat(forecasts, ignore_index=True)
    for (protocol,stage), part in f.groupby(['protocol','stage']):
        for model in part.columns[5:]:
            scores.append(dict(city='Pooled',protocol=protocol,stage=stage,model=model,
                               **metrics(part.actual,part[model])))
    return dict(scores=pd.DataFrame(scores),predictions=f,importance=pd.DataFrame(importance),
                residuals=pd.DataFrame(residuals))


if __name__ == '__main__':
    save(evaluate(load()))
