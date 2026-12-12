# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml .
COPY src/ src/
COPY extensions/ extensions/

RUN uv pip install --system --no-cache -e .

# Exact release tag, set by the publish workflow; empty for source builds.
ARG ISP_RELEASE=""
ENV ISP_RELEASE=${ISP_RELEASE}
ENV PYTHONUNBUFFERED=1
CMD ["uvicorn", "isp.main:app", "--host", "0.0.0.0", "--port", "8001"]
