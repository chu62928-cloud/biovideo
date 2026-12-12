FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY web_demo.py web_queue.py web_artifacts.py web_demo.html ./
COPY docs/assets/osmosis.gif ./docs/assets/
USER 10001:10001
EXPOSE 8765
HEALTHCHECK --interval=20s --timeout=3s --start-period=5s --retries=3 CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8765/config', timeout=2).read()"]
CMD ["python", "web_demo.py", "8765", "--host", "0.0.0.0"]
