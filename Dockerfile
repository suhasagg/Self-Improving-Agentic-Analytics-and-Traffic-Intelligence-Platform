FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --uid 10001 analytics && mkdir /app/data && chown analytics /app/data
COPY agent_analytics ./agent_analytics
USER analytics
ENV ANALYTICS_DB=/app/data/analytics.sqlite
EXPOSE 8080
CMD ["uvicorn","agent_analytics.web:app","--host","0.0.0.0","--port","8080"]
