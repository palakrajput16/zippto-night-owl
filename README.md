# Zippto Night Owl

Are late-night orders (00:00 to 04:00 IST) making or losing money?

**Live dashboard:** https://zippto-night-owl-palakrajput16.streamlit.app  
**Report and CFO memo:** [report.pdf](report.pdf)

## Findings

- Night orders lose Rs 21.52 each after store cost. Day orders earn Rs 97.17.
- Before store cost a night order earns Rs 48.7. A store needs about 47 orders a night to break even and gets 33.
- Free delivery lifted night orders by 14.9%, but the weekly lift faded to about zero by week 8 and margin per user fell.
- Recommendation: end free night delivery, and cut night stores in Hyderabad and Gurugram.

## Run it

Put `orders.csv`, `customers.csv` and `experiment_assignment.csv` from the dataset into `data/raw/`. Then:

    pip install -r requirements.txt
    python run.py
    python analysis.py
    python report.py
    streamlit run app.py

The "Ask the data" page needs a Gemini API key in `.streamlit/secrets.toml`:

    GEMINI_API_KEY = "your-key"

## Files

| File | What it does |
|---|---|
| `sql/01_clean.sql` | Data cleaning |
| `sql/02_questions.sql` | Queries for the 12 questions |
| `run.py` | Runs the SQL and saves the answers |
| `analysis.py` | Unit economics, experiment readout, forecast |
| `app.py` | Streamlit dashboard |
| `pages/1_Ask_the_data.py` | Plain-English questions, turned into SQL by Gemini |
| `report.py` | Builds `report.pdf` |

## AI use

Built with help from Claude. The "Ask the data" page uses Gemini. Details are in the AI judgment section of the report.