import pandas as pd, numpy as np, json
from scipy import stats
o=pd.read_parquet('data/orders.parquet'); sn=pd.read_parquet('data/store_nights.parquet')
a=pd.read_csv('data/raw/experiment_assignment.csv').query("customer_id!='C_TEST_QA'").set_index('customer_id')
a=a.join(pd.read_csv('data/raw/customers.csv').set_index('customer_id'))
post=o[o.since_launch].assign(cm=lambda d:d.net_rev-d.rider_cost-d.packaging); night=post[post.period=='night']; pre=o[~o.since_launch]
u=a.copy()
u['pre_orders']=pre.groupby('customer_id').size(); u['pre_gmv']=pre.groupby('customer_id').gmv.sum()
u['night_orders']=night.groupby('customer_id').size(); u['night_cm']=night.groupby('customer_id').cm.sum()
u['total_cm']=post.groupby('customer_id').cm.sum(); u['day_orders']=post[post.period=='day'].groupby('customer_id').size()
u['aov']=night.groupby('customer_id').gmv.mean()
for c in ['pre_orders','pre_gmv','night_orders','night_cm','total_cm','day_orders']: u[c]=u[c].fillna(0)
u['converted']=(u.night_orders>0).astype(float)
f,c=u[u.experiment_group=='free_delivery'],u[u.experiment_group=='control']
def diff(m,x=f,y=c):
    x,y=x[m].dropna(),y[m].dropna(); d=x.mean()-y.mean(); se=np.sqrt(x.var()/len(x)+y.var()/len(y))
    return dict(metric=m,free=x.mean(),control=y.mean(),diff=d,ci_low=d-1.96*se,ci_high=d+1.96*se,p=stats.ttest_ind(x,y,equal_var=False).pvalue)
effect=pd.DataFrame([diff(m) for m in ['converted','night_orders','aov','night_cm','total_cm','day_orders']])
balance=pd.DataFrame([diff(m) for m in ['pre_orders','pre_gmv']])
srm=stats.chisquare([len(f),len(c)]).pvalue
city_p=stats.chi2_contingency(pd.crosstab(u.experiment_group,u.city))[1]
signup_p=stats.mannwhitneyu(pd.to_datetime(f.signup_date).astype('int64'),pd.to_datetime(c.signup_date).astype('int64')).pvalue
weekly=[]
night=night.assign(week=(night.ts_ist-pd.Timestamp('2026-09-28')).dt.days//7+1)
for w,g in night.groupby('week'):
    n=g.groupby('customer_id').size()
    r=diff('n',f.assign(n=n.reindex(f.index).fillna(0)),c.assign(n=n.reindex(c.index).fillna(0)))
    weekly.append(dict(week=w,lift_pct=100*r['diff']/r['control'],low=100*r['ci_low']/r['control'],high=100*r['ci_high']/r['control']))
weekly=pd.DataFrame(weekly)
# economics by city and hour band
band=lambda h:pd.cut(h,[-1,3,11,17,21,23],labels=['00-04','04-12','12-18','18-22','22-24'])
e=post.assign(band=band(post.hr)).groupby(['city','band'],observed=True).agg(orders=('cm','size'),net_rev=('net_rev','sum'),rider=('rider_cost','sum'),packaging=('packaging','sum'),cm=('cm','sum')).reset_index()
e['store_cost']=np.where(e.band=='00-04',e.city.map(sn.groupby('city').cost.sum()),0)
e['cm_per_order']=(e.cm-e.store_cost)/e.orders
# 4-week forecast: recent level x weekday factor
d=night.set_index('ts_ist').resample('D').size()
def fc(s,h):
    last=s[-28:]; wd=last.groupby(last.index.dayofweek).mean()/last.mean()
    idx=pd.date_range(s.index[-1]+pd.Timedelta(days=1),periods=h)
    return pd.Series(s[-14:].mean()*wd.reindex(idx.dayofweek).values,index=idx)
mape=float((abs(fc(d[:-14],14)-d[-14:])/d[-14:]).mean()*100)
forecast=fc(d,28)
pd.concat([d.rename('actual'),forecast.rename('forecast')],axis=1).rename_axis('date').to_csv('data/forecast.csv')
for n,t in dict(effect=effect,balance=balance,weekly=weekly,economics=e).items(): t.to_csv(f'data/{n}.csv',index=False)
rf=post.groupby('period').refund.sum(); n_n=len(night); store=sn.cost.sum(); nm=night.cm.sum()
extra=dict(srm_p=srm,city_p=city_p,signup_p=signup_p,n_free=len(f),n_control=len(c),forecast_mape=mape,forecast_total=float(forecast.sum()),
 last28=float(d[-28:].sum()),night_orders=n_n,store_cost=store,night_loss=float(nm-store),night_cm_before_store=float(nm/n_n),
 night_cm_after_refunds=float((nm-store-0.22*rf['night'])/n_n),
 breakeven_orders_per_store_night=float(2300/(nm/n_n)),actual_orders_per_store_night=float(n_n/len(sn)))
json.dump(extra,open('data/extra.json','w'),indent=1,default=float)
for t in (effect,balance,weekly): print(t.round(4).to_string())
print(extra); print(e.round(1).to_string())
