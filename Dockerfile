# syntax=docker/dockerfile:1.7

FROM ubuntu:26.04 AS build
ARG BLOOD_VERSION=0.0.30
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl clang lld llvm python3 \
    && rm -rf /var/lib/apt/lists/* \
    && clang --version | grep -E 'clang version (1[6-9]|[2-9][0-9])'
RUN curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version "${BLOOD_VERSION}"
ENV PATH="/root/.blood/bin:${PATH}"
WORKDIR /src
COPY package.blood *.blood ./
COPY tools ./tools
COPY web ./web
RUN blood --version | grep -q "${BLOOD_VERSION}" \
    && python3 tools/check_assets.py \
    && blood test --all-reaching \
    && blood build --target wasm32-unknown-unknown --emit cdylib -o web/td.wasm

FROM node:26-trixie-slim AS node
WORKDIR /app
RUN echo '{"type":"module"}' > package.json
COPY server ./server
COPY web/merge3.js web/progress3.js web/campdefs.js web/roster.js web/deeds3.js ./web/
RUN node --test server/*.test.mjs && rm server/*.test.mjs server/testing.mjs

FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      nginx curl brotli libnginx-mod-http-brotli-filter libnginx-mod-http-brotli-static libatomic1 \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /etc/nginx/sites-enabled/default \
    && groupadd --system --gid 10001 td \
    && useradd --system --uid 10001 --gid td --no-create-home --shell /usr/sbin/nologin td \
    && install -d -m 750 -o td -g td /data
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /app /app
COPY nginx.conf /etc/nginx/nginx.conf
COPY --from=build /src/web /usr/share/nginx/html
RUN find /usr/share/nginx/html -type f \( -name '*.wasm' -o -name '*.js' -o -name '*.css' -o -name '*.webmanifest' -o -name '*.json' -o -name '*.glb' -o -name '*.bin' \) \
      -exec gzip -k -9 {} \; \
    && find /usr/share/nginx/html -type f \( -name '*.wasm' -o -name '*.js' -o -name '*.css' -o -name '*.webmanifest' -o -name '*.json' -o -name '*.glb' -o -name '*.bin' \) \
      -exec sh -c 'command -v brotli >/dev/null && brotli -kf "$1" || true' _ {} \;
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s CMD curl -fsS http://127.0.0.1/healthz || exit 1
CMD ["sh", "/app/server/entrypoint.sh"]
