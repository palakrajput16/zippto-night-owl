import duckdb, re, json
con=duckdb.connect()
con.execute(open('sql/01_clean.sql').read())
ans=[]
for block in re.split(r'(?m)^-- (?=Q\d)',open('sql/02_questions.sql').read())[1:]:
    q,sql=block.split('\n',1)
    df=con.execute(sql).df()
    ans.append({'q':q,'answer':df.to_dict('records'),'sql':sql.strip()})
    print(q,df.to_dict('records'))
json.dump(ans,open('data/answers.json','w'),indent=1)
con.execute("COPY orders TO 'data/orders.parquet' (COMPRESSION zstd)")
con.execute("COPY store_nights TO 'data/store_nights.parquet'")
