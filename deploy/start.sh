#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
port="${PORT:-3002}"
if [[ ! "$port" =~ ^[1-9][0-9]{0,4}$ ]] || (( port > 65535 || port == 8765 || port == 8772 )); then
    echo "PORT must be a TCP port other than 8765 or 8772." >&2
    exit 1
fi
export SIRIUS_PORT=8765 STUDIO_API_PORT=8772 STUDIO_PUBLIC_READINESS=1
if [[ -z "${STUDIO_PUBLIC_ORIGIN:-}" && -n "${RAILWAY_PUBLIC_DOMAIN:-}" ]]; then
    export STUDIO_PUBLIC_ORIGIN="https://${RAILWAY_PUBLIC_DOMAIN}"
fi

children=()
stop() {
    if (( ${#children[@]} )); then
        kill "${children[@]}" 2>/dev/null || true
        wait "${children[@]}" 2>/dev/null || true
    fi
}
trap stop EXIT
trap 'exit 0' TERM INT

python sirius/serve.py --port "$SIRIUS_PORT" --warm-model &
children+=("$!")
python backend/server.py --port "$STUDIO_API_PORT" --local-sirius &
children+=("$!")
(
    cd web
    exec node node_modules/next/dist/bin/next start --hostname 0.0.0.0 --port "$port"
) &
children+=("$!")

wait -n "${children[@]}" || true
echo "A studio process exited." >&2
exit 1
