FROM node:22-bookworm-slim AS web
WORKDIR /build/web
ENV NEXT_TELEMETRY_DISABLED=1 STUDIO_API_PORT=8772
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/next.config.mjs web/postcss.config.mjs web/tsconfig.json ./
COPY web/public/ public/
COPY web/src/ src/
RUN npm run build && npm prune --omit=dev --no-audit --no-fund && rm -rf .next/cache

FROM python:3.12-slim-trixie AS downloads
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

FROM downloads AS llama
ARG TARGETARCH
RUN set -eu; \
    case "$TARGETARCH" in \
      amd64) flavor=x64; sha=2faec1da6d0d70fe70b92ee3dbc39b3072f523f3635bbd6060492444d1d94e65 ;; \
      arm64) flavor=arm64; sha=ccb94511823c2820b210f6d6f3e497e794edaafc68e4455b6e211ff92f54bd26 ;; \
      *) exit 1 ;; \
    esac; \
    curl --proto '=https' -fsSL --retry 3 -o /tmp/llama.tgz "https://github.com/ggml-org/llama.cpp/releases/download/b12758/llama-b12758-bin-ubuntu-${flavor}.tar.gz"; \
    printf '%s  %s\n' "$sha" /tmp/llama.tgz | sha256sum -c -; \
    tar -C /tmp -xzf /tmp/llama.tgz; \
    mkdir /llama; \
    cp -a /tmp/llama-b12758/llama-server /tmp/llama-b12758/*.so* /tmp/llama-b12758/LICENSE /llama/; \
    rm -rf /tmp/llama-b12758 /tmp/llama.tgz

FROM downloads AS model
RUN mkdir /models \
    && curl --proto '=https' -fsSL --retry 3 -o /models/qwen2.5-1.5b-instruct-q4_k_m.gguf \
      https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf \
    && printf '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e  /models/qwen2.5-1.5b-instruct-q4_k_m.gguf\n' | sha256sum -c -

FROM python:3.12-slim-trixie
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    LD_LIBRARY_PATH=/opt/llama \
    SIRIUS_LLAMA_SERVER=/opt/llama/llama-server \
    SIRIUS_GGUF=/models/qwen2.5-1.5b-instruct-q4_k_m.gguf \
    SIRIUS_CATALOG=/app/sirius/data/catalog.sqlite3 \
    SIRIUS_BENCHMARK=/app/sirius/data/benchmark.json
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libcurl4t64 libgomp1 libnuma1 libssl3t64 libstdc++6 tini \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir numpy==2.3.5 pypdf==7.2.0 waitress==3.0.2
COPY --from=llama /llama/ /opt/llama/
COPY --from=web /usr/local/bin/node /usr/local/bin/node
RUN set -eu; \
    dependencies=$(ldd /opt/llama/llama-server /opt/llama/*.so*); \
    printf '%s\n' "$dependencies"; \
    if printf '%s\n' "$dependencies" | grep -q 'not found'; then exit 1; fi; \
    /opt/llama/llama-server --version; \
    node --version; python --version
COPY --from=model /models/ /models/
COPY --from=web /build/web/.next/ web/.next/
COPY --from=web /build/web/node_modules/ web/node_modules/
COPY --from=web /build/web/public/ web/public/
COPY --from=web /build/web/package.json /build/web/next.config.mjs web/
COPY backend/ backend/
COPY sirius/*.py sirius/
COPY sirius/benchmark/ sirius/benchmark/
COPY --chmod=0444 sirius/data/catalog.sqlite3 sirius/data/benchmark.json sirius/data/
COPY deploy/start.sh deploy/start.sh
RUN mkdir -p /app/web/.next/cache && chown 65532:65532 /app/web/.next/cache \
    && chmod 0555 /app/sirius/data && chmod 0444 /app/sirius/data/catalog.sqlite3 /app/sirius/data/benchmark.json
USER 65532:65532
RUN python -c "import json,sqlite3,os; db=sqlite3.connect('file:'+os.environ['SIRIUS_CATALOG']+'?mode=ro',uri=True); assert db.execute('select count(*) from product').fetchone()[0]==817; assert len(json.load(open(os.environ['SIRIUS_BENCHMARK']))['metrics'])==18"
ENTRYPOINT ["/usr/bin/tini", "-g", "--", "/bin/bash", "/app/deploy/start.sh"]
