FROM python:3.12-slim
COPY app.py .
RUN useradd -m calculator
USER calculator
CMD ["python", "app.py"]