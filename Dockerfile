FROM python:3.11-slim
WORKDIR /app
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && python -m playwright install --with-deps chromium
RUN useradd -m -u 1000 user && mkdir -p /app && chown -R user /app
USER user
ENV HOME=/home/user HF_HOME=/home/user/.cache/huggingface U2NET_HOME=/home/user/.u2net PYTHONUNBUFFERED=1
COPY --chown=user . .
EXPOSE 7860
CMD ["python", "app.py"]
