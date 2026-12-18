FROM python:3.12-alpine

ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py .

USER nobody
EXPOSE 8080

CMD ["python", "app.py"]
