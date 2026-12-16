FROM python:3.9-slim

WORKDIR /app

COPY relative/path.py .
COPY tests/test_app.py .

RUN pip install Flask

CMD ["python", "relative/path.py"]