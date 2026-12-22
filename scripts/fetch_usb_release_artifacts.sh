#!/usr/bin/env bash
# Download byte-exact official REST artifacts; never send the GitHub token to the signed CDN.
set -euo pipefail
[[ "$#" == 2 && "$GITHUB_REPOSITORY" == 'weiyu199173/xukong-kouwen' && -n "$GH_TOKEN" ]]
manifest="$1"
archives="$2"
mkdir "$archives"
for key in macos-intel macos-apple-silicon windows-x64 linux-x64; do
  id="$(jq -er --arg key "$key" '.platforms[$key].artifact.id' "$manifest")"
  size="$(jq -er --arg key "$key" '.platforms[$key].artifact.size_in_bytes' "$manifest")"
  [[ "$id" =~ ^[1-9][0-9]{0,19}$ && "$size" =~ ^[1-9][0-9]{0,8}$ && "$size" -le 134217728 ]]
  curl --disable --fail --location --silent --show-error --retry 2 --max-time 85 \
    --proto '=https' --proto-redir '=https' --max-redirs 3 --max-filesize "$size" \
    -H 'Accept: application/vnd.github+json' -H "Authorization: Bearer $GH_TOKEN" \
    -H 'X-GitHub-Api-Version: 2022-11-28' \
    "https://api.github.com/repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" \
    -o "$archives/$key.zip"
done
