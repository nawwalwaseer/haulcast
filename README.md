# Haulcast

Haulcast helps a truck driver choose the safest route. It compares three truck routes using the weather forecast for the time the truck will reach each point, the weight of the load, and the travel time.

**Live app:** https://haulcast-ten.vercel.app

**Built with:** React, TypeScript, MapLibre GL, Django and Django REST Framework

![Three routes from Norfolk to Savannah, with risk levels and the forecast slider](docs/screenshot.png)

## What it does

- Finds three different truck routes for a trip
- Checks the forecast every 10, 25 or 50 miles, at the truck's estimated arrival time
- Gives every checkpoint a risk level and says what caused it
- Recommends a route and explains the choice in plain words
- Shows the routes, checkpoints, arrival times and risk levels on a map
- Shows a risk, wind, rain or snow heatmap along the trip, with a 0 to 48 hour slider
- Works on phones, tablets and desktops

## Run it locally

You need Python 3.12 or later and Node 22 or later. No API keys or database are needed.

```bash
# API, in one terminal
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd backend
DJANGO_DEBUG=1 ../.venv/bin/python manage.py runserver 8100

# Web app, in a second terminal
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## Tests

```bash
cd backend && ../.venv/bin/python manage.py test
cd frontend && npm test
```

The backend tests cover every threshold and load rule, the route ranking, rest stops, arrival-time weather, route selection and the API. They use fake services, so they do not need the internet.

## How a trip is planned

1. **Routes.** Valhalla gives truck routes that respect the total weight. If it finds fewer than three different routes, the app asks for trips that pass through areas to the side of the direct line. Routes that share most of their road, or turn back on themselves, are dropped.
2. **Arrival times.** Each checkpoint gets its own arrival time from the router's speed for that part of the road. Driver rest is added by default: a 30 minute break after 8 hours of driving and 10 hours off after 11 hours. It can be turned off.
3. **Weather.** Open-Meteo gives the hourly forecast. Wind is interpolated to the minute of arrival. Rain and snow use the total for the hour of arrival.
4. **Risk.** The worst of wind, rain and snow sets the level.
5. **Recommendation.** Routes are compared in the order below.

### Risk rules

| Condition | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind (mph) | under 25 | 25 to 34 | 35 to 44 | 45 to 54 | 55 or more |
| Rain (in/hr) | under 0.10 | 0.10 to 0.25 | 0.25 to 0.50 | 0.50 to 1.00 | over 1.00 |
| Snow (in/hr) | under 0.5 | 0.5 to 1.0 | 1.0 to 2.0 | 2.0 to 3.0 | over 3.0 |

Load rules: 45 to 54 mph with more than 30,000 lb is No Travel, and 35 to 44 mph with more than 40,000 lb is Severe.

### Choosing the best route

1. Fewest Severe miles
2. Fewest High miles
3. Lowest average risk
4. Shortest travel time

### Decisions where the rules were open

| Question | Decision |
| --- | --- |
| Where does a route with No Travel miles rank? | Always below a route that can be driven. If every route has No Travel miles, the app recommends none. |
| What about values between two bands, such as 34.5 mph? | A level lasts until the next one starts, so 34.5 mph is Moderate. |
| A value on a shared limit, such as 0.25 in/hr of rain? | The higher level, because it is safer. |
| Does wind mean steady wind or gusts? | Steady wind sets the level. Gusts are shown for each checkpoint. |
| How many miles does a checkpoint stand for? | The road up to halfway to the checkpoints next to it. |
| When is average risk "the same"? | Within 0.1 on the 0 to 4 scale. Without this, a tiny difference could add many hours. |
| Where does the slider start? | At departure, so the truck on the map moves with the forecast. |

## The heatmap

The API sends the full 49 hours for a grid around the routes in one response. The browser works out once which grid points affect each pixel. After that, each frame is only a weighted sum, so the slider moves smoothly and needs no more requests.

## Project layout

```
backend/planner/
  risk.py        thresholds and load rules
  recommend.py   ranking and its explanation
  schedule.py    driver breaks and rest
  routing.py     finding three different truck routes
  weather.py     forecasts and arrival-time conditions
  heatmap.py     grid around the routes
  service.py     puts one trip together
  tests/
frontend/src/
  components/    form, map, route cards, forecast slider
  lib/           heatmap drawing, truck position, formatting
api/index.py     entry point on Vercel
```

## API

| Request | Purpose |
| --- | --- |
| `GET /api/places?q=chicago` | Place search |
| `POST /api/plan` | Routes, checkpoints, recommendation and heatmap |

```json
{
  "origin": { "lat": 41.8756, "lon": -87.6244 },
  "destination": { "lat": 39.7392, "lon": -104.9849 },
  "load_lb": 42000,
  "interval_miles": 25,
  "departure": "2026-12-26T08:00",
  "include_rest": true
}
```

Leave out `departure` to leave now. A departure without a time zone is local to the origin.

## Limits

- The routing, weather and place services are free public servers with usage limits. Results are cached, and the app shows a clear message when a service is busy.
- Trips with more than 420 checkpoints in total use the next larger interval, and the app says so.
- Some places have fewer than three sensible truck routes. The app shows the ones it found.
- Departures can be up to 10 days ahead, because the forecast must cover the whole trip.
- This is a planning aid. Drivers must still follow posted truck limits and official warnings.

## Data

Routes: [Valhalla](https://valhalla.github.io/valhalla/) and [OSRM](https://project-osrm.org/). Weather: [Open-Meteo](https://open-meteo.com/). Place search: [Photon](https://photon.komoot.io/). Map: [OpenFreeMap](https://openfreemap.org/) and OpenStreetMap contributors.
