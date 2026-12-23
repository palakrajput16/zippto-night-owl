import streamlit as st, pandas as pd, plotly.express as px
st.set_page_config(page_title='Zippto Night Owl',layout='wide')
@st.cache_data
def load():
    o=pd.read_parquet('data/orders.parquet'); sn=pd.read_parquet('data/store_nights.parquet')
    start=pd.Timestamp('2026-08-03')
    o['week']=(o.ts_ist-start).dt.days//7+1; sn['week']=(pd.to_datetime(sn.d)-start).dt.days//7+1
    cost=sn.groupby(['store_id','week']).cost.sum()
    night=o.since_launch&(o.period=='night')
    n=o[night].groupby(['store_id','week']).size()
    alloc=(cost/n).rename('alloc')
    o=o.join(alloc,on=['store_id','week']); o['alloc']=o.alloc.where(night,0).fillna(0)
    o['cm']=o.net_rev-o.rider_cost-o.packaging-o.alloc
    o['band']=pd.cut(o.hr,[-1,3,11,17,21,23],labels=['00-04','04-12','12-18','18-22','22-24']).astype(str)
    o['on_time']=(o.delivered_minutes<=o.promised_minutes).astype(float); o['date']=o.ts_ist.dt.date
    return o
o=load()
st.title('Zippto Night Owl: are late-night orders making money?')
for col,label in [('city','City'),('band','Hour band (IST)'),('week','Week (9 = night launch)'),('grp','Experiment group')]:
    pick=st.sidebar.multiselect(label,sorted(o[col].dropna().unique()))
    if pick: o=o[o[col].isin(pick)]
if o.empty: st.warning('No orders match these filters.'); st.stop()
k=st.columns(6)
k[0].metric('Orders',f'{len(o):,}'); k[1].metric('GMV',f'₹{o.gmv.sum()/1e7:.2f} Cr'); k[2].metric('AOV',f'₹{o.gmv.mean():.0f}')
k[3].metric('Margin / order',f'₹{o.cm.mean():.1f}'); k[4].metric('Repeat rate',f'{(o.customer_id.value_counts()>=2).mean():.1%}'); k[5].metric('On time',f'{o.on_time.mean():.1%}')
def agg(by):
    g=o.groupby(by).agg(orders=('order_id','size'),GMV=('gmv','sum'),AOV=('gmv','mean'),margin_per_order=('cm','mean'),on_time=('on_time','mean'),customers=('customer_id','nunique'))
    r=o.groupby([by,'customer_id']).size().ge(2).groupby(level=0).mean()
    return g.assign(repeat_rate=r).reset_index()
t1,t2,t3,t4=st.tabs(['Trends','Drill-down','Experiment','Forecast'])
with t1:
    m=st.selectbox('Metric',['orders','GMV','AOV','margin_per_order','repeat_rate','on_time'],index=3)
    st.plotly_chart(px.line(agg('week'),x='week',y=m,markers=True),width='stretch')
    st.plotly_chart(px.bar(agg('band'),x='band',y=m),width='stretch')
with t2:
    st.caption('Pick a city, then a store, to go deeper. Night store cost is spread over that store-week’s night orders.')
    city=st.selectbox('City',['All']+sorted(o.city.unique()))
    if city=='All': st.dataframe(agg('city'),hide_index=True)
    else:
        o=o[o.city==city]; store=st.selectbox('Store',['All']+sorted(o.store_id.unique()))
        if store=='All': st.dataframe(agg('store_id'),hide_index=True)
        else:
            o=o[o.store_id==store]; st.dataframe(agg('date'),hide_index=True)
with t3:
    st.caption('Full post-launch sample; sidebar filters do not apply.')
    st.dataframe(pd.read_csv('data/effect.csv'),hide_index=True)
    w=pd.read_csv('data/weekly.csv')
    st.plotly_chart(px.line(w,x='week',y=['lift_pct','low','high'],title='Weekly lift in night orders per user, % (95% CI)'),width='stretch')
with t4:
    st.plotly_chart(px.line(pd.read_csv('data/forecast.csv'),x='date',y=['actual','forecast'],title='Night orders per day, next 4 weeks (all cities)'),width='stretch')
