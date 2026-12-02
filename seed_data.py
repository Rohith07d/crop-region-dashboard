"""
Seeds the pure MySQL database `crop_regional_db` by executing `schema.sql`
and inserting:
1. All 15 crops from `crop_stress_artifacts.joblib` into `crops_master`
2. 8 localized AP & Telangana farm clusters into `farm_clusters`
3. 4-5 realistic farmer plots per cluster into `farmer_plots`
4. Sample irrigation schedule logs into `irrigation_logs`
"""

import os
import joblib
from database import get_connection, DB_HOST, DB_PORT, DB_USER, DB_NAME

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")
ARTIFACT_PATH = os.path.join(BASE_DIR, "crop_stress_artifacts.joblib")

# Multi-language display names matching the exact 15 keys in crop_stress_artifacts.joblib
CROP_DISPLAY_NAMES = {
    "Rice": ("Rice", "వరి", "धान"),
    "Cotton": ("Cotton", "పత్తి", "कपास"),
    "Maize": ("Maize", "మొక్కజొన్న", "मक्का"),
    "Soybean": ("Soybean", "సోయాబీన్", "सोयाबीन"),
    "Groundnut": ("Groundnut", "వేరుశెనగ", "मूंगफली"),
    "Chilli_Export": ("Chilli Export", "మిరప (ఎగుమతి)", "मिर्च (निर्यात)"),
    "Turmeric": ("Turmeric", "పసుపు", "हल्दी"),
    "Gherkins": ("Gherkins", "దోసకాయలు (ఘెర్కిన్స్)", "खीरा (घेरकिन्स)"),
    "Dragon_Fruit": ("Dragon Fruit", "డ్రాగన్ ఫ్రూట్", "ड्रैगन फ्रूट"),
    "Pomegranate": ("Pomegranate", "దానిమ్మ", "अनार"),
    "Avocado": ("Avocado", "అవకాడో", "एवोकैडो"),
    "Quinoa": ("Quinoa", "క్వినోవా", "क्विनोआ"),
    "Bell_Pepper": ("Bell Pepper", "క్యాప్సికం (బెల్ పెప్పర్)", "शिमला मिर्च"),
    "Guava_Export": ("Guava Export", "జామ (ఎగుమతి)", "अमरूद (निर्यात)"),
    "Okra_Export": ("Okra Export", "బెండకాయ (ఎగుమతి)", "भिंडी (निर्यात)"),
}

# 8 Localized Telangana & Andhra Pradesh Farm Clusters
CLUSTERS_DATA = [
    {
        "cluster_name": "Shadnagar Ayacut Cluster",
        "state": "Telangana",
        "latitude": 17.0700,
        "longitude": 78.2100,
        "soil_type": "Red_Sandy",
        "association_water_quota_liters": 150000.0,
    },
    {
        "cluster_name": "Miryalaguda Canal Command",
        "state": "Telangana",
        "latitude": 16.8700,
        "longitude": 79.5600,
        "soil_type": "Black_Clay",
        "association_water_quota_liters": 250000.0,
    },
    {
        "cluster_name": "Bodhan Nizamsagar Block",
        "state": "Telangana",
        "latitude": 18.6600,
        "longitude": 77.8800,
        "soil_type": "Black_Clay",
        "association_water_quota_liters": 200000.0,
    },
    {
        "cluster_name": "Siddipet Komaticheruvu Farms",
        "state": "Telangana",
        "latitude": 18.1000,
        "longitude": 78.8500,
        "soil_type": "Red_Sandy",
        "association_water_quota_liters": 120000.0,
    },
    {
        "cluster_name": "Tenali Western Canal Block",
        "state": "Andhra Pradesh",
        "latitude": 16.2400,
        "longitude": 80.6400,
        "soil_type": "Alluvial_Loam",
        "association_water_quota_liters": 280000.0,
    },
    {
        "cluster_name": "Anantapur Tadipatri Drip Zone",
        "state": "Andhra Pradesh",
        "latitude": 14.9100,
        "longitude": 78.0100,
        "soil_type": "Red_Sandy",
        "association_water_quota_liters": 100000.0,
    },
    {
        "cluster_name": "Bhimavaram Godavari Delta Block",
        "state": "Andhra Pradesh",
        "latitude": 16.5400,
        "longitude": 81.5200,
        "soil_type": "Alluvial_Loam",
        "association_water_quota_liters": 300000.0,
    },
    {
        "cluster_name": "Nandyal KC Canal Ayacut",
        "state": "Andhra Pradesh",
        "latitude": 15.4800,
        "longitude": 78.4800,
        "soil_type": "Black_Clay",
        "association_water_quota_liters": 180000.0,
    },
]

# 4-5 Realistic Plots per Cluster (strictly valid crop_code and growth_stage values)
PLOTS_DATA = {
    "Shadnagar Ayacut Cluster": [
        {"farmer_name": "K. Venkataiah", "crop_code": "Cotton", "growth_stage": "Mid_Season", "area_acres": 2.5, "sm_top": 0.32, "sm_root": 0.35, "sm_prof": 0.40, "prev_sm": 0.34},
        {"farmer_name": "M. Laxmi Bai", "crop_code": "Maize", "growth_stage": "Development", "area_acres": 1.5, "sm_top": 0.35, "sm_root": 0.38, "sm_prof": 0.42, "prev_sm": 0.37},
        {"farmer_name": "P. Srinivas", "crop_code": "Groundnut", "growth_stage": "Mid_Season", "area_acres": 2.0, "sm_top": 0.30, "sm_root": 0.34, "sm_prof": 0.39, "prev_sm": 0.32},
        {"farmer_name": "G. Chandrasekhar", "crop_code": "Dragon_Fruit", "growth_stage": "Initial", "area_acres": 1.0, "sm_top": 0.28, "sm_root": 0.31, "sm_prof": 0.36, "prev_sm": 0.29},
        {"farmer_name": "R. Narasimha", "crop_code": "Okra_Export", "growth_stage": "Development", "area_acres": 1.2, "sm_top": 0.34, "sm_root": 0.37, "sm_prof": 0.41, "prev_sm": 0.35},
    ],
    "Miryalaguda Canal Command": [
        {"farmer_name": "V. Ramachandra Reddy", "crop_code": "Rice", "growth_stage": "Mid_Season", "area_acres": 3.0, "sm_top": 0.44, "sm_root": 0.48, "sm_prof": 0.52, "prev_sm": 0.46},
        {"farmer_name": "B. Yadagiri", "crop_code": "Cotton", "growth_stage": "Mid_Season", "area_acres": 2.5, "sm_top": 0.36, "sm_root": 0.39, "sm_prof": 0.44, "prev_sm": 0.38},
        {"farmer_name": "T. Anjamma", "crop_code": "Soybean", "growth_stage": "Development", "area_acres": 2.0, "sm_top": 0.38, "sm_root": 0.41, "sm_prof": 0.45, "prev_sm": 0.40},
        {"farmer_name": "S. Lingaiah", "crop_code": "Chilli_Export", "growth_stage": "Mid_Season", "area_acres": 1.8, "sm_top": 0.35, "sm_root": 0.38, "sm_prof": 0.43, "prev_sm": 0.36},
    ],
    "Bodhan Nizamsagar Block": [
        {"farmer_name": "S. Rajeshwar", "crop_code": "Turmeric", "growth_stage": "Mid_Season", "area_acres": 2.2, "sm_top": 0.40, "sm_root": 0.43, "sm_prof": 0.47, "prev_sm": 0.42},
        {"farmer_name": "K. Govind Rao", "crop_code": "Rice", "growth_stage": "Development", "area_acres": 3.5, "sm_top": 0.46, "sm_root": 0.50, "sm_prof": 0.54, "prev_sm": 0.48},
        {"farmer_name": "D. Shankar", "crop_code": "Soybean", "growth_stage": "Late_Season", "area_acres": 2.0, "sm_top": 0.35, "sm_root": 0.38, "sm_prof": 0.42, "prev_sm": 0.37},
        {"farmer_name": "A. Gangadhar", "crop_code": "Maize", "growth_stage": "Mid_Season", "area_acres": 2.5, "sm_top": 0.38, "sm_root": 0.40, "sm_prof": 0.45, "prev_sm": 0.39},
    ],
    "Siddipet Komaticheruvu Farms": [
        {"farmer_name": "E. Prabhakar", "crop_code": "Maize", "growth_stage": "Mid_Season", "area_acres": 2.0, "sm_top": 0.34, "sm_root": 0.37, "sm_prof": 0.42, "prev_sm": 0.36},
        {"farmer_name": "N. Sravanthi", "crop_code": "Chilli_Export", "growth_stage": "Development", "area_acres": 1.5, "sm_top": 0.36, "sm_root": 0.39, "sm_prof": 0.44, "prev_sm": 0.38},
        {"farmer_name": "J. Mallesham", "crop_code": "Pomegranate", "growth_stage": "Initial", "area_acres": 2.5, "sm_top": 0.30, "sm_root": 0.33, "sm_prof": 0.38, "prev_sm": 0.32},
        {"farmer_name": "P. Kavitha", "crop_code": "Gherkins", "growth_stage": "Mid_Season", "area_acres": 1.2, "sm_top": 0.33, "sm_root": 0.36, "sm_prof": 0.40, "prev_sm": 0.35},
    ],
    "Tenali Western Canal Block": [
        {"farmer_name": "Ch. Nageswara Rao", "crop_code": "Rice", "growth_stage": "Mid_Season", "area_acres": 3.0, "sm_top": 0.45, "sm_root": 0.49, "sm_prof": 0.53, "prev_sm": 0.47},
        {"farmer_name": "G. Subbalakshmi", "crop_code": "Turmeric", "growth_stage": "Development", "area_acres": 1.8, "sm_top": 0.40, "sm_root": 0.43, "sm_prof": 0.48, "prev_sm": 0.41},
        {"farmer_name": "K. Sambasiva Rao", "crop_code": "Maize", "growth_stage": "Initial", "area_acres": 2.0, "sm_top": 0.42, "sm_root": 0.45, "sm_prof": 0.49, "prev_sm": 0.43},
        {"farmer_name": "M. Srinivasa Rao", "crop_code": "Okra_Export", "growth_stage": "Mid_Season", "area_acres": 1.6, "sm_top": 0.41, "sm_root": 0.44, "sm_prof": 0.48, "prev_sm": 0.42},
    ],
    "Anantapur Tadipatri Drip Zone": [
        {"farmer_name": "B. Ramanjaneyulu", "crop_code": "Groundnut", "growth_stage": "Mid_Season", "area_acres": 3.5, "sm_top": 0.22, "sm_root": 0.26, "sm_prof": 0.34, "prev_sm": 0.25},
        {"farmer_name": "S. Nagabhushanam", "crop_code": "Dragon_Fruit", "growth_stage": "Development", "area_acres": 2.0, "sm_top": 0.24, "sm_root": 0.28, "sm_prof": 0.35, "prev_sm": 0.26},
        {"farmer_name": "K. Venkataramudu", "crop_code": "Pomegranate", "growth_stage": "Mid_Season", "area_acres": 2.5, "sm_top": 0.25, "sm_root": 0.29, "sm_prof": 0.36, "prev_sm": 0.28},
        {"farmer_name": "Y. Obulamma", "crop_code": "Quinoa", "growth_stage": "Initial", "area_acres": 1.5, "sm_top": 0.20, "sm_root": 0.24, "sm_prof": 0.32, "prev_sm": 0.22},
        {"farmer_name": "N. Suryanarayana", "crop_code": "Guava_Export", "growth_stage": "Development", "area_acres": 2.0, "sm_top": 0.26, "sm_root": 0.30, "sm_prof": 0.36, "prev_sm": 0.28},
    ],
    "Bhimavaram Godavari Delta Block": [
        {"farmer_name": "P. Krishnam Raju", "crop_code": "Rice", "growth_stage": "Mid_Season", "area_acres": 4.0, "sm_top": 0.48, "sm_root": 0.52, "sm_prof": 0.56, "prev_sm": 0.50},
        {"farmer_name": "M. Kanaka Durga", "crop_code": "Okra_Export", "growth_stage": "Mid_Season", "area_acres": 1.8, "sm_top": 0.42, "sm_root": 0.45, "sm_prof": 0.49, "prev_sm": 0.43},
        {"farmer_name": "K. Satyanarayana", "crop_code": "Bell_Pepper", "growth_stage": "Development", "area_acres": 1.5, "sm_top": 0.38, "sm_root": 0.41, "sm_prof": 0.46, "prev_sm": 0.40},
        {"farmer_name": "V. Venkanna", "crop_code": "Avocado", "growth_stage": "Initial", "area_acres": 1.4, "sm_top": 0.44, "sm_root": 0.47, "sm_prof": 0.51, "prev_sm": 0.45},
    ],
    "Nandyal KC Canal Ayacut": [
        {"farmer_name": "D. Madhava Reddy", "crop_code": "Cotton", "growth_stage": "Mid_Season", "area_acres": 3.0, "sm_top": 0.32, "sm_root": 0.36, "sm_prof": 0.42, "prev_sm": 0.35},
        {"farmer_name": "C. Jayaramaiah", "crop_code": "Chilli_Export", "growth_stage": "Mid_Season", "area_acres": 2.2, "sm_top": 0.30, "sm_root": 0.34, "sm_prof": 0.40, "prev_sm": 0.33},
        {"farmer_name": "G. Ramasubbamma", "crop_code": "Maize", "growth_stage": "Development", "area_acres": 2.0, "sm_top": 0.35, "sm_root": 0.39, "sm_prof": 0.44, "prev_sm": 0.37},
        {"farmer_name": "T. Mallikarjuna", "crop_code": "Guava_Export", "growth_stage": "Late_Season", "area_acres": 1.8, "sm_top": 0.34, "sm_root": 0.38, "sm_prof": 0.43, "prev_sm": 0.36},
    ],
}


def execute_schema(cursor) -> None:
    """Read schema.sql and run each SQL DDL statement cleanly."""
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        raw_sql = f.read()

    # Strip full-line '--' comments before splitting by ';'
    cleaned_lines = []
    for line in raw_sql.splitlines():
        if not line.strip().startswith("--"):
            cleaned_lines.append(line)
    cleaned_sql = "\n".join(cleaned_lines)

    for statement in cleaned_sql.split(";"):
        stmt = statement.strip()
        if stmt:
            cursor.execute(stmt)


def seed_database() -> None:
    print(f"Connecting to MySQL at {DB_HOST}:{DB_PORT} as '{DB_USER}'...")
    conn = get_connection(include_db=False)
    cursor = conn.cursor()

    print(f"Executing schema.sql to build normalized database '{DB_NAME}'...")
    execute_schema(cursor)
    conn.commit()
    print("4-table schema created successfully.")

    # 1. Seed crops_master directly from crop_stress_artifacts.joblib
    artifacts = joblib.load(ARTIFACT_PATH)
    crop_registry = artifacts["crop_registry"]

    crop_count = 0
    for crop_code, traits in crop_registry.items():
        en_name, te_name, hi_name = CROP_DISPLAY_NAMES.get(
            crop_code, (crop_code.replace("_", " "), crop_code, crop_code)
        )
        kc_mid = float(traits["kc"]["Mid_Season"])
        crit_sm = float(traits["crit_sm"])
        max_tol = float(traits["temp_max_tol"])

        cursor.execute(
            """
            INSERT INTO crops_master (
                crop_code, display_name_en, display_name_te, display_name_hi,
                kc_value, critical_soil_moisture, max_temp_tolerance
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (crop_code, en_name, te_name, hi_name, kc_mid, crit_sm, max_tol),
        )
        crop_count += 1
    print(f"Seeded {crop_count} crops into crops_master.")

    # 2. Seed farm_clusters and farmer_plots
    cluster_id_map = {}
    for cluster in CLUSTERS_DATA:
        cursor.execute(
            """
            INSERT INTO farm_clusters (
                cluster_name, state, latitude, longitude, soil_type, association_water_quota_liters
            ) VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                cluster["cluster_name"],
                cluster["state"],
                cluster["latitude"],
                cluster["longitude"],
                cluster["soil_type"],
                cluster["association_water_quota_liters"],
            ),
        )
        cluster_id_map[cluster["cluster_name"]] = cursor.lastrowid
    print(f"Seeded {len(cluster_id_map)} AP & Telangana clusters into farm_clusters.")

    plot_count = 0
    for cluster_name, plots in PLOTS_DATA.items():
        cid = cluster_id_map[cluster_name]
        for p in plots:
            cursor.execute(
                """
                INSERT INTO farmer_plots (
                    cluster_id, farmer_name, crop_code, growth_stage, area_acres,
                    soil_moisture_top, soil_moisture_root, soil_moisture_prof, prev_soil_moisture_root
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    cid,
                    p["farmer_name"],
                    p["crop_code"],
                    p["growth_stage"],
                    p["area_acres"],
                    p["sm_top"],
                    p["sm_root"],
                    p["sm_prof"],
                    p["prev_sm"],
                ),
            )
            plot_count += 1
    print(f"Seeded {plot_count} realistic farmer plots into farmer_plots.")

    # 3. Seed an initial sample allocation log per cluster for Association Officer history
    log_count = 0
    for cluster in CLUSTERS_DATA:
        cid = cluster_id_map[cluster["cluster_name"]]
        num_plots = len(PLOTS_DATA[cluster["cluster_name"]])
        cursor.execute(
            """
            INSERT INTO irrigation_logs (
                cluster_id, stakeholder_role, total_water_allocated_liters, avg_csi, plots_served
            ) VALUES (%s, %s, %s, %s, %s)
            """,
            (cid, "Association_Officer", cluster["association_water_quota_liters"], 0.42, num_plots),
        )
        log_count += 1
    print(f"Seeded {log_count} baseline records into irrigation_logs.")

    conn.commit()
    cursor.close()
    conn.close()
    print("Database seeding completed cleanly!")


if __name__ == "__main__":
    seed_database()
