# Azerbaijan Climate Intelligence — Historical Climate Analysis & Machine Learning

[Interactive dashboard](https://moustafazade-ops.github.io/azerbaijan-climate-intelligence/) · [Executed notebook](analysis.ipynb) · [Daily dataset](data/daily.csv) · [Model results](results/scores.csv)

**Which location was warmest, and where was extreme heat most frequent?** Those questions have different answers in this dataset. Lankaran had the highest long-run mean temperature, while Sheki had the most days reaching 35°C. The forecasting experiment also finds that a simple linear model beat both tree ensembles on held-out data.

This study covers four locations in Azerbaijan from 1 January 1991 through 31 December 2025. All values are **modeled ERA5-Land historical estimates**. Actual conditions at individual weather stations or within urban neighborhoods can differ.

![Anomalies at four city locations, with linear fits](figures/anomalies.png)

## Temperature change

| City | Daily mean, 1991–2025 | Annual trend, °C/decade | Approx. 95% interval | 2025 anomaly | Days ≥35°C | Highest daily maximum |
|---|---:|---:|---:|---:|---:|---:|
| Baku | 15.39°C | +0.50 | +0.34 to +0.65 | +0.70°C | 7 | 35.9°C |
| Ganja | 12.65°C | +0.55 | +0.36 to +0.74 | +1.03°C | 42 | 37.4°C |
| Sheki | 12.78°C | +0.65 | +0.39 to +0.90 | +1.07°C | 103 | 38.8°C |
| Lankaran | 16.57°C | +0.51 | +0.31 to +0.70 | +0.70°C | 0 | 34.4°C |

The fitted annual trend was positive at each point. The largest seasonal estimate in Sheki was in winter (+0.75°C per decade), while Baku’s largest was in summer (+0.60°C per decade). The uncertainty intervals overlap considerably. These point estimates alone do not demonstrate statistically distinct rates of warming. The analysis describes associations with time and cannot isolate causes.

**Method.** Daily mean temperature is averaged by year and by complete meteorological season. December belongs to the following winter (DJF). Spring is March–May, summer June–August and autumn September–November. Partial winters at both edges are excluded. Each anomaly subtracts the city’s equal-year mean for the corresponding period during 1991–2020. Winter uses the 29 complete seasons ending in 1992–2020. The 35-year overall mean in the table weights each day equally.

[Trend estimates](results/trends.csv) use ordinary least squares with time measured in decades. Approximate individual intervals use Newey–West standard errors with three annual lags, Bartlett weights, an n/(n−2) correction and t critical values. Short series, the lag choice, spatial dependence and multiple comparisons limit inference. The intervals do not include reanalysis uncertainty.

![Regional seasonal cycle and annualized threshold counts](figures/regional.png)

**Extreme heat.** A threshold day has a 2 m daily maximum ≥35°C. This exploratory absolute threshold counts successive days individually. It does not measure heatwave duration, humidity or health risk. Sheki averaged 2.11, 2.00, 4.50 and 3.17 days per year across the four successive [intervals](results/heat.csv). The first covers 1991–1999 and the last only 2020–2025. The series does not show a steady decade-by-decade increase. The notebook also checks a 30°C threshold.

## Next-day maximum temperature

At the end of local day **t**, predict the daily maximum for **t+1**. This is a retrospective benchmark. [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) lists a nominal five-day release delay for ERA5-Land. The primary **Archive** experiment allows weather inputs through **t−6** (seven days before the target), adding a day of margin. The same restriction applies to fitting labels. The download contains the current archive, so actual issue-time availability and revisions cannot be verified. A live deployment would require archived vintages or a real-time feed.

**Pooled holdout results, 2021–2025 · 7,304 city-days**

| Model | MAE °C ↓ | RMSE °C ↓ | R² ↑ | Mean error °C |
|---|---:|---:|---:|---:|
| Ridge Regression | **2.604** | **3.335** | **0.843** | +0.049 |
| Gradient Boosting | 2.676 | 3.404 | 0.836 | −0.292 |
| Seasonal climatology | 2.750 | 3.489 | 0.828 | −0.982 |
| Random Forest | 2.798 | 3.565 | 0.821 | −0.266 |
| Persistence | 3.400 | 4.375 | 0.730 | +0.002 |

Ridge reduced MAE by 0.145°C (5.3%) relative to climatology, calculated before rounding. Random Forest lost to climatology overall and in Ganja, Sheki and Lankaran. High R² partly reflects seasonality. Pooled metrics use all prediction rows together, so R² also includes between-city differences.

The **Same-day proxy** is a sensitivity experiment with hypothetical access to complete day-t values at cutoff. Here Ridge scored 1.633°C MAE versus 1.755°C for conventional persistence. This assumption cannot be met by the historical API in real time. Results from the two timing scenarios should be compared within their respective information sets.

![Pooled errors and monthly biases by location](figures/evaluation.png)

### Evaluation design

1. Fit separately for each city using 1991–2015 history. Drop the initial warm-up required by lagged windows. Freeze each fit across validation targets in 2016–2020. Rank fixed specifications by pooled validation MAE. Ridge led with 2.464°C under the archive assumption.
2. Refit using available history through 2020 and score all specifications for 2021–2025. The last archive training labels are 25 December 2015 and 25 December 2020 respectively. Each forecast uses only the history allowed by its own cutoff, including newly available earlier holdout days. No random time splitting is used.
3. Persistence repeats the latest available maximum. Climatology averages training maxima within ±15 calendar days of the target month and day on a circular 366-day template. It excludes all validation or test labels for the corresponding fit. The descriptive climate normals never enter prediction.
4. Shift daily maxima, minima and means before creating a preceding maximum, seven-day mean and standard deviation of maxima, and 30-day mean of daily means. Add target-year offset and two pairs of annual Fourier terms. Fit scaling on training inputs only. [Model definitions](climate/models.py) fix Ridge α=10, 80 forest trees and 100 depth-two boosting stages. Stochastic estimators use seed 42.
5. Compute mean absolute error, root mean squared error, coefficient of determination and signed bias (prediction minus reanalysis). Review [daily forecasts](results/predictions.csv), [monthly errors](results/residuals.csv) and [permutation importance](results/importance.csv).

**Error structure.** Despite small pooled Ridge bias, the 669 holdout city-days reaching 30°C had mean error −2.52°C. This diagnostic conditions on the realized outcome, which is unknown at issuance. City-specific lag-one error correlations ranged from 0.66 to 0.78. Consecutive errors are dependent, so the score differences are descriptive. At Baku, shuffling the first annual cosine increased test MAE by 3.52°C. The importance values average five shuffles per model and feature. Shuffling can disrupt physical relationships and correlated inputs can substitute for each other. Importance cannot establish causal effects.

## Data and provenance

[Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) requests explicitly select `models=era5_land`, land cells, Celsius and `Asia/Baku`. The [manifest](data/provenance.json) records exact URLs, UTC retrieval times, coordinates, returned elevations, units and SHA-256 digests. The 0.1° grid is about 11 km north to south. Open-Meteo uses hourly reanalysis to supply daily summaries and applies default elevation adjustment. We use the API’s daily dates as delivered, without independently reconstructing historical daylight-saving transitions.

| Location | Requested latitude, longitude | Returned grid coordinates | API elevation |
|---|---|---|---:|
| Baku | 40.4093, 49.8671 | 40.4, 49.9 | 28 m |
| Ganja | 40.6828, 46.3606 | 40.7, 46.4 | 414 m |
| Sheki | 41.1919, 47.1706 | 41.2, 47.2 | 553 m |
| Lankaran | 38.7543, 48.8506 | 38.8, 48.9 | −18 m |

The CSV key is `city, date` (ISO calendar date). Columns `tmin`, `tmean` and `tmax` correspond to the API’s `temperature_2m_min`, `temperature_2m_mean` and `temperature_2m_max` in °C. All 51,136 rows passed validation. The pipeline checks exact calendars, missing values, uniqueness, broad plausibility bounds and temperature ordering. It performs no interpolation or synthetic replacement. Four grid points cannot represent national exposure. Spatial smoothing, terrain, coastline and unresolved urban conditions may affect extremes.

## Reproduce

Use **Python 3.12** from the repository root. The included snapshot supports offline analysis once dependencies are available.

```bash
python -m venv .venv
# On Windows PowerShell use .\.venv\Scripts\Activate.ps1
source .venv/bin/activate
python -m pip install -r requirements.txt
python execute.py
python -m unittest discover -s tests -v
python -m http.server 8000 --directory docs
```

Open [localhost:8000](http://localhost:8000/). The static site also runs by opening `docs/index.html` directly. GitHub Pages serves `/docs` on `main`.

- `python execute.py` runs the notebook in the active interpreter and rebuilds the result tables, figures and dashboard payload. For a script-only build run `python -m climate.report`.
- To refresh from the network, run `python -m climate.download` before rebuilding. It stages all four validated responses before replacing the snapshot. The upstream archive may change. Review the manifest, output changes and written interpretations after a refresh.
- The terrain layer is bundled. Optional regeneration with `python -m climate.terrain` retrieves elevation tiles and Natural Earth geometry. Map pins use requested coordinates. Terrain shading encodes elevation only.

## Attribution

Weather data via [Open-Meteo](https://doi.org/10.5281/zenodo.7970649), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). ERA5-Land by Muñoz Sabater, J. (2019), [Copernicus Climate Change Service Climate Data Store](https://doi.org/10.24381/cds.e2161bac), ECMWF. Contains modified Copernicus Climate Change Service information. The study reformats the daily summaries, aggregates them and derives predictions. Neither the European Commission nor ECMWF is responsible for this use.

Cartography uses [Natural Earth 1:10m](https://github.com/nvkelso/natural-earth-vector) country and lake geometry and [Mapzen Terrain Tiles on AWS](https://registry.opendata.aws/terrain-tiles/), accessed 30 December 2026. See [terrain data sources and attribution](https://github.com/tilezen/joerd/blob/master/docs/attribution.md).

Global terrain credits include the U.S. Geological Survey (GMTED2010 and SRTM), NOAA (ETOPO1) and the European Union’s Copernicus programme (EU-DEM layers for European coverage).
