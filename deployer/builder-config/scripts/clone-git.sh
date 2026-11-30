#!/bin/bash
set -e

echo "Cloning Git repository (Branch: ${GIT_BRANCH:-main}, Commit: ${GIT_COMMIT:-branch head})..."

# The clone token (if any) comes from a per-job Kubernetes Secret. It is handed
# to Git through a temporary askpass helper, so it never appears in the clone
# URL, on the command line, or in /workspace/.git/config.
git_token="${GITHUB_TOKEN:-${GIT_TOKEN:-}}"
if [[ -n "${git_token}" ]]; then
	ASKPASS_FILE="$(mktemp)"
	trap 'rm -f "${ASKPASS_FILE}"' EXIT
	cat > "${ASKPASS_FILE}" <<'EOF'
#!/bin/sh
case "$1" in
  *Username*) printf '%s\n' 'x-access-token' ;;
  *) printf '%s\n' "${CLONE_TOKEN}" ;;
esac
EOF
	chmod 700 "${ASKPASS_FILE}"
	export GIT_ASKPASS="${ASKPASS_FILE}" GIT_TERMINAL_PROMPT=0 CLONE_TOKEN="${git_token}"
fi

if [[ -n "${GIT_COMMIT:-}" ]]; then
	# Build exactly the commit the platform scanned, even if the branch has
	# moved on since.
	git -C /workspace init -q
	git -C /workspace remote add origin "${GIT_URL}"
	git -C /workspace fetch -q --depth 1 origin "${GIT_COMMIT}"
	git -C /workspace checkout -q --detach FETCH_HEAD
else
	git clone --depth 1 --branch "${GIT_BRANCH:-main}" "${GIT_URL}" /workspace
fi
unset CLONE_TOKEN git_token
echo "Git clone complete."
