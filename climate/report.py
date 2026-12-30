"""Render publication figures and the compact static dashboard payload."""
import json
import numpy as np

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


from .analysis import ROOT, load, save, summarize
from .download import CITIES
from .models import evaluate

INK, GREEN, WARM, COOL = '#162f31','#007565','#c45228','#457d9e'
COLORS = [GREEN, WARM, '#7867a0', COOL]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
                     'axes.spines.right':False,'axes.spines.left':False,'axes.edgecolor':'#b9c9c5',
                     'xtick.color':INK,'ytick.color':INK,'text.color':INK,'axes.titleweight':'bold',
                     'axes.titlecolor':INK,'axes.labelcolor':INK,'axes.axisbelow':True})


def finish(fig, name, title, note):
    fig.suptitle(title,x=.065,y=.975,ha='left',fontsize=17,weight='bold')
    fig.text(.065,.025,note,fontsize=9,color='#405c5f')
    fig.tight_layout(rect=(.035,.065,.99,.92),h_pad=2.3,w_pad=3)
    fig.savefig(ROOT/'figures'/f'{name}.png',dpi=155)
    plt.close(fig)


def render(t):
    (ROOT/'figures').mkdir(exist_ok=True)
    panel, scores = t['panel'], t['scores']
    fig, axes = plt.subplots(2,2,figsize=(12,6.6),sharey=True)
    for city,ax in zip(CITIES, axes.flat):
        a=panel[(panel.city==city)&(panel.period=='Annual')]
        slope=t['trends'].query("city==@city and period=='Annual'").iloc[0].slope
        ax.bar(a.year,a.anomaly,color=np.where(a.anomaly>0,WARM,COOL),width=.82)
        ax.plot(a.year,a.anomaly.mean()+slope*(a.year-a.year.mean())/10,color=INK,lw=1.8)
        ax.axhline(0,color=INK,lw=.6)
        ax.set(ylim=(-2.7,2.7),xticks=[1991,2000,2010,2020,2025])
        ax.set_title(f'{city}    {slope:+.2f} °C / decade',loc='left')
        ax.grid(axis='y',alpha=.22)
    finish(fig,'anomalies','Annual temperature anomalies relative to 1991–2020 (°C)',
           'Daily mean temperature, averaged by year. Lines show linear fits.    •    Open-Meteo / ERA5-Land')
    fig,(ax,b)=plt.subplots(1,2,figsize=(12,5.6))
    for j,city in enumerate(CITIES):
        m=t['monthly'].query('city==@city')
        ax.plot(m.month,m.temp,'o-',lw=2,ms=4,color=COLORS[j],label=city)
        h=t['heat'].query('city==@city')
        b.bar(np.arange(4)+.2*(j-1.5),h.per_year,width=.19,color=COLORS[j])
    ax.legend(frameon=False,ncol=2,loc='upper left')
    ax.set(xticks=range(1,13),xticklabels=list('JFMAMJJASOND'),ylim=(-3,36))
    b.set(xticks=range(4),xticklabels=['1991–99','2000–09','2010–19','2020–25'])
    for a,title in [(ax,'Monthly mean temperature (°C)'),(b,'Days per year with maximum ≥35°C')]:
        a.grid(axis='y',alpha=.22)
        a.set_title(title,loc='left',pad=14)
    finish(fig,'regional','Seasonal cycles and extreme heat across four grid points',
           '1991–2025    •    Interval totals divided by years covered. Lankaran recorded zero threshold days.    •    Open-Meteo / ERA5-Land')
    fig,(a,b)=plt.subplots(1,2,figsize=(12,5))
    g=scores.query("stage=='Test' and protocol=='Archive' and city=='Pooled'").sort_values('mae')
    bars=a.barh(g.model,g.mae,color=[GREEN]+['#9dbcb4']*4,height=.65)
    a.bar_label(bars,fmt='%.3f',padding=5)
    a.invert_yaxis()
    a.set_xlim(0,4.15)
    a.set_title('Mean absolute error (°C)',loc='left')
    for j,city in enumerate(CITIES):
        r=t['residuals'].query("protocol=='Archive' and model=='Ridge' and city==@city")
        b.plot(r.month,r.bias,'o-',color=COLORS[j],label=city,lw=1.6,ms=4)
    b.axhline(0,lw=.75,c=INK)
    b.set(xticks=range(1,13),xticklabels=list('JFMAMJJASOND'))
    b.legend(ncol=2,frameon=False,fontsize=9)
    b.set_ylim(min(-2,b.get_ylim()[0]),max(2.5,b.get_ylim()[1]+.7))
    b.set_title('Ridge mean error by month (°C)',loc='left')
    finish(fig,'evaluation','Next-day maximum temperature  /  2021–2025 holdout',
           'Latest input is seven days before target. Positive errors indicate overprediction.    •    Open-Meteo / ERA5-Land')
    obj={name:json.loads(df.to_json(orient='records',date_format='iso',double_precision=6))
         for name,df in t.items() if name!='predictions'}
    obj['locations']={city:list(coords) for city,coords in CITIES.items()}
    (ROOT/'docs'/'data.js').write_text('const DATA='+json.dumps(obj,separators=(',',':'),allow_nan=False)+';\n',
                                      encoding='utf8')


def build():
    d=load()
    tables=summarize(d)
    tables.update(evaluate(d))
    save(tables)
    render(tables)
    return tables


if __name__=='__main__':
    build()
