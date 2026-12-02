import os
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Literal, Optional, Union

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import database
from weather_service import fetch_live_weather_and_soil

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
ARTIFACT_PATH = os.path.join(BASE_DIR, "crop_stress_artifacts.joblib")

ARTIFACTS: Dict[str, Any] = {}

RISK_LABELS = {0: "Low", 1: "Moderate", 2: "High", 3: "Critical"}
STAGE_WEIGHTS = {
    "Initial": 0.65,
    "Development": 0.80,
    "Mid_Season": 1.00,
    "Late_Season": 0.35,
}
LITERS_PER_MM_ACRE = 4046.86


def load_artifacts() -> None:
    """Load the dual Random Forest models and 15-crop FAO-56 registry once."""
    if not ARTIFACTS:
        if not os.path.exists(ARTIFACT_PATH):
            raise RuntimeError(f"Artifact file not found: {ARTIFACT_PATH}")
        ARTIFACTS.update(joblib.load(ARTIFACT_PATH))
        print(
            f"[ML] Loaded models: {ARTIFACTS.get('reg_model_name')} & {ARTIFACTS.get('cls_model_name')}"
        )
        print(f"[ML] Registered crops: {len(ARTIFACTS.get('crop_registry', {}))} crops")


load_artifacts()


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_artifacts()
    yield


app = FastAPI(
    title="AgriStress — Farmer & Association Water Allocator",
    description="Pure MySQL Regional Crop Stress Prediction, CRUD Field Management & Dual Stakeholder Water Allocation",
    version="4.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# -----------------------------------------------------------------------------
# Strict Domain Validation Schemas
# -----------------------------------------------------------------------------
GrowthStageType = Literal["Initial", "Development", "Mid_Season", "Late_Season"]
StakeholderRoleType = Literal["Farmer", "Association_Officer"]


class PlotCreateRequest(BaseModel):
    farmer_name: str = Field(..., min_length=1, max_length=100)
    crop_code: str = Field(..., min_length=1, max_length=50)
    growth_stage: GrowthStageType = "Mid_Season"
    area_acres: float = Field(..., gt=0.0, le=100.0)
    soil_moisture_top: Optional[float] = Field(None, ge=0.05, le=0.95)
    soil_moisture_root: Optional[float] = Field(None, ge=0.05, le=0.95)
    soil_moisture_prof: Optional[float] = Field(None, ge=0.05, le=0.95)
    prev_soil_moisture_root: Optional[float] = Field(None, ge=0.05, le=0.95)


class PlotUpdateRequest(BaseModel):
    farmer_name: Optional[str] = Field(None, min_length=1, max_length=100)
    crop_code: Optional[str] = Field(None, min_length=1, max_length=50)
    growth_stage: Optional[GrowthStageType] = None
    area_acres: Optional[float] = Field(None, gt=0.0, le=100.0)
    soil_moisture_top: Optional[float] = Field(None, ge=0.05, le=0.95)
    soil_moisture_root: Optional[float] = Field(None, ge=0.05, le=0.95)
    soil_moisture_prof: Optional[float] = Field(None, ge=0.05, le=0.95)
    prev_soil_moisture_root: Optional[float] = Field(None, ge=0.05, le=0.95)


class SimulationPlotItem(BaseModel):
    plot_id: Optional[Union[int, str]] = "Plot_1"
    farmer_name: Optional[str] = "Farmer"
    crop_code: str = Field(..., min_length=1, max_length=50)
    growth_stage: GrowthStageType = "Mid_Season"
    area_acres: float = Field(..., gt=0.0, le=100.0)
    soil_moisture_root: Optional[float] = Field(None, ge=0.05, le=0.95)


class SimulateAllocationRequest(BaseModel):
    stakeholder_role: StakeholderRoleType = "Farmer"
    cluster_id: int = Field(..., gt=0)
    available_water_liters: float = Field(..., ge=1000.0, le=5000000.0)
    water_source_type: Optional[str] = "Borewell"
    plots: List[SimulationPlotItem] = Field(..., min_length=1)


class IrrigationLogCreateRequest(BaseModel):
    stakeholder_role: StakeholderRoleType = "Association_Officer"
    total_water_allocated_liters: float = Field(..., ge=0.0)
    avg_csi: float = Field(..., ge=0.0, le=1.0)
    plots_served: int = Field(..., ge=0)


# -----------------------------------------------------------------------------
# Agronomic ML Inference Helpers (25 FAO-56 Features + Clamped Bounds)
# -----------------------------------------------------------------------------
def validate_crop_code(crop_code: str) -> None:
    """Ensure crop_code exists in crop_stress_artifacts.joblib."""
    crop_registry = ARTIFACTS.get("crop_registry", {})
    if crop_code not in crop_registry:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown crop_code '{crop_code}'. Available: {list(crop_registry.keys())}",
        )


def run_inference(
    crop_code: str,
    growth_stage: str,
    soil_type: str,
    sm_top: float,
    sm_root: float,
    sm_prof: float,
    prev_sm_root: float,
    temp_max: float,
    temp_min: float,
    humidity: float,
    wind_speed: float,
    solar_radiation: float,
    rainfall_10d: float,
    et0_10d: float,
) -> Dict[str, Any]:
    """Compute the 25 FAO-56 features and run dual Random Forest inference."""
    validate_crop_code(crop_code)

    traits = ARTIFACTS["crop_registry"][crop_code]
    kc = traits["kc"][growth_stage]
    crit_sm = traits["crit_sm"]
    temp_max_tol = traits["temp_max_tol"]
    root_depth = traits["root_depth"]

    # Clamp inputs to realistic agronomic training bounds
    c_sm_top = float(np.clip(sm_top, 0.05, 0.95))
    c_sm_root = float(np.clip(sm_root, 0.05, 0.95))
    c_sm_prof = float(np.clip(sm_prof, 0.05, 0.95))
    c_prev_sm = float(np.clip(prev_sm_root, 0.05, 0.95))

    c_tmax = float(np.clip(temp_max, 15.0, 50.0))
    c_tmin = float(np.clip(temp_min, 5.0, 40.0))
    c_humidity = float(np.clip(humidity, 10.0, 100.0))
    c_wind = float(np.clip(wind_speed, 0.1, 15.0))
    c_solar = float(np.clip(solar_radiation, 5.0, 35.0))
    c_rain = float(np.clip(rainfall_10d, 0.0, 300.0))
    c_et0 = float(np.clip(et0_10d, 5.0, 100.0))

    t_avg = (c_tmax + c_tmin) / 2.0
    es = 0.6108 * np.exp((17.27 * t_avg) / (t_avg + 237.3))
    vpd = float(np.clip(es * (1.0 - (c_humidity / 100.0)), 0.0, 6.0))

    moisture_margin = c_sm_root - crit_sm
    heat_excess = c_tmax - temp_max_tol
    temp_range = c_tmax - c_tmin
    net_water_balance = c_rain - c_et0
    soil_moisture_delta = float(np.clip(c_sm_root - c_prev_sm, -0.15, 0.15))

    row = {
        "soil_moisture_top": c_sm_top,
        "soil_moisture_root": c_sm_root,
        "soil_moisture_prof": c_sm_prof,
        "temp_max": c_tmax,
        "temp_min": c_tmin,
        "humidity": c_humidity,
        "wind_speed": c_wind,
        "solar_radiation": c_solar,
        "rainfall_10d": c_rain,
        "et0_10d": c_et0,
        "kc": kc,
        "crit_sm": crit_sm,
        "temp_max_tol": temp_max_tol,
        "root_depth": root_depth,
        "vpd": vpd,
        "temp_range": temp_range,
        "net_water_balance": net_water_balance,
        "heat_excess": heat_excess,
        "moisture_margin": moisture_margin,
        "prev_soil_moisture_root": c_prev_sm,
        "soil_moisture_delta": soil_moisture_delta,
        "growth_stage_encoded": ARTIFACTS["stage_order"][growth_stage],
        "soil_type_Alluvial_Loam": 1 if soil_type == "Alluvial_Loam" else 0,
        "soil_type_Black_Clay": 1 if soil_type == "Black_Clay" else 0,
        "soil_type_Red_Sandy": 1 if soil_type == "Red_Sandy" else 0,
    }

    X = pd.DataFrame([row])[ARTIFACTS["feature_cols"]]
    csi = float(np.clip(ARTIFACTS["reg_model"].predict(X)[0], 0.0, 1.0))
    risk_idx = int(ARTIFACTS["cls_model"].predict(X)[0])

    drivers = []
    if moisture_margin < -0.05:
        drivers.append(f"Root moisture severely below threshold by {abs(moisture_margin):.2f}")
    elif moisture_margin < 0:
        drivers.append(f"Root moisture below critical limit ({abs(moisture_margin):.2f})")

    if heat_excess > 2.5:
        drivers.append(f"Severe thermal stress (+{heat_excess:.1f}°C above tolerance)")
    elif heat_excess > 0:
        drivers.append(f"Mild heat excess (+{heat_excess:.1f}°C)")

    if vpd > 2.6:
        drivers.append(f"High atmospheric drying demand (VPD {vpd:.2f} kPa)")

    if net_water_balance < -35.0:
        drivers.append(f"10d net moisture deficit ({net_water_balance:.1f} mm)")

    if not drivers:
        drivers.append("Optimal physiological & moisture conditions")

    return {
        "crop_code": crop_code,
        "crop_category": traits["category"],
        "predicted_csi": round(csi, 4),
        "risk_level": RISK_LABELS.get(risk_idx, "Moderate"),
        "primary_driver": drivers[0],
        "all_drivers": drivers,
        "crit_sm": crit_sm,
        "temp_max_tol": temp_max_tol,
        "kc": kc,
        "root_depth": root_depth,
        "effective_sm_root": round(c_sm_root, 3),
    }


def compute_priority_score(csi: float, growth_stage: str) -> float:
    stage_w = STAGE_WEIGHTS.get(growth_stage, 0.70)
    return round(100.0 * (0.70 * csi + 0.30 * stage_w), 2)


def evaluate_and_allocate_plots(
    cluster: Dict[str, Any],
    weather: Dict[str, Any],
    plots_input: List[Dict[str, Any]],
    available_water_liters: float,
    water_source_type: str = "Borewell",
    stakeholder_role: str = "Farmer",
) -> Dict[str, Any]:
    """Run ML stress inference on a list of plots and distribute available water."""
    evaluated_plots = []
    min_csi_threshold = 0.10

    for idx, p in enumerate(plots_input, start=1):
        plot_id = p.get("plot_id", idx)
        farmer_name = p.get("farmer_name") or f"Farmer {idx}"
        crop_code = p["crop_code"]
        growth_stage = p["growth_stage"]
        area_acres = float(p["area_acres"])

        baseline_sm = (
            float(p["soil_moisture_root"])
            if p.get("soil_moisture_root") is not None
            else float(weather["soil_moisture_root"])
        )
        sm_root_blend = float(
            np.clip(0.60 * weather["soil_moisture_root"] + 0.40 * baseline_sm, 0.05, 0.95)
        )
        sm_top_src = p.get("soil_moisture_top") if p.get("soil_moisture_top") is not None else baseline_sm
        sm_prof_src = p.get("soil_moisture_prof") if p.get("soil_moisture_prof") is not None else (baseline_sm + 0.04)
        prev_sm_src = p.get("prev_soil_moisture_root") if p.get("prev_soil_moisture_root") is not None else baseline_sm

        sm_top_blend = float(np.clip(0.60 * weather["soil_moisture_top"] + 0.40 * float(sm_top_src), 0.05, 0.95))
        sm_prof_blend = float(np.clip(0.60 * weather["soil_moisture_prof"] + 0.40 * float(sm_prof_src), 0.05, 0.95))
        prev_sm_blend = float(np.clip(0.60 * weather["prev_soil_moisture_root"] + 0.40 * float(prev_sm_src), 0.05, 0.95))

        inf = run_inference(
            crop_code=crop_code,
            growth_stage=growth_stage,
            soil_type=cluster["soil_type"],
            sm_top=sm_top_blend,
            sm_root=sm_root_blend,
            sm_prof=sm_prof_blend,
            prev_sm_root=prev_sm_blend,
            temp_max=weather["temp_max"],
            temp_min=weather["temp_min"],
            humidity=weather["humidity"],
            wind_speed=weather["wind_speed"],
            solar_radiation=weather["solar_radiation"],
            rainfall_10d=weather["rainfall_10d"],
            et0_10d=weather["et0_10d"],
        )

        csi = inf["predicted_csi"]
        p_score = compute_priority_score(csi, growth_stage)

        if csi >= min_csi_threshold:
            ideal_depth_mm = max(6.0, round(csi * 32.0 * inf["kc"], 1))
        else:
            ideal_depth_mm = 0.0

        ideal_liters = round(area_acres * LITERS_PER_MM_ACRE * ideal_depth_mm, 1)
        demand_weight = (p_score * area_acres) if csi >= min_csi_threshold else 0.05

        evaluated_plots.append(
            {
                "plot_id": plot_id,
                "farmer_name": farmer_name,
                "crop_code": crop_code,
                "crop_category": inf["crop_category"],
                "growth_stage": growth_stage,
                "area_acres": round(area_acres, 2),
                "soil_moisture_root": round(baseline_sm, 3),
                "blended_soil_moisture": inf["effective_sm_root"],
                "predicted_csi": csi,
                "risk_level": inf["risk_level"],
                "priority_score": p_score,
                "demand_weight": demand_weight,
                "ideal_depth_mm": ideal_depth_mm,
                "ideal_liters": ideal_liters,
                "primary_driver": inf["primary_driver"],
                "all_drivers": inf["all_drivers"],
            }
        )

    avail_water = float(available_water_liters)
    total_ideal_liters = round(sum(p["ideal_liters"] for p in evaluated_plots), 1)
    total_demand_weight = sum(p["demand_weight"] for p in evaluated_plots)

    for p in evaluated_plots:
        if total_demand_weight > 0 and p["demand_weight"] > 0:
            share = p["demand_weight"] / total_demand_weight
            allocated_liters = round(avail_water * share, 1)
            allocated_depth_mm = round(allocated_liters / (p["area_acres"] * LITERS_PER_MM_ACRE), 1)
            p["water_share_pct"] = round(share * 100.0, 1)
            p["allocated_liters"] = allocated_liters
            p["allocated_depth_mm"] = allocated_depth_mm
        else:
            p["water_share_pct"] = 0.0
            p["allocated_liters"] = 0.0
            p["allocated_depth_mm"] = 0.0
        del p["demand_weight"]

    evaluated_plots.sort(key=lambda x: (x["priority_score"], x["predicted_csi"]), reverse=True)
    for idx, p in enumerate(evaluated_plots, start=1):
        p["priority_rank"] = idx

    balance_liters = round(avail_water - total_ideal_liters, 1)
    coverage_pct = round((avail_water / total_ideal_liters) * 100.0, 1) if total_ideal_liters > 0 else 100.0

    if balance_liters >= 0:
        water_status = "SURPLUS"
        feedback_message = (
            f"Sufficient Water Reserve: Available supply of {avail_water:,.0f} L covers 100% of "
            f"crop physiological stress requirements with a surplus of +{balance_liters:,.0f} L."
        )
    else:
        water_status = "DEFICIT"
        deficit = abs(balance_liters)
        feedback_message = (
            f"Water Deficit Warning: Available water covers {coverage_pct}% of stress demand "
            f"({deficit:,.0f} L deficit). Water is prioritized for critical & high-risk plots."
        )

    total_acreage = round(sum(p["area_acres"] for p in evaluated_plots), 1)
    total_plots = len(evaluated_plots)
    farm_avg_csi = round(float(np.mean([p["predicted_csi"] for p in evaluated_plots])), 3) if evaluated_plots else 0.0

    risk_counts = {"Low": 0, "Moderate": 0, "High": 0, "Critical": 0}
    for p in evaluated_plots:
        risk_counts[p["risk_level"]] = risk_counts.get(p["risk_level"], 0) + 1

    return {
        "stakeholder_role": stakeholder_role,
        "water_budget": {
            "available_water_liters": avail_water,
            "total_recommended_liters": total_ideal_liters,
            "water_balance_liters": balance_liters,
            "coverage_pct": coverage_pct,
            "water_status": water_status,
            "feedback_message": feedback_message,
            "water_source_type": water_source_type or "Borewell",
        },
        "summary": {
            "total_acreage": total_acreage,
            "total_plots": total_plots,
            "farm_avg_csi": farm_avg_csi,
            "risk_distribution": risk_counts,
        },
        "plots": evaluated_plots,
    }


# -----------------------------------------------------------------------------
# Static Files & Root
# -----------------------------------------------------------------------------
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def get_index():
    index_file = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "AgriStress Pure MySQL Backend is running."}


# -----------------------------------------------------------------------------
# Functional MySQL-Backed API Endpoints
# -----------------------------------------------------------------------------
@app.get("/api/clusters")
def get_clusters(state: Optional[str] = Query(None, description="Optional state filter")):
    """SELECT localized AP & Telangana farm clusters with optional WHERE state = %s."""
    clusters = database.get_all_clusters(state=state)
    all_clusters = database.get_all_clusters()
    unique_states = sorted(list(set(c["state"] for c in all_clusters)))
    crops = database.get_all_crops()
    supported_crops = list(ARTIFACTS.get("crop_registry", {}).keys())

    return {
        "status": "success",
        "database_backend": "MySQL",
        "count": len(clusters),
        "states": unique_states,
        "clusters": clusters,
        "crops_master": crops,
        "supported_crops": supported_crops,
    }


@app.get("/api/clusters/{cluster_id}/dashboard")
def get_cluster_dashboard(
    cluster_id: int,
    stakeholder_role: StakeholderRoleType = Query("Farmer"),
):
    """Fetch cluster metadata, JOIN farmer_plots with crops_master, live Open-Meteo weather,

    ML stress inference, prioritized water allocation, and recent logs.
    """
    cluster = database.get_cluster_by_id(cluster_id)
    if not cluster:
        raise HTTPException(status_code=404, detail=f"Farm cluster id={cluster_id} not found.")

    weather = fetch_live_weather_and_soil(
        latitude=float(cluster["latitude"]),
        longitude=float(cluster["longitude"]),
        fallback_data={
            "soil_moisture_top": 0.35,
            "soil_moisture_root": 0.38,
            "soil_moisture_prof": 0.42,
            "prev_soil_moisture_root": 0.38,
        },
    )

    db_plots = database.get_plots_by_cluster(cluster_id)
    avail_water = (
        float(cluster["association_water_quota_liters"])
        if stakeholder_role == "Association_Officer"
        else 50000.0
    )

    alloc = evaluate_and_allocate_plots(
        cluster=cluster,
        weather=weather,
        plots_input=db_plots,
        available_water_liters=avail_water,
        water_source_type="Canal Lift" if stakeholder_role == "Association_Officer" else "Borewell",
        stakeholder_role=stakeholder_role,
    )

    recent_logs = database.get_logs_by_cluster(cluster_id, limit=15)

    return {
        "status": "success",
        "database_backend": "MySQL",
        "cluster": cluster,
        "weather": {
            "source": weather.get("source", "Live via Open-Meteo"),
            "is_live": weather.get("is_live", True),
            "today_date": weather.get("today_date"),
            "temp_max": weather["temp_max"],
            "temp_min": weather["temp_min"],
            "humidity": weather["humidity"],
            "wind_speed": weather["wind_speed"],
            "solar_radiation": weather["solar_radiation"],
            "rainfall_10d": weather["rainfall_10d"],
            "et0_10d": weather["et0_10d"],
            "soil_moisture_top": weather["soil_moisture_top"],
            "soil_moisture_root": weather["soil_moisture_root"],
            "soil_moisture_prof": weather["soil_moisture_prof"],
            "client_latency_ms": weather.get("verification", {}).get("client_latency_ms", 120),
        },
        "db_plots": db_plots,
        "stakeholder_role": stakeholder_role,
        "water_budget": alloc["water_budget"],
        "summary": alloc["summary"],
        "plots": alloc["plots"],
        "recent_logs": recent_logs,
        "supported_crops": list(ARTIFACTS.get("crop_registry", {}).keys()),
    }


@app.post("/api/clusters/{cluster_id}/plots", status_code=status.HTTP_201_CREATED)
def create_cluster_plot(cluster_id: int, req: PlotCreateRequest):
    """INSERT INTO farmer_plots to persist a new farmer plot in MySQL."""
    cluster = database.get_cluster_by_id(cluster_id)
    if not cluster:
        raise HTTPException(status_code=404, detail=f"Farm cluster id={cluster_id} not found.")

    validate_crop_code(req.crop_code)

    sm_root = req.soil_moisture_root if req.soil_moisture_root is not None else 0.35
    sm_top = req.soil_moisture_top if req.soil_moisture_top is not None else round(max(0.05, sm_root - 0.03), 3)
    sm_prof = req.soil_moisture_prof if req.soil_moisture_prof is not None else round(min(0.95, sm_root + 0.05), 3)
    prev_sm = req.prev_soil_moisture_root if req.prev_soil_moisture_root is not None else round(max(0.05, sm_root - 0.01), 3)

    created = database.create_plot(
        cluster_id=cluster_id,
        farmer_name=req.farmer_name.strip(),
        crop_code=req.crop_code,
        growth_stage=req.growth_stage,
        area_acres=req.area_acres,
        soil_moisture_top=sm_top,
        soil_moisture_root=sm_root,
        soil_moisture_prof=sm_prof,
        prev_soil_moisture_root=prev_sm,
    )
    return {"status": "success", "plot": created}


@app.put("/api/plots/{plot_id}")
def update_existing_plot(plot_id: int, req: PlotUpdateRequest):
    """UPDATE farmer_plots SET ... WHERE plot_id = %s."""
    existing = database.get_plot_by_id(plot_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Plot id={plot_id} not found.")

    if req.crop_code is not None:
        validate_crop_code(req.crop_code)

    updated = database.update_plot(
        plot_id=plot_id,
        farmer_name=req.farmer_name.strip() if req.farmer_name is not None else None,
        crop_code=req.crop_code,
        growth_stage=req.growth_stage,
        area_acres=req.area_acres,
        soil_moisture_top=req.soil_moisture_top,
        soil_moisture_root=req.soil_moisture_root,
        soil_moisture_prof=req.soil_moisture_prof,
        prev_soil_moisture_root=req.prev_soil_moisture_root,
    )
    return {"status": "success", "plot": updated}


@app.delete("/api/plots/{plot_id}")
def remove_existing_plot(plot_id: int):
    """DELETE FROM farmer_plots WHERE plot_id = %s."""
    deleted = database.delete_plot(plot_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Plot id={plot_id} not found.")
    return {"status": "success", "deleted_plot_id": plot_id}


@app.post("/api/simulate-allocation")
def simulate_allocation(req: SimulateAllocationRequest):
    """Run live Open-Meteo + ML inference across stakeholder plots & available water."""
    cluster = database.get_cluster_by_id(req.cluster_id)
    if not cluster:
        raise HTTPException(status_code=404, detail=f"Farm cluster id={req.cluster_id} not found.")

    for item in req.plots:
        validate_crop_code(item.crop_code)

    weather = fetch_live_weather_and_soil(
        latitude=float(cluster["latitude"]),
        longitude=float(cluster["longitude"]),
    )

    plots_payload = [p.model_dump() for p in req.plots]
    alloc = evaluate_and_allocate_plots(
        cluster=cluster,
        weather=weather,
        plots_input=plots_payload,
        available_water_liters=req.available_water_liters,
        water_source_type=req.water_source_type or "Borewell",
        stakeholder_role=req.stakeholder_role,
    )

    return {
        "status": "success",
        "cluster_id": cluster["cluster_id"],
        "cluster_name": cluster["cluster_name"],
        "state": cluster["state"],
        "soil_type": cluster["soil_type"],
        "stakeholder_role": req.stakeholder_role,
        "coordinates": {"latitude": cluster["latitude"], "longitude": cluster["longitude"]},
        "weather_summary": {
            "source": weather.get("source", "Live via Open-Meteo"),
            "is_live": weather.get("is_live", True),
            "temp_max": weather["temp_max"],
            "temp_min": weather["temp_min"],
            "humidity": weather["humidity"],
            "wind_speed": weather["wind_speed"],
            "rainfall_10d": weather["rainfall_10d"],
            "et0_10d": weather["et0_10d"],
            "soil_moisture_root": weather["soil_moisture_root"],
            "client_latency_ms": weather.get("verification", {}).get("client_latency_ms", 120),
        },
        "water_budget": alloc["water_budget"],
        "summary": alloc["summary"],
        "plots": alloc["plots"],
    }


@app.post("/api/clusters/{cluster_id}/logs", status_code=status.HTTP_201_CREATED)
def save_irrigation_log(cluster_id: int, req: IrrigationLogCreateRequest):
    """INSERT INTO irrigation_logs to record an Association Officer / Farmer allocation."""
    cluster = database.get_cluster_by_id(cluster_id)
    if not cluster:
        raise HTTPException(status_code=404, detail=f"Farm cluster id={cluster_id} not found.")

    log_entry = database.create_irrigation_log(
        cluster_id=cluster_id,
        stakeholder_role=req.stakeholder_role,
        total_water_allocated_liters=req.total_water_allocated_liters,
        avg_csi=req.avg_csi,
        plots_served=req.plots_served,
    )
    return {"status": "success", "log": log_entry}


@app.get("/api/clusters/{cluster_id}/logs")
def get_cluster_logs(cluster_id: int, limit: int = Query(20, ge=1, le=100)):
    """SELECT recent allocation history from irrigation_logs for a cluster."""
    cluster = database.get_cluster_by_id(cluster_id)
    if not cluster:
        raise HTTPException(status_code=404, detail=f"Farm cluster id={cluster_id} not found.")

    logs = database.get_logs_by_cluster(cluster_id, limit=limit)
    return {"status": "success", "cluster_id": cluster_id, "logs": logs}


@app.get("/api/clusters/{cluster_id}/future-crops")
def get_future_crops_suitability(cluster_id: int):
    """Evaluates 14-day Open-Meteo forecast across all 15 crops and ranks Top 5 suitable crops."""
    cluster = database.get_cluster_by_id(cluster_id)
    if not cluster:
        raise HTTPException(status_code=404, detail=f"Farm cluster id={cluster_id} not found.")

    weather = fetch_live_weather_and_soil(
        latitude=float(cluster["latitude"]),
        longitude=float(cluster["longitude"]),
    )

    forecast_14d = weather.get("future_14d_forecast", [])
    if forecast_14d:
        avg_future_tmax = float(np.mean([day["temp_max"] for day in forecast_14d]))
        sum_future_rain = float(np.sum([day["rainfall"] for day in forecast_14d]))
        sum_future_et0 = float(np.sum([day["et0"] for day in forecast_14d]))
    else:
        avg_future_tmax = weather["temp_max"]
        sum_future_rain = weather["rainfall_10d"]
        sum_future_et0 = weather["et0_10d"]

    soil_type = cluster["soil_type"]
    baseline_sm = 0.38 if soil_type == "Black_Clay" else (0.34 if soil_type == "Alluvial_Loam" else 0.30)
    net_bal = sum_future_rain - sum_future_et0

    crop_evaluations = []
    crop_registry = ARTIFACTS.get("crop_registry", {})

    for crop_code, traits in crop_registry.items():
        inf = run_inference(
            crop_code=crop_code,
            growth_stage="Mid_Season",
            soil_type=soil_type,
            sm_top=baseline_sm,
            sm_root=baseline_sm,
            sm_prof=baseline_sm + 0.04,
            prev_sm_root=baseline_sm,
            temp_max=round(avg_future_tmax, 1),
            temp_min=round(weather["temp_min"], 1),
            humidity=weather["humidity"],
            wind_speed=weather["wind_speed"],
            solar_radiation=weather["solar_radiation"],
            rainfall_10d=round(sum_future_rain * (10.0 / 14.0), 1),
            et0_10d=round(sum_future_et0 * (10.0 / 14.0), 1),
        )

        projected_csi = inf["predicted_csi"]
        suitability_pct = round((1.0 - projected_csi) * 100.0, 1)

        reasons = []
        if traits["temp_max_tol"] >= avg_future_tmax:
            reasons.append(f"High thermal tolerance ({traits['temp_max_tol']}°C > forecast {avg_future_tmax:.1f}°C)")
        else:
            reasons.append(f"Sensitive to projected heat (+{avg_future_tmax - traits['temp_max_tol']:.1f}°C excess)")

        if traits["crit_sm"] <= baseline_sm:
            reasons.append(f"Matches soil water capacity ({soil_type})")
        else:
            reasons.append(f"Requires supplemental irrigation (crit moisture {traits['crit_sm']:.2f})")

        crop_evaluations.append(
            {
                "crop_code": crop_code,
                "crop_category": traits["category"],
                "projected_csi": projected_csi,
                "suitability_score_pct": suitability_pct,
                "risk_level": inf["risk_level"],
                "temp_tolerance": traits["temp_max_tol"],
                "critical_moisture": traits["crit_sm"],
                "reasoning": " • ".join(reasons),
            }
        )

    crop_evaluations.sort(key=lambda x: x["projected_csi"])

    return {
        "status": "success",
        "cluster_id": cluster["cluster_id"],
        "cluster_name": cluster["cluster_name"],
        "soil_type": soil_type,
        "projected_metrics": {
            "avg_future_temp_max": round(avg_future_tmax, 1),
            "sum_future_rainfall_14d": round(sum_future_rain, 1),
            "sum_future_et0_14d": round(sum_future_et0, 1),
            "projected_water_balance": round(net_bal, 1),
        },
        "forecast_14d": forecast_14d,
        "top_future_crops": crop_evaluations[:5],
        "all_ranked_crops": crop_evaluations,
    }
