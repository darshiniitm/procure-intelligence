FROM python:3.12-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng libgl1 libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --extra pdf
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 HF_HOME=/opt/hf
# Bake Docling's layout/table models into the image so the worker needs no internet for PDFs.
RUN python -c "from docling.utils.model_downloader import download_models; download_models(progress=False, with_code_formula=False, with_picture_classifier=False, with_form_field_classifier=False, with_rapidocr=False)"
COPY alembic.ini ./
COPY core ./core
COPY api ./api
COPY worker ./worker
COPY evals ./evals
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
