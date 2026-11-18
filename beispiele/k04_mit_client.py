"""Kapitel 4: derselbe Abruf mit dem ApiClient – Backoff übersteht das Rate-Limit."""
import logging

from werkstatt.abruf import ApiClient, logging_einrichten

logging_einrichten(logging.INFO)
with ApiClient("http://127.0.0.1:8000", "schulung-2026") as api:
    alle = list(api.alle_seiten(pro_seite=10))
print(f"{len(alle)} Beiträge abgeholt")
