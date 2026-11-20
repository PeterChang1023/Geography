#!/bin/bash
# make_evap_1990-2021.sh
# ERA5 slhf (J m-2, 1-hour accumulation, downward positive) -> evaporation mm/day: E = -slhf*24/2.5e6 ; E>0 = evaporation
# Source /work/DATA/Reanalysis/ERA5/LH_sfc/LH_YYYY.nc, grid 576x360; timestamps 09:00 -> set to 12:00
set -euo pipefail
SRC=/work/DATA/Reanalysis/ERA5/LH_sfc
WORK=/data92/PeterChang/Geography/wind_and_MSE
OUT=${WORK}/evap
TMP=${OUT}/tmp_yearly
Y0=1990
Y1=2021
mkdir -p "${TMP}"
for y in $(seq ${Y0} ${Y1}); do
  in=${SRC}/LH_${y}.nc
  out=${TMP}/evap_${y}.nc
  [[ -f ${in} ]] || { echo "missing: ${in}"; exit 1; }
  echo "[$(date +%T)] ${y}"
  cdo -L -s -b F32 \
      -settime,12:00:00 \
      -setattribute,evap@units="mm day-1",evap@long_name="Evaporation derived from ERA5 slhf (-slhf*24/2.5e6)" \
      -expr,'evap=-slhf*24/2.5e6' \
      "${in}" "${out}"
done
echo "[$(date +%T)] merge ${Y0}-${Y1}"
cdo -b F32 mergetime ${TMP}/evap_????.nc ${OUT}/evap_${Y0}-${Y1}.nc
echo "ntime: $(cdo -s ntime ${OUT}/evap_${Y0}-${Y1}.nc)  (expect 11688)"
cdo -s infon -fldmean -seltimestep,1/3 ${OUT}/evap_${Y0}-${Y1}.nc
rm -r "${TMP}"
echo "done: ${OUT}/evap_${Y0}-${Y1}.nc"
