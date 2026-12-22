CREATE TABLE raw AS SELECT * FROM read_csv('data/raw/orders.csv', header=true, types={'created_at':'VARCHAR'});
-- legacy_pos stamps UTC (trailing Z), app stamps IST
CREATE TABLE std AS SELECT * REPLACE (
  CASE WHEN lower(trim(city)) IN ('mumbai','bombay') THEN 'Mumbai'
       WHEN lower(trim(city)) IN ('bengaluru','bangalore','blr') THEN 'Bengaluru'
       WHEN lower(trim(city)) IN ('gurugram','gurgaon') THEN 'Gurugram'
       WHEN lower(trim(city)) IN ('hyderabad','hyd') THEN 'Hyderabad' ELSE trim(city) END AS city),
  CASE WHEN created_at LIKE '%Z' THEN replace(replace(created_at,'T',' '),'Z','')::TIMESTAMP + INTERVAL 330 MINUTE
       ELSE created_at::TIMESTAMP END AS ts_ist
FROM raw;
CREATE TABLE dedup AS SELECT * FROM std QUALIFY row_number() OVER (PARTITION BY order_id,status ORDER BY source_system)=1;
CREATE TABLE notest AS SELECT * FROM dedup WHERE NOT is_test AND customer_id<>'C_TEST_QA';
CREATE TABLE refunds AS SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund FROM notest WHERE status='REFUNDED' GROUP BY 1;
CREATE TABLE rider AS SELECT * FROM 'data/raw/cost_rider_by_hour.csv';
CREATE TABLE orders AS SELECT o.order_id,o.customer_id,o.store_id,o.city,o.ts_ist,o.gmv,o.discount,o.delivery_fee,o.promised_minutes,o.delivered_minutes,
  hour(o.ts_ist) AS hr, CASE WHEN hour(o.ts_ist)<4 THEN 'night' ELSE 'day' END AS period,
  o.ts_ist>=TIMESTAMP '2026-09-28' AS since_launch, coalesce(r.refund,0) AS refund,
  (0.22*(o.gmv-o.discount)+o.delivery_fee)::DOUBLE AS net_rev, c.rider_cost_per_order AS rider_cost, 7.0::DOUBLE AS packaging, e.experiment_group AS grp
FROM notest o LEFT JOIN refunds r USING(order_id) JOIN rider c ON c.hour=hour(o.ts_ist)
LEFT JOIN 'data/raw/experiment_assignment.csv' e USING(customer_id) WHERE o.status='DELIVERED';
-- every night-enabled store pays for every night since launch, orders or not
CREATE TABLE store_nights AS SELECT s.store_id,s.city,d::DATE AS d, 2300.0::DOUBLE AS cost FROM 'data/raw/stores.csv' s,
 range(TIMESTAMP '2026-09-28', (SELECT date_trunc('day',max(ts_ist))+INTERVAL 1 DAY FROM orders), INTERVAL 1 DAY) t(d) WHERE s.night_enabled;
