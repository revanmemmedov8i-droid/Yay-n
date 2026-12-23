FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends chromium xvfb pulseaudio ffmpeg ca-certificates fonts-noto-core fonts-noto-color-emoji && rm -rf /var/lib/apt/lists/*
RUN useradd -m yayim
WORKDIR /app
COPY yayim_server.py .
RUN chown yayim /app
USER yayim
ENV HOST=0.0.0.0
CMD ["python3", "-u", "yayim_server.py"]
