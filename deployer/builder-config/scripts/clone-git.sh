#!/bin/bash
set -e

echo "Cloning Git repository (Branch: ${GIT_BRANCH:-main})..."

clone_url="${GIT_URL}"
git_token="${GIT_TOKEN:-${GITHUB_TOKEN:-}}"
if [[ -n "${git_token}" ]]; then
	clone_url="https://x-access-token:${git_token}@${GIT_URL#https://}"
fi

git clone --depth 1 --branch "${GIT_BRANCH:-main}" "${clone_url}" /workspace
echo "Git clone complete."
