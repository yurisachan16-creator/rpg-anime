#!/bin/zsh
# 按 publish_list.txt 把白名单文件强制加入 git（.gitignore 默认忽略一切，避免视频、音乐、模型、服务器配置被误传）
cd "$(dirname "$0")/.."
setopt null_glob
for pat in ${(f)"$(grep -v '^#' publish_list.txt | grep -v '^$')"}; do
  for f in ${~pat}; do git add -f -- "$f"; done
done
git status --short | head -100
