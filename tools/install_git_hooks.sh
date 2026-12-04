#!/bin/sh
# Cài hook của dự án: đặt core.hooksPath = tools/git-hooks (commit-msg + pre-push chặn "Co-Authored-By").
# Chạy một lần ở mỗi bản clone, từ thư mục gốc của repo: sh tools/install_git_hooks.sh
# Lưu ý: hooksPath thay thế .git/hooks, hook cũ (vd git-lfs) không còn chạy; dự án không còn dùng LFS.
set -e
root=$(git rev-parse --show-toplevel)
chmod +x "$root/tools/git-hooks/"* 2>/dev/null || true
git config core.hooksPath tools/git-hooks
echo "core.hooksPath = $(git config core.hooksPath)"
