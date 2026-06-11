# Loom Video Demo Script

This script outlines a 5-minute technical walkthrough of the submission, suitable for recording a Loom video to showcase the implementation details.

---

## 🎬 Introduction (0:00 - 0:45)
* **Visual**: Show the project running locally, with the Swagger UI page open at `http://localhost:8000/api/schema/swagger-ui/`.
* **Talk Track**:
  > "Hi everyone, today I'll walk you through my implementation of the Fuel Route Optimization API. The task is to build a production-quality API in Django that calculates the optimal, cheapest refueling stops along a route in the USA.
  > 
  > The system is fully containerised using Docker Compose, integrating PostGIS for spatial queries and Redis for caching. We'll start with the API behavior and then dive into the codebase and algorithms."

---

## 📡 API Demo (0:45 - 1:45)
* **Visual**: Expand the `/api/v1/routes/optimize/` POST endpoint in Swagger. Click "Try it out" and execute it with:
  ```json
  {
    "start": "Dallas, TX",
    "finish": "Chicago, IL"
  }
  ```
  Show the HTTP 200 response, highlighting the `total_fuel_cost`, the list of `fuel_stops` with prices and gallons bought, and the `route_geojson` object.
* **Talk Track**:
  > "As you can see, the API takes a simple start and finish location. It geocodes them, retrieves the route polyline from OpenRouteService, snaps our CSV fuel stations onto it, and runs the optimizer.
  > 
  > The response contains the total route distance, duration, total fuel cost, and a list of specific fuel stops with coordinate-based projection. It also returns a complete GeoJSON feature collection that can be rendered on a map.
  > 
  > If we look at the health check endpoint, `/health/`, it provides the system health, cache connectivity, database status, and a count of the imported fuel stations—currently 6,626 unique stations."

---

## 🛠️ Codebase & Database Design (1:45 - 3:00)
* **Visual**: Open VS Code and show the `fuel/models.py` file, highlighting the `geom` PointField and the GIST index.
* **Talk Track**:
  > "Let's look at the database model. We have a `FuelStation` table storing metadata and prices. To support rapid coordinate checks, we use a PostGIS `PointField` for the geometry.
  > 
  > By placing a spatial GIST index on this field, we perform fast indexing. When a route is requested, we build a 5-mile corridor around the route's LineString geometry using Django's `geom__distance_lte` with a distance buffer. This maps directly to a PostGIS `ST_DWithin` geography query, allowing us to prune the search space from 6,626 records to a handful of candidate stations in milliseconds."

---

## 🧠 Optimization Algorithm (3:00 - 4:15)
* **Visual**: Open `services/fuel_optimizer.py`. Highlight the `optimize` method.
* **Talk Track**:
  > "The core business logic runs in the `FuelOptimizer` class, which is a pure Python service—making it fully unit-testable in isolation without ORM or database dependencies.
  > 
  > The optimizer implements a **Greedy Forward Scan with Look-Ahead** algorithm. Starting at the beginning of the route with a full tank of fuel, it continually checks if the destination is reachable.
  > 
  > If not, it searches for a cheaper station within our current fuel range. If one is found, we buy just enough fuel at the current station to arrive at the cheaper station with 0 range. If no cheaper station is reachable, we fill our tank to capacity and proceed to the cheapest reachable station.
  > 
  > This algorithm has $O(N)$ time complexity and has been mathematically verified against a Dynamic Programming reference solver on over 200+ randomized test cases."

---

## 🏗️ Caching & Ingestion Pipelines (4:15 - 5:00)
* **Visual**: Show `fuel/management/commands/import_fuel_prices.py` and the `geocoding_cache.json` file.
* **Talk Track**:
  > "Finally, let's talk about performance and integration boundaries. To avoid hitting external geocoding APIs during the CSV ingestion, the import command uses a local JSON geocoding cache. If a city isn't in the cache, it falls back to Nominatim with a 1-second rate-limiter, then stores it in the cache.
  > 
  > We also use Redis caching extensively: we cache start/finish geocoding coordinates, ORS routing API responses, and the final optimized route payloads, meaning repeated calls return in less than 5 milliseconds.
  > 
  > Thank you for reviewing this submission, and feel free to reach out with any questions!"
