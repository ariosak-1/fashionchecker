# The public Space only holds this file. The finder's code is pulled from the
# private GitHub repo at build time, so visitors can't see or copy it.
FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY version.txt /tmp/version.txt
RUN --mount=type=secret,id=GH_READ_TOKEN,mode=0444,required=true \
    git clone --depth 1 "https://x-access-token:$(cat /run/secrets/GH_READ_TOKEN)@github.com/ariosak-1/fashionchecker" /app \
    && rm -rf /app/.git /app/.github /app/space
WORKDIR /app
RUN pip install --no-cache-dir -r requirements.txt && python -m playwright install --with-deps chromium
RUN useradd -m -u 1000 user && chown -R user /app
USER user
ENV HOME=/home/user HF_HOME=/home/user/.cache/huggingface U2NET_HOME=/home/user/.u2net
EXPOSE 7860
CMD ["python", "app.py"]
