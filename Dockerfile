FROM python:3.12-slim-bookworm

ENV MECH_CLOUD=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    OPENBLAS_NUM_THREADS=1 \
    OMP_NUM_THREADS=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 libxrender1 libxt6 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -c "import cadquery as cq; assert cq.Workplane('XY').box(1,2,3).val().isValid()"
COPY server.py local_ai.py engineer.py flash_vault.py ./
COPY static/ static/

USER 65532:65532
EXPOSE 8792
CMD ["python", "server.py"]
