#!/bin/bash
# make_precip_IMERG_2001-2021.sh
# IMERG daily precipitation -> mm/day, merge 2001–2021 (Lorenz)
# Source: /work/DATA/Satellite/IMERG_daily/IMERG_YYYY.nc, var precipitation(time,lat,lon), mm/hr (no units attr), float64, NaN missing
# Grid 576x360 identical to wind_data u/v850; timestamps set to 12:00; 2000 starts 06-01 so period 2001–2021
set -euo pipefail
SRC=/work/DATA/Satellite/IMERG_daily
WORK=/data92/PeterChang/Geography/wind_and_MSE
OUT=${WORK}/precip
TMP=${OUT}/tmp_yearly
Y0=2001
Y1=2021
mkdir -p "${TMP}"
for y in $(seq ${Y0} ${Y1}); do
  in=${SRC}/IMERG_${y}.nc
  out=${TMP}/precip_${y}.nc
  [[ -f ${in} ]] || { echo "missing: ${in}"; exit 1; }
  echo "[$(date +%T)] ${y}"
  cdo -L -s -b F32 \
      -settime,12:00:00 \
      -setattribute,precip@units="mm day-1",precip@long_name="IMERG daily precipitation" \
      -expr,'precip=precipitation*24' \
      -setmissval,-9999. -setctomiss,nan \
      "${in}" "${out}"
done
echo "[$(date +%T)] merge ${Y0}-${Y1}"
cdo -b F32 mergetime ${TMP}/precip_????.nc ${OUT}/precip_IMERG_${Y0}-${Y1}.nc
echo "ntime: $(cdo -s ntime ${OUT}/precip_IMERG_${Y0}-${Y1}.nc)  (expect 7670)"
cdo -s infon -fldmean -seltimestep,1/3 ${OUT}/precip_IMERG_${Y0}-${Y1}.nc
rm -r "${TMP}"
echo "done: ${OUT}/precip_IMERG_${Y0}-${Y1}.nc"
