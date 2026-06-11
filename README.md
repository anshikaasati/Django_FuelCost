# Django Fuel Route Optimization API

A production-grade, highly optimized Django API built with PostgreSQL/PostGIS, Redis, Docker, and OpenRouteService integration. It solves the fuel stop optimization problem: finding the cheapest sequence of fuel stops along a route between two US cities for a vehicle with a 500-mile range and 10 MPG fuel efficiency.

---

## 🚀 Key Features

* **$O(N)$ Greedy Optimizer**: Greedy forward-scan with look-ahead algorithm that determines the cost-optimal refueling plan. Tested and verified against a reference Dynamic Programming solver.
* **PostGIS Spatial Buffer Queries**: Candidates are queried in milliseconds using a 5-mile spatial corridor (`ST_DWithin` geography check) along the route polyline, fully indexed with GIST.
* **Ingestion Command & Geocoding Caching**: Bulk-loads 8,151 stations in seconds. Avoids API requests using a bundled local coordinates cache (`geocoding_cache.json`), with automated rate-limited fallback to Nominatim.
* **Caching & Resilience**: Redis caches route geocoding, OpenRouteService geometries, and final optimized outputs.
* **Interactive OpenAPI Docs**: Fully auto-generated Swagger UI and Redoc endpoints.
* **Production Ready**: Built with Docker compose, structured logging, thin controllers, and a clean repository-service layer pattern.

---

## 🛠️ Architecture & Technologies

* **Backend**: Django 5.1, Django REST Framework 3.15
* **Database**: PostgreSQL 16 + PostGIS extension
* **Caching**: Redis 7 + Django-Redis
* **Geospatial**: GeoDjango, GDAL, GEOS, `polyline`
* **Routing**: OpenRouteService API
* **Docker**: Multi-stage lean builds

---

## 🧠 Optimization Algorithm

The core optimization engine (`services/fuel_optimizer.py`) runs a **Greedy Forward Scan with Look-Ahead** algorithm:
1. **Initialize**: Start at the route origin with a full tank of fuel (500 miles range).
2. **Scan**: At each station:
   * **Destination in range?** If yes, buy exactly enough fuel to reach the destination and finish.
   * **Case A (Cheaper station in range)**: Look for the first station ahead that is cheaper than the current station.
     * If found and we have enough fuel to reach it, coast there.
     * If found but we don't have enough fuel, buy exactly enough at the current station to arrive at the cheaper station with 0 fuel remaining.
   * **Case B (No cheaper station in range)**: We must fill the tank to capacity (500 miles range) at the current station. Then, drive to the cheapest station reachable from here.
3. **Complexity**: $O(N)$ where $N$ is the number of stations near the route.

---

## ⚙️ Quick Start (Docker)

Ensure you have **Docker** and **Docker Compose** installed.

### 1. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your details:
```bash
cp backend/.env.example backend/.env
```
*Make sure to add a valid `ORS_API_KEY` in `backend/.env` to fetch live route geometries.*

### 2. Launch Services
Start the PostgreSQL, Redis, and Django containers:
```bash
make run
```
*This runs `docker compose up --build -d` under the hood. The database container will automatically run the PostGIS setup, and the entrypoint script will apply Django migrations.*

### 3. Ingest Fuel Price Data
Import and geocode the truck stop CSV file:
```bash
make import-data
```
*This command runs the `import_fuel_prices` management command. It imports the 8,151 records, deduplicates station entries, resolves city coordinates via the local JSON cache, and bulk-inserts them into the PostGIS database.*

### 4. Run Tests
Verify everything is working correctly:
```bash
make test
```
*Runs the full pytest test suite (including model geometry tests, command tests, repository spatial tests, and API integration tests) inside the web container.*

---

## 📡 API Reference

### 1. Optimize Route
* **Endpoint**: `POST /api/v1/routes/optimize/`
* **Payload**:
```json
{
  "start": "Dallas, TX",
  "finish": "Chicago, IL"
}
```
* **Response (HTTP 200)**:
```json
{
  "distance_miles": 967.3,
  "duration_hours": 15.2,
  "total_fuel_cost": 104.0,
  "fuel_stops": [
    {
      "name": "Cheap Stop C",
      "city": "Kankakee",
      "state": "IL",
      "price": "2.60",
      "distance_from_start": 430.0,
      "gallons_bought": 40.0,
      "segment_cost": 104.0
    }
  ],
  "route_geojson": {
    "type": "FeatureCollection",
    "features": [ ... ]
  }
}
```

### 2. Health Check
* **Endpoint**: `GET /health/`
* **Response (HTTP 200)**:
```json
{
  "status": "ok",
  "database": "ok",
  "cache": "ok",
  "stations": 8151
}
```

---

## 📖 API Documentation

Once the services are running, interactive documentation is available at:
* **Swagger UI**: [http://localhost:8000/api/schema/swagger-ui/](http://localhost:8000/api/schema/swagger-ui/)
* **Redoc**: [http://localhost:8000/api/schema/redoc/](http://localhost:8000/api/schema/redoc/)
