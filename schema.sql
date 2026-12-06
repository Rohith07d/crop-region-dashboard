-- =============================================================================
-- AgriStress Regional Crop & Water Allocation Database Schema (Pure MySQL)
-- Database: crop_regional_db
-- 4 Normalized Tables: crops_master, farm_clusters, farmer_plots, irrigation_logs
-- =============================================================================

DROP DATABASE IF EXISTS crop_regional_db;

CREATE DATABASE crop_regional_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE crop_regional_db;

-- -----------------------------------------------------------------------------
-- 1. Crops Master Table (Exact 15 Crops from crop_stress_artifacts.joblib)
-- -----------------------------------------------------------------------------
CREATE TABLE crops_master (
    crop_code VARCHAR(50) PRIMARY KEY,
    display_name_en VARCHAR(100) NOT NULL,
    display_name_te VARCHAR(100) NOT NULL,
    display_name_hi VARCHAR(100) NOT NULL,
    kc_value DOUBLE NOT NULL CHECK (kc_value > 0),
    critical_soil_moisture DOUBLE NOT NULL CHECK (critical_soil_moisture > 0 AND critical_soil_moisture <= 1.0),
    max_temp_tolerance DOUBLE NOT NULL CHECK (max_temp_tolerance > 0)
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- 2. Farm Clusters Table (Localized AP & Telangana Ayacuts / Canal Commands)
-- -----------------------------------------------------------------------------
CREATE TABLE farm_clusters (
    cluster_id INT AUTO_INCREMENT PRIMARY KEY,
    cluster_name VARCHAR(100) UNIQUE NOT NULL,
    state VARCHAR(50) NOT NULL,
    latitude DECIMAL(8, 4) NOT NULL,
    longitude DECIMAL(8, 4) NOT NULL,
    soil_type VARCHAR(30) NOT NULL CHECK (soil_type IN ('Black_Clay', 'Red_Sandy', 'Alluvial_Loam')),
    association_water_quota_liters DOUBLE NOT NULL CHECK (association_water_quota_liters > 0)
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- 3. Farmer Plots Table (Individual Fields Mapped to Clusters & Crops)
-- -----------------------------------------------------------------------------
CREATE TABLE farmer_plots (
    plot_id INT AUTO_INCREMENT PRIMARY KEY,
    cluster_id INT NOT NULL,
    farmer_name VARCHAR(100) NOT NULL,
    crop_code VARCHAR(50) NOT NULL,
    growth_stage VARCHAR(30) NOT NULL CHECK (growth_stage IN ('Initial', 'Development', 'Mid_Season', 'Late_Season')),
    area_acres DOUBLE NOT NULL CHECK (area_acres > 0),
    soil_moisture_top DOUBLE CHECK (soil_moisture_top IS NULL OR (soil_moisture_top >= 0.05 AND soil_moisture_top <= 0.95)),
    soil_moisture_root DOUBLE CHECK (soil_moisture_root IS NULL OR (soil_moisture_root >= 0.05 AND soil_moisture_root <= 0.95)),
    soil_moisture_prof DOUBLE CHECK (soil_moisture_prof IS NULL OR (soil_moisture_prof >= 0.05 AND soil_moisture_prof <= 0.95)),
    prev_soil_moisture_root DOUBLE CHECK (prev_soil_moisture_root IS NULL OR (prev_soil_moisture_root >= 0.05 AND prev_soil_moisture_root <= 0.95)),
    FOREIGN KEY (cluster_id) REFERENCES farm_clusters(cluster_id) ON DELETE CASCADE,
    FOREIGN KEY (crop_code) REFERENCES crops_master(crop_code) ON DELETE CASCADE
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- 4. Irrigation Allocation Logs Table (Farmer Schedule History)
-- -----------------------------------------------------------------------------
CREATE TABLE irrigation_logs (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    cluster_id INT NOT NULL,
    stakeholder_role VARCHAR(40) NOT NULL DEFAULT 'Farmer',
    total_water_allocated_liters DOUBLE NOT NULL CHECK (total_water_allocated_liters >= 0),
    avg_csi DOUBLE NOT NULL CHECK (avg_csi >= 0.0 AND avg_csi <= 1.0),
    plots_served INT NOT NULL CHECK (plots_served >= 0),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (cluster_id) REFERENCES farm_clusters(cluster_id) ON DELETE CASCADE
) ENGINE=InnoDB;
