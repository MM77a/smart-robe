# One image: builds the web app, then serves it and the API from FastAPI on port 8000.
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 HF_HOME=/models/hf TORCH_HOME=/models/torch
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app/backend
COPY backend/requirements*.txt ./
# CPU PyTorch keeps the image small; use a CUDA base image + wheel for GPU try-on.
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements-ml.txt
COPY backend/ ./
COPY demo/ /app/demo/
COPY --from=web /web/dist /app/frontend/dist
ENV SMARTROBE_DATABASE_URL=sqlite:////data/smartrobe.db SMARTROBE_MEDIA_DIR=/data/media
VOLUME ["/data", "/models"]
EXPOSE 8000
CMD ["uvicorn", "smartrobe.main:app", "--host", "0.0.0.0", "--port", "8000"]
