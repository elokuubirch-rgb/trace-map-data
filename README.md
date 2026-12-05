# trace-map-data

Per-city metro, tunnel and traffic-signal data for the Trace app.

- `index.json` lists cities, bounding boxes, file paths, sizes and SHA-256.
- `cities/<id>/metro.json`, `tunnels.json`, `signals.json` hold WGS-84 coordinates.
- `scripts/build_city.py` rebuilds a city from the Overpass API.

Data © OpenStreetMap contributors, available under the Open Database License (ODbL) 1.0: https://www.openstreetmap.org/copyright
