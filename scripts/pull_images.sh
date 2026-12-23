#!/usr/bin/env bash
# Pulls the images that infra/docker-compose.yml and infra/Dockerfile name, for CI.
#
# They are named at Amazon's public registry, which limits downloads without a login and often
# answers "toomanyrequests" to GitHub's shared runners. Docker Hub holds the same images (same
# digests), so each one is taken from there first, then from Amazon, and tagged with the name that
# Compose expects.
#
# Usage: scripts/pull_images.sh [WORD...]   only images whose name contains one of the words
set -euo pipefail
cd "$(dirname "$0")/.."

hub_name() {
  local name="${1#public.ecr.aws/}"
  case "$name" in
    docker/library/*) echo "docker.io/library/${name#docker/library/}" ;;
    supabase/mailpit:*) echo "docker.io/axllent/mailpit:${name##*:}" ;; # Supabase copies this one.
    *) echo "docker.io/$name" ;;
  esac
}

pull() {
  local image="$1" hub
  hub="$(hub_name "$image")"
  for wait in 10 30 60 0; do
    if docker pull --quiet "$hub"; then
      docker tag "$hub" "$image"
      return 0
    fi
    docker pull --quiet "$image" && return 0
    sleep "$wait"
  done
  echo "could not pull $image" >&2
  return 1
}

images="$(grep -hoE 'public\.ecr\.aws/[^[:space:]]+' infra/docker-compose.yml infra/Dockerfile | sort -u)"
found=0
for image in $images; do
  wanted=$(($# == 0))
  for word in "$@"; do [[ "$image" == *"$word"* ]] && wanted=1; done
  if ((wanted)); then
    pull "$image"
    found=1
  fi
done
((found)) || { echo "no image matches: $*" >&2; exit 1; }
