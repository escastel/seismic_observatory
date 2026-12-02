# Throwaway image for the spec 018 plan experiments (not part of the repository).
FROM python:3.11.10-slim-bookworm
RUN pip install --no-cache-dir --only-binary=:all: duckdb pgserver "psycopg[binary]" sqlglot pandas pyarrow plotly streamlit
WORKDIR /exp
