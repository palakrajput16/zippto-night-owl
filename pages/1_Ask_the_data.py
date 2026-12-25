import streamlit as st, pandas as pd, duckdb
from google import genai
st.title('Ask the data')
q=st.text_input('Question', placeholder='Night orders by city since launch', max_chars=300)
if q:
    try:
        key=st.secrets['GEMINI_API_KEY']
        prompt=f"""Write one DuckDB SELECT query answering the question. Return only SQL.
Table orders(order_id, customer_id, store_id, city, ts_ist TIMESTAMP, gmv, discount, delivery_fee, promised_minutes, delivered_minutes,
hr, period ('night' = 00:00-04:00 IST, else 'day'), since_launch BOOLEAN, refund, net_rev, rider_cost, packaging, grp ('free_delivery' or 'control')).
Cities: Bengaluru, Mumbai, Gurugram, Hyderabad. Delivered orders only. Margin before night store cost = net_rev - rider_cost - packaging.
Question: {q}"""
        client=genai.Client(api_key=key)
        r=client.models.generate_content(model=st.secrets.get('GEMINI_MODEL','gemini-3.8-flash'),contents=prompt)
        sql=r.text.strip().strip('`').removeprefix('sql').strip().rstrip(';')
        st.code(sql,language='sql')
        if not sql.lower().startswith(('select','with')) or ';' in sql: st.error('Only a single SELECT is allowed.'); st.stop()
        con=duckdb.connect(); con.register('orders',pd.read_parquet('data/orders.parquet'))
        con.execute('SET enable_external_access=false')
        st.dataframe(con.execute(sql).df().head(500),hide_index=True)
    except KeyError: st.error('GEMINI_API_KEY is not set in secrets.')
    except Exception as e: st.error(f'Could not answer that: {type(e).__name__}. Try rephrasing, or wait a minute if the free limit was hit.')
