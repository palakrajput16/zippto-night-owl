# Zippto Night Owl
Are late-night orders making or losing money? Answer: losing, after night store cost.

Put the dataset CSVs in `data/raw/` (cost files are already there), then:

    pip install -r requirements.txt duckdb scipy reportlab
    python run.py && python analysis.py && python report.py
    streamlit run app.py

- `sql/01_clean.sql` cleaning, `sql/02_questions.sql` the 12 answers
- `analysis.py` experiment and forecast, `app.py` dashboard, `report.pdf` report and CFO memo
