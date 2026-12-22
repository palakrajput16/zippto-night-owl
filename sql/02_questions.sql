-- Q1
SELECT count(*) AS delivered_orders FROM orders;
-- Q2
SELECT city, round(sum(gmv-refund)) AS net_gmv FROM orders WHERE since_launch GROUP BY 1 ORDER BY 2 DESC;
-- Q3
SELECT round(100*avg((period='night')::INT),2) AS night_share_pct FROM orders WHERE since_launch;
-- Q4
SELECT period, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1;
-- Q5
SELECT period, round(100*avg((delivered_minutes<=promised_minutes)::INT),2) AS on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1;
-- Q6
SELECT period, round((sum(net_rev-rider_cost-packaging) - CASE WHEN period='night' THEN (SELECT sum(cost) FROM store_nights) ELSE 0 END)/count(*),2) AS cm_per_order FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1;
-- Q7
WITH o AS (SELECT city,count(*) n,sum(net_rev-rider_cost-packaging) m FROM orders WHERE since_launch AND period='night' GROUP BY 1),
s AS (SELECT city,sum(cost) c FROM store_nights GROUP BY 1)
SELECT city, round((m-c)/n,2) AS night_cm_per_order FROM o JOIN s USING(city) ORDER BY 2;
-- Q8
SELECT round(100*avg((n>=2)::INT),2) AS night_repeat_pct FROM (SELECT customer_id,count(*) n FROM orders WHERE since_launch AND period='night' GROUP BY 1);
-- Q9
SELECT period, round(100*sum(refund)/sum(gmv),3) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1;
-- Q10
SELECT (SELECT count(*) FROM std)-(SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- Q11
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12
WITH u AS (SELECT experiment_group grp,count(*) users FROM 'data/raw/experiment_assignment.csv' WHERE customer_id<>'C_TEST_QA' GROUP BY 1),
o AS (SELECT grp,count(*) n FROM orders WHERE since_launch AND period='night' GROUP BY 1),
r AS (SELECT grp, n*1.0/users AS per_user FROM u JOIN o USING(grp))
SELECT grp, round(per_user,4) AS night_orders_per_user, round(100*(per_user/(SELECT per_user FROM r WHERE grp='control')-1),2) AS lift_pct FROM r ORDER BY 1;
