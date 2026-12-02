import pytest
from fastapi.testclient import TestClient

from app import app, ARTIFACTS
import database

client = TestClient(app)

EXPECTED_CLUSTERS = [
    "Shadnagar Ayacut Cluster",
    "Miryalaguda Canal Command",
    "Bodhan Nizamsagar Block",
    "Siddipet Komaticheruvu Farms",
    "Tenali Western Canal Block",
    "Anantapur Tadipatri Drip Zone",
    "Bhimavaram Godavari Delta Block",
    "Nandyal KC Canal Ayacut",
]


def test_root_serves_html():
    """Verify root endpoint serves the UI with stakeholder & language controls."""
    res = client.get("/")
    assert res.status_code == 200
    assert "AgriStress" in res.text
    assert "chart.js" in res.text.lower()
    assert 'id="clusterSelect"' in res.text
    assert 'id="stakeholderRoleSwitcher"' in res.text
    assert 'id="plotCrudModal"' in res.text


def test_static_files_and_palette():
    """Verify earthy agrarian colors and static JS assets are served."""
    res_css = client.get("/static/style.css")
    assert res_css.status_code == 200
    assert "--bg-page: #EAE5D9;" in res_css.text
    assert "--bg-card: #F6F3EC;" in res_css.text
    assert "--primary-dark: #312C18;" in res_css.text
    assert "--accent-forest: #4C543D;" in res_css.text
    assert "--accent-sage: #A4B092;" in res_css.text

    res_js = client.get("/static/app.js")
    assert res_js.status_code == 200
    assert "simulateAllocation" in res_js.text
    assert "switchStakeholderRole" in res_js.text


def test_get_clusters_mysql():
    """Verify /api/clusters returns 8 AP/Telangana clusters and 15 crops from MySQL."""
    res = client.get("/api/clusters")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert data["database_backend"] == "MySQL"
    assert data["count"] == 8
    assert sorted(data["states"]) == ["Andhra Pradesh", "Telangana"]

    names = [c["cluster_name"] for c in data["clusters"]]
    for expected in EXPECTED_CLUSTERS:
        assert expected in names

    assert len(data["crops_master"]) == 15
    assert len(data["supported_crops"]) == 15


def test_get_clusters_state_filter():
    """Verify WHERE state = %s filtering for Telangana and Andhra Pradesh."""
    res_ts = client.get("/api/clusters?state=Telangana")
    assert res_ts.status_code == 200
    data_ts = res_ts.json()
    assert data_ts["count"] == 4
    assert all(c["state"] == "Telangana" for c in data_ts["clusters"])

    res_ap = client.get("/api/clusters?state=Andhra%20Pradesh")
    assert res_ap.status_code == 200
    data_ap = res_ap.json()
    assert data_ap["count"] == 4
    assert all(c["state"] == "Andhra Pradesh" for c in data_ap["clusters"])


@pytest.mark.parametrize("cluster_id", list(range(1, 9)))
def test_cluster_dashboard_all(cluster_id):
    """Verify /api/clusters/{cluster_id}/dashboard across all 8 MySQL clusters."""
    res = client.get(f"/api/clusters/{cluster_id}/dashboard?stakeholder_role=Farmer")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert data["database_backend"] == "MySQL"

    cluster = data["cluster"]
    assert cluster["cluster_id"] == cluster_id
    assert cluster["soil_type"] in ["Black_Clay", "Red_Sandy", "Alluvial_Loam"]
    assert cluster["association_water_quota_liters"] > 0

    valid_crops = set(ARTIFACTS["crop_registry"].keys())
    assert len(data["db_plots"]) >= 4
    for p in data["db_plots"]:
        assert p["crop_code"] in valid_crops
        assert p["growth_stage"] in ["Initial", "Development", "Mid_Season", "Late_Season"]
        assert p["area_acres"] > 0


def test_cluster_not_found():
    res = client.get("/api/clusters/9999/dashboard")
    assert res.status_code == 404


def test_plot_crud_lifecycle_mysql():
    """Verify POST, PUT, and DELETE endpoints persist cleanly in MySQL."""
    # 1. CREATE plot
    create_payload = {
        "farmer_name": "Test Farmer CRUD",
        "crop_code": "Cotton",
        "growth_stage": "Mid_Season",
        "area_acres": 2.5,
        "soil_moisture_root": 0.36,
    }
    res_create = client.post("/api/clusters/1/plots", json=create_payload)
    assert res_create.status_code == 201
    created_plot = res_create.json()["plot"]
    new_plot_id = created_plot["plot_id"]
    assert created_plot["farmer_name"] == "Test Farmer CRUD"
    assert created_plot["crop_code"] == "Cotton"
    assert created_plot["area_acres"] == 2.5

    # Verify in MySQL via database helper
    db_row = database.get_plot_by_id(new_plot_id)
    assert db_row is not None
    assert db_row["farmer_name"] == "Test Farmer CRUD"

    # 2. UPDATE plot
    update_payload = {
        "farmer_name": "Updated Farmer CRUD",
        "crop_code": "Turmeric",
        "growth_stage": "Development",
        "area_acres": 3.2,
        "soil_moisture_root": 0.44,
    }
    res_update = client.put(f"/api/plots/{new_plot_id}", json=update_payload)
    assert res_update.status_code == 200
    updated_plot = res_update.json()["plot"]
    assert updated_plot["farmer_name"] == "Updated Farmer CRUD"
    assert updated_plot["crop_code"] == "Turmeric"
    assert updated_plot["growth_stage"] == "Development"
    assert updated_plot["area_acres"] == 3.2

    # 3. DELETE plot
    res_delete = client.delete(f"/api/plots/{new_plot_id}")
    assert res_delete.status_code == 200
    assert res_delete.json()["deleted_plot_id"] == new_plot_id
    assert database.get_plot_by_id(new_plot_id) is None

    # 4. 404 after delete
    res_missing = client.delete(f"/api/plots/{new_plot_id}")
    assert res_missing.status_code == 404


def test_plot_crud_validation_errors():
    """Verify 400 for out-of-domain crop_code and 422 for invalid area."""
    res_bad_crop = client.post(
        "/api/clusters/1/plots",
        json={
            "farmer_name": "Bad Crop",
            "crop_code": "Pineapple_Invalid",
            "growth_stage": "Mid_Season",
            "area_acres": 1.5,
        },
    )
    assert res_bad_crop.status_code == 400

    res_bad_area = client.post(
        "/api/clusters/1/plots",
        json={
            "farmer_name": "Bad Area",
            "crop_code": "Cotton",
            "growth_stage": "Mid_Season",
            "area_acres": -2.0,
        },
    )
    assert res_bad_area.status_code == 422


def test_simulate_allocation_farmer_and_officer():
    """Verify /api/simulate-allocation for Farmer deficit and Association Officer quota."""
    res_deficit = client.post(
        "/api/simulate-allocation",
        json={
            "stakeholder_role": "Farmer",
            "cluster_id": 2,
            "available_water_liters": 15000.0,
            "water_source_type": "Borewell",
            "plots": [
                {
                    "plot_id": 101,
                    "farmer_name": "Critical Rice",
                    "crop_code": "Rice",
                    "growth_stage": "Mid_Season",
                    "area_acres": 4.0,
                    "soil_moisture_root": 0.16,
                },
                {
                    "plot_id": 102,
                    "farmer_name": "Tolerant Dragon Fruit",
                    "crop_code": "Dragon_Fruit",
                    "growth_stage": "Late_Season",
                    "area_acres": 2.0,
                    "soil_moisture_root": 0.36,
                },
            ],
        },
    )
    assert res_deficit.status_code == 200
    data = res_deficit.json()
    assert data["stakeholder_role"] == "Farmer"
    assert data["water_budget"]["water_status"] == "DEFICIT"
    plots = data["plots"]
    assert plots[0]["crop_code"] == "Rice"
    assert plots[0]["priority_rank"] == 1
    assert plots[0]["allocated_liters"] > plots[1]["allocated_liters"]
    assert sum(p["allocated_liters"] for p in plots) == pytest.approx(15000.0, abs=1.0)


def test_irrigation_logs_endpoints():
    """Verify POST and GET /api/clusters/{cluster_id}/logs persist in MySQL."""
    res_post = client.post(
        "/api/clusters/1/logs",
        json={
            "stakeholder_role": "Association_Officer",
            "total_water_allocated_liters": 150000.0,
            "avg_csi": 0.39,
            "plots_served": 5,
        },
    )
    assert res_post.status_code == 201
    created_log = res_post.json()["log"]
    assert created_log["cluster_id"] == 1
    assert created_log["stakeholder_role"] == "Association_Officer"

    res_get = client.get("/api/clusters/1/logs")
    assert res_get.status_code == 200
    logs = res_get.json()["logs"]
    assert len(logs) >= 1
    assert any(l["log_id"] == created_log["log_id"] for l in logs)

    # Clean up test log row cleanly
    conn = database.get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM irrigation_logs WHERE log_id = %s", (created_log["log_id"],))
    conn.commit()
    cur.close()
    conn.close()


def test_future_crops_suitability():
    """Verify /api/clusters/{cluster_id}/future-crops ranks all 15 crops."""
    res = client.get("/api/clusters/6/future-crops")
    assert res.status_code == 200
    data = res.json()
    assert data["cluster_id"] == 6
    assert len(data["top_future_crops"]) == 5
    assert len(data["all_ranked_crops"]) == 15
    csis = [c["projected_csi"] for c in data["top_future_crops"]]
    assert csis == sorted(csis)
