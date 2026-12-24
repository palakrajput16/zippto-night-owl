import json, duckdb, pandas as pd
from reportlab.platypus import *
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
A=json.load(open('data/answers.json')); x=json.load(open('data/extra.json'))
import os
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
# real Times New Roman on Windows/Mac, metric-identical Liberation Serif on Linux
for d,r,bd in [('C:/Windows/Fonts/','times.ttf','timesbd.ttf'),('/System/Library/Fonts/Supplemental/','Times New Roman.ttf','Times New Roman Bold.ttf'),('/usr/share/fonts/truetype/liberation/','LiberationSerif-Regular.ttf','LiberationSerif-Bold.ttf')]:
    if os.path.exists(d+r):
        pdfmetrics.registerFont(TTFont('TNR',d+r)); pdfmetrics.registerFont(TTFont('TNR-B',d+bd)); break
pdfmetrics.registerFontFamily('TNR',normal='TNR',bold='TNR-B',italic='TNR',boldItalic='TNR-B')
S=getSampleStyleSheet()
for n in ['Title','Heading2','Heading3','BodyText']:
    st=S[n]; st.textColor=colors.black; st.fontName='TNR' if n=='BodyText' else 'TNR-B'
    st.fontSize=12 if n=='BodyText' else 14; st.leading=st.fontSize*1.2; st.spaceBefore=6; st.spaceAfter=4; st.keepWithNext=int(n!='BodyText')
P=lambda t,s='BodyText':Paragraph(t,S[s]); H=lambda t:P(t,'Heading2')
N={'city':'City','band':'Hours','orders':'Orders','net_rev':'Net revenue','rider':'Rider cost','packaging':'Packaging','cm':'Margin before store','store_cost':'Store cost','cm_per_order':'Margin per order',
'pnl_as_run':'Profit/loss as run','pnl_no_waiver':'Profit/loss without waiver','metric':'Metric','free':'Free delivery','control':'Control','diff':'Difference','ci_low':'95% CI low','ci_high':'95% CI high','p':'p value',
'week':'Week','lift_pct':'Lift %','low':'95% CI low','high':'95% CI high','grp':'Group','day_orders_before':'Day orders per user before launch','day_orders_after':'Day orders per user after launch'}
M={'pre_orders':'Orders before launch','pre_gmv':'GMV before launch','converted':'Conversion','night_orders':'Night orders','aov':'Night AOV','night_cm':'Night margin','total_cm':'Total margin','day_orders':'Day orders'}
def fmt(k,v):
    if isinstance(v,str): return M.get(v,v)
    if k=='p': return '<0.001' if v<0.001 else f'{v:.3f}'
    if k in ('orders','week','net_rev','rider','packaging','cm','store_cost','pnl_as_run','pnl_no_waiver'): return f'{v:,.0f}'
    return f'{v:,.3f}' if abs(v)<10 else f'{v:,.2f}'
def T(rows,w=None):
    t=Table([[P(f'<b>{c}</b>' if i==0 else str(c)) for c in r] for i,r in enumerate(rows)],colWidths=w or [482/len(rows[0])]*len(rows[0]),repeatRows=1)
    t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.5,colors.black),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),3),('RIGHTPADDING',(0,0),(-1,-1),3)])); return t
def D(df,w=None): return T([[N.get(k,k) for k in df.columns]]+[[fmt(k,v) for k,v in r.items()] for r in df.to_dict('records')],w)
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
P(f"<b>Decision:</b> Night orders are losing money. End free night delivery now. Do not expand nights. Keep nights in Bengaluru and Mumbai for 8 more weeks. In Hyderabad and Gurugram, cut night stores for the same period and close nights if they stay below break-even."),
H('Evidence'),
P(f"1. Nights lose money. Contribution is Rs {A[5]['answer'][1]['cm_per_order']} per night order against Rs {A[5]['answer'][0]['cm_per_order']} by day, a loss of Rs {-x['night_loss']/1e5:.1f} lakh in 8 weeks."),
P(f"2. The problem is store cost. Before it, a night order earns Rs {x['night_cm_before_store']:.1f}. A store needs {x['breakeven_orders_per_store_night']:.0f} orders a night to cover Rs 2,300 and gets {x['actual_orders_per_store_night']:.0f}."),
P(f"3. Free delivery does not pay. Night orders rose 14.9% over 8 weeks, but the weekly lift fell from {w.lift_pct.iloc[0]:.0f}% to about zero in week 8. Conversion did not move. Margin per assigned user fell Rs {-eff.loc['total_cm','diff']:.2f} (95% CI Rs {-eff.loc['total_cm','ci_high']:.2f} to {-eff.loc['total_cm','ci_low']:.2f})."),
H('City view, 8 weeks (Rs)'),D(city),
P('The last column scales the control group to all users. Without the waiver Bengaluru turns positive and Mumbai is near break-even.'),
H('Risks'),
P(f"Only 8 weeks of data, so habit may take longer to show. {A[7]['answer'][0]['night_repeat_pct']}% of night customers reordered at night, but the experiment found no significant change in day orders. Fewer stores means longer trips, which can hurt on-time %. Store cost is a flat assumption. Counting lost margin on refunds, the night figure is Rs {x['night_cm_after_refunds']:.1f} per order."),
PageBreak(),H('Data quality'),
T([['Issue','Rows affected','Fix'],['City spellings and trailing spaces',q("SELECT count(*) FROM raw WHERE city NOT IN ('Mumbai','Bengaluru','Gurugram','Hyderabad')"),'Trim and map to 4 cities'],
['legacy_pos timestamps in UTC',A[10]['answer'][0]['utc_rows'],'Add 5h30m'],['Same order logged twice',A[9]['answer'][0]['duplicate_rows_removed'],'Keep one row per order_id and status, preferring app'],
['Test orders',q('SELECT (SELECT count(*) FROM dedup)-(SELECT count(*) FROM notest)'),'Removed'],['Refunds as negative rows',q('SELECT count(*) FROM refunds'),'Netted against the original order, so they follow its night or day'],
['Cancelled orders',q("SELECT count(*) FROM notest WHERE status='CANCELLED'"),'Excluded']],[170,80,200]),
P(f"Rows: {q('SELECT count(*) FROM raw'):,} raw, {q('SELECT count(*) FROM dedup'):,} after de-duplication, {q('SELECT count(*) FROM notest'):,} without tests, {q('SELECT count(*) FROM orders'):,} delivered."),
PageBreak(),H('Unit economics by city and hour band (Rs)'),P('Contribution = 22% x (GMV - discount) + delivery fee - rider - Rs 7 packaging - night store cost. Refunds are not deducted, following cost_sheet.json. Night orders (00-04) are not margin-positive once store cost is included.'),D(e,[64,42,44,58,50,62,55,55,52]),
H('Experiment'),P(f"{x['n_free']:,} free-delivery and {x['n_control']:,} control users. Sample ratio p={x['srm_p']:.2f}, city p={x['city_p']:.2f}, pre-launch orders and GMV balanced (below). Signup date differs (p={x['signup_p']:.3f}), a caveat, although pre-launch behaviour matches."),
D(pd.read_csv('data/balance.csv')),Spacer(1,8),D(pd.read_csv('data/effect.csv')),P('Welch tests, 95% intervals. Night AOV covers only night buyers, a self-selected group. Total margin excludes store cost, which does not differ by group. Several metrics were tested.'),
H('Novelty check'),D(w),
KeepTogether([H('Bonus: day orders'),D(day),P('Descriptive only: night users were heavier buyers to begin with. The causal test is the day orders row in the experiment table.')]),
H('Bonus: 4-week night forecast'),P(f"About {x['forecast_total']:,.0f} night orders in the next 28 days (last 28: {x['last28']:,.0f}). Method: last 14 days' daily mean with weekday factors. Error on a 14-day holdout: {x['forecast_mape']:.1f}%. It assumes no change in pricing or stores."),
H('AI judgment'),P('An AI assistant (Claude) wrote the cleaning SQL, analysis, dashboard and this report. Checks: row counts at each step, every duplicate pair compared field by field, refunds matched to an original order, and the main answers recalculated separately in pandas from the raw file, with matching results. Where it was wrong: the first cleaning pass missed city names with trailing spaces, which split Bengaluru and Hyderabad in two and put Hyderabad at Rs -69.62 per night order instead of Rs -52.14. It showed up in the city ranking.'),
PageBreak(),H('The 12 questions')]
Q=['Delivered orders after cleaning (16 weeks)','Net GMV by city since launch','Night share of orders since launch','Average order value, night and day','On-time rate, night and day','Contribution margin per order, night and day','City with the most negative margin per night order','Night repeat rate','Refund rate, night and day','Duplicate order rows removed','Raw rows with UTC timestamps','Night orders per assigned user and lift']
for a in A:
    q_no=int(a['q'][1:]); rows=a['answer']; cols=list(rows[0])
    L={'delivered_orders':'Delivered orders','city':'City','net_gmv':'Net GMV (Rs)','night_share_pct':'Night share (%)','period':'Period','aov':'AOV (Rs)','on_time_pct':'On time (%)','cm_per_order':'Margin per order (Rs)','night_cm_per_order':'Night margin per order (Rs)','night_repeat_pct':'Night repeat rate (%)','refund_rate_pct':'Refund rate (%)','duplicate_rows_removed':'Duplicate rows removed','utc_rows':'Raw UTC rows','grp':'Group','night_orders_per_user':'Night orders per user','lift_pct':'Lift (%)'}
    cell=lambda v:v if isinstance(v,str) else (f'{v:,.0f}' if v==int(v) and abs(v)>=100 else f'{v:,}')
    code='<br/>'.join(l.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;') for l in a['sql'].splitlines())
    s+=[KeepTogether([P(f'Question {q_no}. {Q[q_no-1]}','Heading3'),T([[L.get(k,k) for k in cols]]+[[cell(r[k]) for k in cols] for r in rows]),P('Query:'),P(code)])]
SimpleDocTemplate('report.pdf',leftMargin=56,rightMargin=56,topMargin=50,bottomMargin=50,title='Zippto Night Owl report').build(s)
print(city,day)
