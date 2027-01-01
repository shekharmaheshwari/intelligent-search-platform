# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir uv

# Dart Sass for Site Builder SCSS (services/infra/custom_css/scss.py): pinned and
# checksum-verified; run only with no load paths, in an empty directory, under limits.
ARG SASS_VERSION=2.2.0
ARG TARGETARCH
ENV ISP_SASS_BIN=/opt/dart-sass/sass
RUN set -eu; \
    case "${TARGETARCH:-amd64}" in \
      amd64) arch=x64;   sum=6e9b1ab103672d78b90bcd5e3bf7cf3c30ba8cc934764a6d0d50d4fc446432d3 ;; \
      arm64) arch=arm64; sum=581039e6399c864c95e94c13e479a8e671efd9e4b8d1f8cf5847dc0551e1db95 ;; \
      *) echo "no Dart Sass build for ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    url="https://github.com/sass/dart-sass/releases/download/${SASS_VERSION}/dart-sass-${SASS_VERSION}-linux-${arch}.tar.gz"; \
    python -c "import hashlib,sys,urllib.request; d=urllib.request.urlopen(sys.argv[1], timeout=60).read(); assert hashlib.sha256(d).hexdigest()==sys.argv[2], 'Dart Sass checksum mismatch'; open('/tmp/sass.tgz','wb').write(d)" "$url" "$sum"; \
    tar -xzf /tmp/sass.tgz -C /opt; rm /tmp/sass.tgz; \
    /opt/dart-sass/sass --version

# The payments library (checkout-adapters) lives in ../payments, outside this build context.
# It comes in as the named build context "payments" (docker compose and the publish workflow
# pass it); pyproject.toml's [tool.uv.sources] points to it at ../payments, i.e. /payments.
# Plain builds: docker build --build-context payments=./payments ./backend
COPY --from=payments pyproject.toml README.md /payments/
COPY --from=payments src/ /payments/src/

COPY pyproject.toml .
COPY src/ src/
COPY extensions/ extensions/

RUN uv pip install --system --no-cache -e .

# Exact release tag, set by the publish workflow; empty for source builds.
ARG ISP_RELEASE=""
ENV ISP_RELEASE=${ISP_RELEASE}
ENV PYTHONUNBUFFERED=1
CMD ["uvicorn", "isp.main:app", "--host", "0.0.0.0", "--port", "8001"]
