FROM python:3.13-slim
# libgomp1: the OpenMP library that XGBoost and scikit-learn need
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 user
WORKDIR /home/user/app
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=user . .
USER user
ENV OMP_NUM_THREADS=1 PYTHONUNBUFFERED=1
EXPOSE 7860
# the host gives the port in $PORT (7860 otherwise)
CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-7860}"]
