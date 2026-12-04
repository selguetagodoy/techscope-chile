FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
COPY requirements.txt /tmp/mcp-requirements.txt
RUN pip install --no-cache-dir -r /tmp/mcp-requirements.txt && useradd --system --uid 10001 --create-home mcpuser
COPY __init__.py server.py asgi.py /app/regulatory_mcp/
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','8000')+'/health',timeout=3).read()"
CMD ["sh","-c","exec python -m uvicorn regulatory_mcp.asgi:app --host 0.0.0.0 --port \"$PORT\" --workers 1 --limit-concurrency 8 --timeout-keep-alive 5"]
