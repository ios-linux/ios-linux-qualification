#!/usr/bin/env bash
set -euo pipefail

destination=$1
[[ "$PACKAGE_REGISTRY_REF" =~ ^ghcr\.io/ios-linux/(qualification-xcode-[0-9a-z._-]+|qualification-components-[0-9]+)@sha256:[0-9a-f]{64}$ ]]
: "${PACKAGE_AGE_IDENTITY:?No age decryption identity configured}"

start_epoch=$(date +%s)
umask 077
mkdir -p "$destination"
cd "$destination"
trap 'rm -f inputs.zip.age identity.txt registry.json' EXIT
printf '%s\n' "$PACKAGE_AGE_IDENTITY" > identity.txt
unset PACKAGE_AGE_IDENTITY

package=${PACKAGE_REGISTRY_REF#ghcr.io/ios-linux/}
test "$(gh api "orgs/ios-linux/packages/container/${package%@*}" --jq .visibility)" = private
bash "$GITHUB_WORKSPACE/scripts/setup/qualification-age.sh" "$RUNNER_TEMP/handoff-age"
printf '%s' "$GH_TOKEN" | oras login --registry-config "$PWD/registry.json" \
  --username "$GITHUB_ACTOR" --password-stdin ghcr.io
oras pull --registry-config "$PWD/registry.json" "$PACKAGE_REGISTRY_REF"
"$RUNNER_TEMP/handoff-age/age/age" --decrypt --identity identity.txt --output artifact.zip inputs.zip.age
end_epoch=$(date +%s)
printf 'store_receive_seconds=%d ref=%s\n' "$((end_epoch - start_epoch))" "$PACKAGE_REGISTRY_REF" >&2
