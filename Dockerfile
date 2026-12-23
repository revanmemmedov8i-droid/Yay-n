FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY yayim_server.py .
ENV HOST=0.0.0.0
CMD ["python3", "-u", "yayim_server.py"]
