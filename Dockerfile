# syntax=docker/dockerfile:1.7

FROM ubuntu:26.04 AS build
ARG BLOOD_VERSION=0.0.30
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl clang lld llvm python3 python3-pil ffmpeg \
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
    && python3 tools/gen_art.py \
    && python3 tools/gen_audio.py \
    && blood build --target wasm32-unknown-unknown --emit cdylib -o web/td.wasm

FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      nginx curl brotli libnginx-mod-http-brotli-filter libnginx-mod-http-brotli-static \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /etc/nginx/sites-enabled/default
COPY nginx.conf /etc/nginx/nginx.conf
COPY --from=build /src/web /usr/share/nginx/html
RUN find /usr/share/nginx/html -type f \( -name '*.wasm' -o -name '*.js' -o -name '*.css' -o -name '*.webmanifest' -o -name '*.ogg' \) \
      -exec gzip -k -9 {} \; \
    && find /usr/share/nginx/html -type f \( -name '*.wasm' -o -name '*.js' -o -name '*.css' -o -name '*.webmanifest' \) \
      -exec sh -c 'command -v brotli >/dev/null && brotli -kf "$1" || true' _ {} \;
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s CMD curl -fsS http://127.0.0.1/healthz || exit 1
CMD ["nginx", "-g", "daemon off;"]
