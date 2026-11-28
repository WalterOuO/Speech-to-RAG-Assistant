FROM python:3.11-slim

# ffmpeg：smoke test 產生測試音檔、評估用 ffprobe 量音檔長度
RUN apt-get update && apt-get install -y \
    ffmpeg \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 複製依賴清單並安裝
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# CTranslate2 (faster-whisper) loads the CUDA 12 cuBLAS / cuDNN 9 libraries from the pip wheels
ENV LD_LIBRARY_PATH=/usr/local/lib/python3.11/site-packages/nvidia/cublas/lib:/usr/local/lib/python3.11/site-packages/nvidia/cudnn/lib

# 複製專案內的所有程式碼與檔案
COPY . .

# 啟動 FastAPI (這個指令會在 docker-compose 中被覆寫或設定)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002"]