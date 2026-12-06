"""
Simple, beginner-friendly MySQL database helper module.
Uses mysql-connector-python directly with explicit connections,
%s parameter placeholders, and explicit commit/close calls.
"""

import os
from typing import Any, Dict, List, Optional
import mysql.connector


def _load_env(env_path: Optional[str] = None) -> None:
    """Load key=value pairs from .env into os.environ if not already set."""
    if env_path is None:
        env_path = os.path.join(os.path.dirname(__file__), ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


_load_env()

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "YourNewPassword123")
DB_NAME = os.getenv("DB_NAME", "crop_regional_db")


def get_connection(include_db: bool = True):
    """Open and return a fresh MySQL connection."""
    config: Dict[str, Any] = {
        "host": DB_HOST,
        "port": DB_PORT,
        "user": DB_USER,
        "password": DB_PASSWORD,
        "charset": "utf8mb4",
        "use_unicode": True,
    }
    if include_db:
        config["database"] = DB_NAME
    if os.getenv("DB_SSL", "false").lower() == "true":
        config["ssl_disabled"] = False
        ssl_ca = os.getenv("DB_SSL_CA")
        if ssl_ca:
            config["ssl_ca"] = ssl_ca
    return mysql.connector.connect(**config)


# -----------------------------------------------------------------------------
# Crops Master Queries
# -----------------------------------------------------------------------------
def get_all_crops() -> List[Dict[str, Any]]:
    """Return all crops from crops_master."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT crop_code, display_name_en, display_name_te, display_name_hi,
               kc_value, critical_soil_moisture, max_temp_tolerance
        FROM crops_master
        ORDER BY crop_code ASC
        """
    )
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows


# -----------------------------------------------------------------------------
# Farm Clusters Queries
# -----------------------------------------------------------------------------
def get_all_clusters(state: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return all AP & Telangana farm clusters, optionally filtered by state."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    if state and state.lower() != "all":
        cursor.execute(
            """
            SELECT cluster_id, cluster_name, state, latitude, longitude,
                   soil_type, association_water_quota_liters
            FROM farm_clusters
            WHERE state = %s
            ORDER BY state ASC, cluster_name ASC
            """,
            (state,),
        )
    else:
        cursor.execute(
            """
            SELECT cluster_id, cluster_name, state, latitude, longitude,
                   soil_type, association_water_quota_liters
            FROM farm_clusters
            ORDER BY state ASC, cluster_name ASC
            """
        )
    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    for r in rows:
        r["latitude"] = float(r["latitude"])
        r["longitude"] = float(r["longitude"])
        r["association_water_quota_liters"] = float(r["association_water_quota_liters"])
    return rows


def get_cluster_by_id(cluster_id: int) -> Optional[Dict[str, Any]]:
    """Fetch a single farm cluster by cluster_id."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT cluster_id, cluster_name, state, latitude, longitude,
               soil_type, association_water_quota_liters
        FROM farm_clusters
        WHERE cluster_id = %s
        """,
        (cluster_id,),
    )
    row = cursor.fetchone()
    cursor.close()
    conn.close()

    if row:
        row["latitude"] = float(row["latitude"])
        row["longitude"] = float(row["longitude"])
        row["association_water_quota_liters"] = float(row["association_water_quota_liters"])
    return row


# -----------------------------------------------------------------------------
# Farmer Plots CRUD Queries
# -----------------------------------------------------------------------------
def get_plots_by_cluster(cluster_id: int) -> List[Dict[str, Any]]:
    """Fetch all farmer_plots for a cluster joined with crops_master."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT fp.plot_id, fp.cluster_id, fp.farmer_name, fp.crop_code,
               fp.growth_stage, fp.area_acres,
               fp.soil_moisture_top, fp.soil_moisture_root,
               fp.soil_moisture_prof, fp.prev_soil_moisture_root,
               cm.display_name_en, cm.display_name_te, cm.display_name_hi,
               cm.kc_value, cm.critical_soil_moisture, cm.max_temp_tolerance
        FROM farmer_plots fp
        INNER JOIN crops_master cm ON fp.crop_code = cm.crop_code
        WHERE fp.cluster_id = %s
        ORDER BY fp.plot_id ASC
        """,
        (cluster_id,),
    )
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows


def get_plot_by_id(plot_id: int) -> Optional[Dict[str, Any]]:
    """Fetch a single farmer plot by plot_id."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT fp.plot_id, fp.cluster_id, fp.farmer_name, fp.crop_code,
               fp.growth_stage, fp.area_acres,
               fp.soil_moisture_top, fp.soil_moisture_root,
               fp.soil_moisture_prof, fp.prev_soil_moisture_root,
               cm.display_name_en, cm.display_name_te, cm.display_name_hi
        FROM farmer_plots fp
        INNER JOIN crops_master cm ON fp.crop_code = cm.crop_code
        WHERE fp.plot_id = %s
        """,
        (plot_id,),
    )
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    return row


def create_plot(
    cluster_id: int,
    farmer_name: str,
    crop_code: str,
    growth_stage: str,
    area_acres: float,
    soil_moisture_top: Optional[float] = None,
    soil_moisture_root: Optional[float] = None,
    soil_moisture_prof: Optional[float] = None,
    prev_soil_moisture_root: Optional[float] = None,
) -> Dict[str, Any]:
    """Insert a new farmer plot into farmer_plots and return the created record."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        INSERT INTO farmer_plots (
            cluster_id, farmer_name, crop_code, growth_stage, area_acres,
            soil_moisture_top, soil_moisture_root, soil_moisture_prof, prev_soil_moisture_root
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            cluster_id,
            farmer_name,
            crop_code,
            growth_stage,
            area_acres,
            soil_moisture_top,
            soil_moisture_root,
            soil_moisture_prof,
            prev_soil_moisture_root,
        ),
    )
    conn.commit()
    new_plot_id = cursor.lastrowid
    cursor.close()
    conn.close()
    return get_plot_by_id(new_plot_id)


def update_plot(
    plot_id: int,
    farmer_name: Optional[str] = None,
    crop_code: Optional[str] = None,
    growth_stage: Optional[str] = None,
    area_acres: Optional[float] = None,
    soil_moisture_top: Optional[float] = None,
    soil_moisture_root: Optional[float] = None,
    soil_moisture_prof: Optional[float] = None,
    prev_soil_moisture_root: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    """Update an existing plot in farmer_plots and return the updated record."""
    existing = get_plot_by_id(plot_id)
    if not existing:
        return None

    new_farmer = farmer_name if farmer_name is not None else existing["farmer_name"]
    new_crop = crop_code if crop_code is not None else existing["crop_code"]
    new_stage = growth_stage if growth_stage is not None else existing["growth_stage"]
    new_area = area_acres if area_acres is not None else existing["area_acres"]
    new_sm_top = soil_moisture_top if soil_moisture_top is not None else existing["soil_moisture_top"]
    new_sm_root = soil_moisture_root if soil_moisture_root is not None else existing["soil_moisture_root"]
    new_sm_prof = soil_moisture_prof if soil_moisture_prof is not None else existing["soil_moisture_prof"]
    new_prev_sm = prev_soil_moisture_root if prev_soil_moisture_root is not None else existing["prev_soil_moisture_root"]

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        UPDATE farmer_plots
        SET farmer_name = %s,
            crop_code = %s,
            growth_stage = %s,
            area_acres = %s,
            soil_moisture_top = %s,
            soil_moisture_root = %s,
            soil_moisture_prof = %s,
            prev_soil_moisture_root = %s
        WHERE plot_id = %s
        """,
        (
            new_farmer,
            new_crop,
            new_stage,
            new_area,
            new_sm_top,
            new_sm_root,
            new_sm_prof,
            new_prev_sm,
            plot_id,
        ),
    )
    conn.commit()
    cursor.close()
    conn.close()
    return get_plot_by_id(plot_id)


def delete_plot(plot_id: int) -> bool:
    """Delete a plot from farmer_plots by plot_id. Returns True if a row was deleted."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("DELETE FROM farmer_plots WHERE plot_id = %s", (plot_id,))
    conn.commit()
    affected = cursor.rowcount
    cursor.close()
    conn.close()
    return affected > 0


# -----------------------------------------------------------------------------
# Irrigation Logs Queries
# -----------------------------------------------------------------------------
def create_irrigation_log(
    cluster_id: int,
    total_water_allocated_liters: float,
    avg_csi: float,
    plots_served: int,
    stakeholder_role: str = "Farmer",
) -> Dict[str, Any]:
    """Insert an allocation schedule log into irrigation_logs."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        INSERT INTO irrigation_logs (
            cluster_id, stakeholder_role, total_water_allocated_liters, avg_csi, plots_served
        ) VALUES (%s, %s, %s, %s, %s)
        """,
        (
            cluster_id,
            stakeholder_role,
            total_water_allocated_liters,
            avg_csi,
            plots_served,
        ),
    )
    conn.commit()
    log_id = cursor.lastrowid
    cursor.execute(
        """
        SELECT log_id, cluster_id, stakeholder_role,
               total_water_allocated_liters, avg_csi, plots_served, created_at
        FROM irrigation_logs
        WHERE log_id = %s
        """,
        (log_id,),
    )
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    if row and row.get("created_at"):
        row["created_at"] = row["created_at"].strftime("%Y-%m-%d %H:%M:%S")
    return row


def get_logs_by_cluster(cluster_id: int, limit: int = 20) -> List[Dict[str, Any]]:
    """Fetch recent irrigation allocation logs for a cluster."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT log_id, cluster_id, stakeholder_role,
               total_water_allocated_liters, avg_csi, plots_served, created_at
        FROM irrigation_logs
        WHERE cluster_id = %s
        ORDER BY created_at DESC, log_id DESC
        LIMIT %s
        """,
        (cluster_id, limit),
    )
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    for row in rows:
        if row.get("created_at"):
            row["created_at"] = row["created_at"].strftime("%Y-%m-%d %H:%M:%S")
    return rows
