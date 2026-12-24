#!/bin/bash
# 非洲、澳洲：把昊天的來源圖裁成洲內陸地（data/continent_masks/<RG>_mask.nc 的 src），4 核
cd /data92/PeterChang/Geography/Aerial-rivers
PY=/home/PeterChang/miniconda3/envs/jupyter_git/bin/python
HT=/data92/isaacgbhk/Work/AguaTrack/source_maps_1990_2025
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
for r in NAU CAU EAU SAU MDG WAF CAF NEAF SEAF WSAF ESAF SAH; do
  out=data/Haotian_crop_continent/${r}_cont.nc
  [ -f $out ] && continue
  echo "$(date +%T) $r start"
  taskset -c 0-3 $PY $HT/code/crop_curve.py $HT/files/${r}_source_maps_1990_2025.nc \
     --crop "mask:data/continent_masks/${r}_mask.nc:src" --out $out.tmp --workers 4 && mv $out.tmp $out
  echo "$(date +%T) $r done"
done
echo ALLDONE
