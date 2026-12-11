#!/bin/bash
# [2026-12-11] 已停用：Lorenz 的 Geography 改成 git checkout（PeterChang1023/Geography），各機器改用 git pull/push 同步。
# 要恢復同步就刪掉下面兩行。
echo "sync_lorenz.sh 已停用：請改用 git pull / git push 同步 Geography。" >&2
exit 1
# 雙向同步 MacBook Geography <-> Lorenz /data92/PeterChang/Geography（在 MacBook 上執行）
# 腳本本身只放 Lorenz 和 GitHub，MacBook 上不留，用法：
#   ssh lorenz cat /data92/PeterChang/Geography/scripts/sync_lorenz.sh | bash -s        # dry-run，只列出
#   ssh lorenz cat /data92/PeterChang/Geography/scripts/sync_lorenz.sh | bash -s run    # 實際同步
# 規則：不同步 .nc / .log / divided_data 的 csv / 系統暫存；不加 --delete（不刪任何檔）；
#       --update：兩邊都有時以較新的為準；.sh 只放 Lorenz 和 GitHub，不拉回 MacBook
#       （MacBook repo 用 git sparse-checkout '/*' '!*.sh' 排除 .sh）
LOCAL=/Users/peterchang/Projects/Geography/
REMOTE=lorenz:/data92/PeterChang/Geography/
DRY="--dry-run"; [ "$1" = "run" ] && DRY=""
OPTS=(-av --update --omit-dir-times --itemize-changes $DRY
  --exclude='.git/' --exclude='*.nc' --exclude='*.log'
  --exclude='.DS_Store' --exclude='__pycache__/' --exclude='.ipynb_checkpoints/'
  --exclude='Aerial-rivers/data/drainage_xy_by_continent/divided_data/*.csv')
echo "=== MacBook -> Lorenz ==="; rsync "${OPTS[@]}" "$LOCAL" "$REMOTE"
echo "=== Lorenz -> MacBook ==="; rsync "${OPTS[@]}" --exclude='*.sh' --prune-empty-dirs "$REMOTE" "$LOCAL"
