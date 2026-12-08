#!/bin/zsh
# 按 publish_list.txt 把白名单文件强制加入 git（.gitignore 默认忽略一切，避免视频、音乐、模型、服务器配置被误传）。
# git 数据放在工程旁边的 rpg-anime.git：工程文件夹本身不是 git 仓库（后台任务才能原地改现场页等文件），
# 所以这里和提交、推送都要带 --git-dir，例如：
#   scripts/publish.sh
#   git --git-dir=../rpg-anime.git --work-tree=. commit -m "…"
#   git --git-dir=../rpg-anime.git --work-tree=. push
cd "$(dirname "$0")/.."
g() { git --git-dir="$PWD/../rpg-anime.git" --work-tree="$PWD" "$@"; }
setopt null_glob
for pat in ${(f)"$(grep -v '^#' publish_list.txt | grep -v '^$')"}; do
  for f in ${~pat}; do g add -f -- "$f"; done
done
g status --short | head -100
