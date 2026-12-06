# AgriStress — Farmer Water & Crop Allocation Tool

A pure **MySQL + FastAPI + Vanilla HTML/CSS/JS** agronomic web application designed for **Individual Farmers**, powered by **Open-Meteo Live Satellite Weather & Soil Moisture (11km ECMWF Grid)**, **Dual FAO-56 Random Forest ML Models**, **Full Field CRUD**, and **Multi-Language Support (English, తెలుగు, हिन्दी)**.

---

## 🌟 Key Features

1. **Pure MySQL 4-Table Normalized Architecture (`schema.sql` & `database.py`)**
   - Uses `mysql-connector-python` directly with clean parameterized SQL queries (`%s` placeholders, explicit commits and closes) — zero ORMs, zero SQLite.
   - **4 Normalized Tables**:
     - `crops_master`: Exact 15 crops from `crop_stress_artifacts.joblib` with localized English, Telugu, and Hindi display names plus `kc_value`, `critical_soil_moisture`, and `max_temp_tolerance`.
     - `farm_clusters`: 8 localized Telangana & Andhra Pradesh farm clusters with GPS coordinates, soil classification (`Black_Clay`, `Red_Sandy`, `Alluvial_Loam`), and water capacity metadata.
     - `farmer_plots`: Farmer plot records linked via foreign keys to `farm_clusters` and `crops_master`.
     - `irrigation_logs`: Saved farmer irrigation schedule history (`stakeholder_role = 'Farmer'`, `total_water_allocated_liters`, `avg_csi`, `plots_served`, `created_at`).

2. **Localized AP & Telangana Farm Clusters (8 Clusters)**
   - **Telangana**: Shadnagar Ayacut Cluster, Miryalaguda Canal Command, Bodhan Nizamsagar Block, Siddipet Komaticheruvu Farms.
   - **Andhra Pradesh**: Tenali Western Canal Block, Anantapur Tadipatri Drip Zone, Bhimavaram Godavari Delta Block, Nandyal KC Canal Ayacut.

3. **Interactive Farmer Water & Field Workflow**
   - Enter/slide available borewell, tank, or farm pond water supply (`Liters`), add/edit/delete field plots (`POST`, `PUT`, `DELETE` persisted in MySQL), and simulate live FAO-56 stress & prioritized water allocation.
   - Save irrigation runs via **Save Irrigation Schedule** (`POST /api/clusters/{cluster_id}/logs`) and inspect **Saved Irrigation Schedules / Logs** directly on the dashboard.
   - Explore 14-day Open-Meteo climate forecasts and **Top 5 Recommended Crops** ranked by projected suitability.

4. **Multi-Language Accessibility (English, తెలుగు, हिन्दी)**
   - First-visit Pre-Dashboard Language Selection welcome screen (`localStorage`) plus compact navbar switcher (`EN | తెలుగు | हिन्दी`).
   - Dynamically translates all UI headers, KPIs, all 15 crop names, soil types, growth stages, risk levels, stress driver explanations, and Chart.js visualizations while keeping backend ML/API keys strictly in English.

5. **Earthy Agrarian Theme**
   - Styled with `#312C18` (Deep Olive Charcoal), `#4C543D` (Moss Forest), `#A4B092` (Muted Sage Green), `#EAE5D9` (Oat Cream), and `#F6F3EC` (Elevated Cards).

---

## 🚀 Quickstart

### 1. Install Dependencies
```bash
cd /Users/rohith/crop-region-dashboard
pip install -r requirements.txt mysql-connector-python pytest
```

### 2. Configure MySQL (`.env`)
Ensure MySQL is running locally (`127.0.0.1:3306`) and configure `.env`:
```env
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=YourNewPassword123
DB_NAME=crop_regional_db
```

### 3. Build Schema & Seed MySQL Database
```bash
python3 seed_data.py
```

### 4. Start the Application
```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```
Open **`http://localhost:8000/`** in your browser.

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Serves the vanilla HTML/CSS/JS dashboard |
| `GET` | `/api/clusters` | `SELECT` AP & Telangana farm clusters (`?state=` optional) & 15 crops |
| `GET` | `/api/clusters/{cluster_id}/dashboard` | `JOIN farmer_plots` + `crops_master`, live Open-Meteo weather & ML allocation |
| `POST` | `/api/clusters/{cluster_id}/plots` | `INSERT INTO farmer_plots` |
| `PUT` | `/api/plots/{plot_id}` | `UPDATE farmer_plots` |
| `DELETE` | `/api/plots/{plot_id}` | `DELETE FROM farmer_plots` |
| `POST` | `/api/simulate-allocation` | Live Open-Meteo + 25-feature ML inference for farmer plots |
| `POST` | `/api/clusters/{cluster_id}/logs` | `INSERT INTO irrigation_logs` (saves farmer irrigation schedule) |
| `GET` | `/api/clusters/{cluster_id}/logs` | `SELECT` saved farmer irrigation logs for a cluster |
| `GET` | `/api/clusters/{cluster_id}/future-crops` | Evaluates 14-day forecast across all 15 crops and ranks Top 5 |

---

## 🧪 Automated Testing
```bash
python3 -m pytest test_app.py -v
```
