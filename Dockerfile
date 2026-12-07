FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e .
COPY configs ./configs
# train the champion at build time from the simulated history, so the image starts ready
RUN python -m dde.cli train && chmod -R a+r /app/models
EXPOSE 8080
USER nobody
CMD ["uvicorn", "dde.service.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080"]
