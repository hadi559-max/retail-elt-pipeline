FROM python:3.12-slim
WORKDIR /opt/brightvale
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . "dbt-postgres>=1.8,<2"
COPY dbt ./dbt
ENV PYTHONUNBUFFERED=1
