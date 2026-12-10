#!/usr/bin/env bash
# DataAnnotator in a container: the same steps as make, with nothing to install but Docker.
#
#   ./run.sh fetch    configs/<collection>.yaml
#   ./run.sh annotate configs/<collection>.yaml    uses the GPU when Docker can reach it
#   ./run.sh serve    configs/<collection>.yaml    then open http://localhost:8000
#   ./run.sh export   configs/<collection>.yaml
#
# The folders the config names are visible in the container at the same paths, so configs work as they are.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IMAGE="dataannotator:$(cat "$HERE/pyproject.toml" "$HERE/uv.lock" | sha1sum | cut -c1-12)"  # new libraries, new image
HF_CACHE="${HF_HOME:-$HOME/.cache/huggingface}"  # model downloads, kept between runs

die() { echo "run.sh: $*" >&2; exit 1; }
usage() { sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }

ensure_image() {
    # Build the image on first use or when the libraries changed.
    docker image inspect "$IMAGE" >/dev/null 2>&1 && return
    echo "run.sh: building $IMAGE (first run, or the libraries changed) ..." >&2
    docker build -t "$IMAGE" "$HERE"
}

existing() {
    # The path if it exists, else its parent (an export folder is created by the run); neither: a warning, no mount.
    if [ -e "$1" ]; then echo "$1"
    elif [ -d "$(dirname "$1")" ]; then dirname "$1"
    else echo "run.sh: $1 does not exist, not visible in the container" >&2
    fi
}

mounts() {
    # -v flags for the config's folder and every absolute folder it names (path, out, cache), at the same paths;
    # the repo is mounted apart.
    local config="$1"
    { dirname "$config"
      grep -oE '^[[:space:]]*(path|out|cache):[[:space:]]*"?/[^[:space:]#"]+' "$config" | sed -E 's/^[[:space:]]*(path|out|cache):[[:space:]]*"?//'
    } | while read -r p; do existing "$p"; done | sort -u | while read -r p; do
        case "$p/" in "$HERE"/*) ;; *) echo "-v $p:$p" ;; esac
    done
}

minio_env() {
    # -e flags passing the MinIO logins (MINIO_*) set in this shell, so a MinIO source works in the container.
    env | grep -oE '^MINIO_[A-Z_]+' | sed 's/^/-e /' || true
}

gpu() {
    # --gpus all when Docker can reach the GPU (needs the NVIDIA container toolkit), else nothing: the CPU is used.
    docker run --rm --gpus all "$IMAGE" true >/dev/null 2>&1 && echo "--gpus all" || true
}

[ $# -eq 2 ] || usage
cmd="$1"; config="$(realpath "$2")"
case "$cmd" in fetch|annotate|serve|export) ;; *) usage ;; esac
[ -f "$config" ] || die "no config at $2"
command -v docker >/dev/null || die "Docker is needed"
docker info >/dev/null 2>&1 || die "Docker is not reachable: is your user in the docker group? (sudo usermod -aG docker \$USER, then log in again)"

[ ! -f "$HERE/.env" ] || { set -a; . "$HERE/.env"; set +a; }  # the MinIO login, as make does
ensure_image
mkdir -p "$HF_CACHE"
tty=(); [ -t 1 ] && tty=(-t)
gpus=""; [ "$cmd" = annotate ] && gpus="$(gpu)"
[ "$cmd" = annotate ] && [ -z "$gpus" ] && echo "run.sh: no GPU reachable from Docker, annotating on the CPU (slow)" >&2

# shellcheck disable=SC2046  # mounts, minio_env and gpus are word lists on purpose
exec docker run --rm --init -i "${tty[@]}" --network host \
    -u "$(id -u):$(id -g)" -e USER="$USER" -e HOME=/tmp \
    -v "$HERE:$HERE" -w "$HERE" \
    -v "$HF_CACHE:/cache/huggingface" \
    $(mounts "$config") $(minio_env) $gpus \
    "$IMAGE" python main.py "$cmd" -c "$config"
