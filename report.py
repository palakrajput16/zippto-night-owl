import json, duckdb, pandas as pd
from reportlab.platypus import *
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
A=json.load(open('data/answers.json')); x=json.load(open('data/extra.json'))
S=getSampleStyleSheet(); P=lambda t,s='BodyText':Paragraph(t,S[s]); H=lambda t:P(t,'Heading2')
def T(rows,w=None):
    t=Table([[P(str(c)) for c in r] for r in rows],colWidths=w,repeatRows=1)
    t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.grey),('BACKGROUND',(0,0),(-1,0),colors.lightgrey),('VALIGN',(0,0),(-1,-1),'TOP')])); return t
def D(df): return T([list(df.columns)]+df.round(3).values.tolist())
c=duckdb.connect(); c.execute(open('sql/01_clean.sql').read()); q=lambda s:c.execute(s).fetchone()[0]
e=pd.read_csv('data/economics.csv'); eff=pd.read_csv('data/effect.csv').set_index('metric')
# city night P&L as run, and if everyone had behaved like the control group (no free delivery)
city=c.execute("""WITH n AS (SELECT city,count(*) orders,sum(net_rev-rider_cost-packaging) m,
 sum(net_rev-rider_cost-packaging) FILTER(grp='control') mc FROM orders WHERE since_launch AND period='night' GROUP BY 1),
 s AS (SELECT city,sum(cost) cost FROM store_nights GROUP BY 1)
 SELECT city,orders,round(m-cost) pnl_as_run,round(mc*(SELECT count(*) FROM 'data/raw/experiment_assignment.csv')*1.0/
 (SELECT count(*) FROM 'data/raw/experiment_assignment.csv' WHERE experiment_group='control')-cost) pnl_no_waiver FROM n JOIN s USING(city) ORDER BY pnl_as_run""").df()
day=c.execute("""WITH u AS (SELECT customer_id, bool_or(since_launch AND period='night') night_user,
 count(*) FILTER(NOT since_launch) pre, count(*) FILTER(since_launch AND period='day') post FROM orders GROUP BY 1)
 SELECT CASE WHEN night_user THEN 'night users' ELSE 'others' END AS grp, avg(pre) day_orders_before, avg(post) day_orders_after FROM u GROUP BY 1 ORDER BY 1""").df()
w=pd.read_csv('data/weekly.csv')
s=[P('CFO memo: late-night delivery','Title'),
P(f"<b>Decision:</b> End free night delivery now. Do not expand nights. Keep nights in Bengaluru and Mumbai for 8 more weeks. In Hyderabad and Gurugram, cut night stores for the same period and close nights if they stay below break-even."),
H('Evidence'),
P(f"1. Nights lose money. Contribution is Rs {A[5]['answer'][1]['cm_per_order']} per night order against Rs {A[5]['answer'][0]['cm_per_order']} by day, a loss of Rs {-x['night_loss']/1e5:.1f} lakh in 8 weeks."),
P(f"2. The problem is store cost. Before it, a night order earns Rs {x['night_cm_before_store']:.1f}. A store needs {x['breakeven_orders_per_store_night']:.0f} orders a night to cover Rs 2,300 and gets {x['actual_orders_per_store_night']:.0f}."),
P(f"3. Free delivery does not pay. Night orders rose 14.9% over 8 weeks, but the weekly lift fell from {w.lift_pct.iloc[0]:.0f}% to about zero in week 8. Conversion did not move. Margin per assigned user fell Rs {-eff.loc['total_cm','diff']:.2f} (95% CI Rs {-eff.loc['total_cm','ci_high']:.2f} to {-eff.loc['total_cm','ci_low']:.2f})."),
H('City view, 8 weeks (Rs)'),D(city),
P('pnl_no_waiver scales the control group to all users. Without the waiver Bengaluru turns positive and Mumbai is near break-even.'),
H('Risks'),
P(f"Only 8 weeks of data, so habit may take longer to show. {A[7]['answer'][0]['night_repeat_pct']}% of night customers reordered at night, but the experiment found no significant change in day orders. Fewer stores means longer trips, which can hurt on-time %. Store cost is a flat assumption. Counting lost margin on refunds, the night figure is Rs {x['night_cm_after_refunds']:.1f} per order."),
PageBreak(),H('Data quality'),
T([['Issue','Rows affected','Fix'],['City spellings and trailing spaces',q("SELECT count(*) FROM raw WHERE city NOT IN ('Mumbai','Bengaluru','Gurugram','Hyderabad')"),'Trim and map to 4 cities'],
['legacy_pos timestamps in UTC',A[10]['answer'][0]['utc_rows'],'Add 5h30m'],['Same order logged twice',A[9]['answer'][0]['duplicate_rows_removed'],'Keep one row per order_id and status, preferring app'],
['Test orders',q('SELECT (SELECT count(*) FROM dedup)-(SELECT count(*) FROM notest)'),'Removed'],['Refunds as negative rows',q('SELECT count(*) FROM refunds'),'Netted against the original order, so they follow its night or day'],
['Cancelled orders',q("SELECT count(*) FROM notest WHERE status='CANCELLED'"),'Excluded']],[170,80,200]),
P(f"Rows: {q('SELECT count(*) FROM raw'):,} raw, {q('SELECT count(*) FROM dedup'):,} after de-duplication, {q('SELECT count(*) FROM notest'):,} without tests, {q('SELECT count(*) FROM orders'):,} delivered."),
H('Unit economics by city and hour band (Rs)'),P('Contribution = 22% x (GMV - discount) + delivery fee - rider - Rs 7 packaging - night store cost. Refunds are not deducted, following cost_sheet.json.'),D(e),
H('Experiment'),P(f"{x['n_free']:,} free-delivery and {x['n_control']:,} control users. Sample ratio p={x['srm_p']:.2f}, city p={x['city_p']:.2f}, pre-launch orders and GMV balanced (below). Signup date differs (p={x['signup_p']:.3f}), a caveat, although pre-launch behaviour matches."),
D(pd.read_csv('data/balance.csv')),Spacer(1,8),D(pd.read_csv('data/effect.csv')),P('Welch tests, 95% intervals. aov covers only night buyers, a self-selected group. total_cm excludes store cost, which does not differ by group. Several metrics were tested.'),
H('Novelty check'),D(w),
H('Bonus: day orders'),D(day),P('Descriptive only: night users were heavier buyers to begin with. The causal test is day_orders in the experiment table.'),
H('Bonus: 4-week night forecast'),P(f"About {x['forecast_total']:,.0f} night orders in the next 28 days (last 28: {x['last28']:,.0f}). Method: last 14 days' daily mean with weekday factors. Error on a 14-day holdout: {x['forecast_mape']:.1f}%. It assumes no change in pricing or stores."),
H('AI judgment'),P('An AI assistant (Claude) wrote the cleaning SQL, analysis, dashboard and this report. Checks: row counts at each step, every duplicate pair compared field by field, and refunds matched to an original order. Where it was wrong: the first cleaning pass missed city names with trailing spaces, which split Bengaluru and Hyderabad in two and put Hyderabad at Rs -69.62 per night order instead of Rs -52.14. It showed up in the city ranking.'),
PageBreak(),H('The 12 questions')]
for a in A:
    s+=[P(a['q'],'Heading3'),P('; '.join(', '.join(f'{k}: {v:,}' if isinstance(v,(int,float)) else str(v) for k,v in r.items()) for r in a['answer'])),
        Preformatted('\n'.join(__import__('textwrap').fill(l,95) for l in a['sql'].splitlines()),S['Code'],)]
SimpleDocTemplate('report.pdf').build(s)
print(city,day)
