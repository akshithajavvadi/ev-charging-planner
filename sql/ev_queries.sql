-- ============================================================
-- EV Adoption & Charging Planning: corrected SQL queries
-- Table name used below: ev_data  (load cleaned_EV_data.csv into a table with this name,
-- or replace "ev_data" with your own table name).
-- Columns: region_country, category, parameter, mode, powertrain, year, unit, value, "Aggregate group"
--
-- WHY THESE WERE CORRECTED (defect log):
--   #1 powertrain = 'EV' is the TOTAL; BEV/PHEV/FCEV are its parts. Never sum them together.
--   #2 The table holds World + regional aggregates + countries. Summing all rows double counts.
--   #4 Shares (%) cannot be added or averaged across vehicle modes. Compare one mode (Cars).
-- ============================================================

-- Q0. Data profile
SELECT COUNT(*) AS total_rows FROM ev_data;
SELECT category, COUNT(*) AS row_count FROM ev_data GROUP BY category;

-- Q1a. Global EV sales and stock by year (World rows only, EV total, all modes)
SELECT year,
       SUM(CASE WHEN parameter = 'EV sales' THEN value END) AS ev_sales,
       SUM(CASE WHEN parameter = 'EV stock' THEN value END) AS ev_stock
FROM ev_data
WHERE category = 'Historical'
  AND region_country = 'World'
  AND powertrain = 'EV'
  AND parameter IN ('EV sales', 'EV stock')
GROUP BY year
ORDER BY year;

-- Q1b. 2035 scenarios (World, EV total)
SELECT category,
       SUM(CASE WHEN parameter = 'EV sales' THEN value END) AS ev_sales_2035,
       SUM(CASE WHEN parameter = 'EV stock' THEN value END) AS ev_stock_2035
FROM ev_data
WHERE category IN ('Projection-CPS', 'Projection-STEPS')
  AND region_country = 'World'
  AND powertrain = 'EV'
  AND year = 2035
  AND parameter IN ('EV sales', 'EV stock')
GROUP BY category;

-- Q2. Top 10 countries by EV sales share, 2025, passenger cars only
SELECT region_country AS country,
       value AS ev_sales_share_pct
FROM ev_data
WHERE category = 'Historical'
  AND year = 2025
  AND mode = 'Cars'
  AND powertrain = 'EV'
  AND parameter = 'EV sales share'
  AND "Aggregate group" IN ('Other', 'Projection_country')   -- countries only
ORDER BY value DESC, region_country
LIMIT 10;

-- Q3. EV sales and stock by vehicle mode, 2025 (World)
SELECT mode,
       SUM(CASE WHEN parameter = 'EV sales' THEN value END) AS ev_sales,
       SUM(CASE WHEN parameter = 'EV stock' THEN value END) AS ev_stock
FROM ev_data
WHERE category = 'Historical'
  AND year = 2025
  AND region_country = 'World'
  AND powertrain = 'EV'
  AND parameter IN ('EV sales', 'EV stock')
GROUP BY mode
ORDER BY ev_stock DESC;

-- Q4. EV sales and stock by powertrain, 2025 (World; BEV, PHEV, FCEV only)
SELECT powertrain,
       SUM(CASE WHEN parameter = 'EV sales' THEN value END) AS ev_sales,
       SUM(CASE WHEN parameter = 'EV stock' THEN value END) AS ev_stock
FROM ev_data
WHERE category = 'Historical'
  AND year = 2025
  AND region_country = 'World'
  AND powertrain IN ('BEV', 'PHEV', 'FCEV')
  AND parameter IN ('EV sales', 'EV stock')
GROUP BY powertrain
ORDER BY ev_stock DESC;

-- Q5. Top 10 countries by EV stock, 2025 (countries only, EV total, all modes)
SELECT region_country AS country,
       SUM(value) AS ev_stock_2025
FROM ev_data
WHERE category = 'Historical'
  AND year = 2025
  AND powertrain = 'EV'
  AND parameter = 'EV stock'
  AND "Aggregate group" IN ('Other', 'Projection_country')
GROUP BY region_country
ORDER BY ev_stock_2025 DESC
LIMIT 10;

-- ============================================================
-- QUALITY CHECKS (evidence for the validation log)
-- ============================================================

-- QC1. Duplicate-key check (expect 0 rows)
SELECT region_country, category, parameter, mode, powertrain, year, COUNT(*) AS n
FROM ev_data
GROUP BY region_country, category, parameter, mode, powertrain, year
HAVING COUNT(*) > 1;

-- QC2. Why the old totals were wrong: naive sum of all rows vs World-only (2025 EV stock)
SELECT
  (SELECT SUM(value) FROM ev_data
    WHERE parameter = 'EV stock' AND category = 'Historical' AND year = 2025)            AS naive_sum_all_rows,
  (SELECT SUM(value) FROM ev_data
    WHERE parameter = 'EV stock' AND category = 'Historical' AND year = 2025
      AND region_country = 'World' AND powertrain = 'EV')                                AS world_only_correct;

-- QC3. Data note: BEV+PHEV+FCEV vs the EV total for World stock 2025
SELECT
  (SELECT SUM(value) FROM ev_data WHERE parameter = 'EV stock' AND category = 'Historical'
     AND year = 2025 AND region_country = 'World' AND powertrain = 'EV')                 AS ev_total,
  (SELECT SUM(value) FROM ev_data WHERE parameter = 'EV stock' AND category = 'Historical'
     AND year = 2025 AND region_country = 'World'
     AND powertrain IN ('BEV','PHEV','FCEV'))                                            AS sum_of_parts;
