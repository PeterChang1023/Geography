#!/bin/bash
# make_uv850_clim.sh  (run on Lorenz)
# Climatological (vector-mean) ERA5 850 hPa wind on a global regular grid, as input for the
# Weng et al. (2026) simple Lagrangian point tracking (Supplementary: "vector mean of the ERA5
# zonal and meridional wind components ... interpolated onto the analysis grid").
#
# Source : /data92/PeterChang/Geography/wind_and_MSE/wind_data/{u,v}850_1990-2021.nc
#          daily, 576x360 (0.625 x 0.5 deg), lon 0.3125..359.6875, lat -89.75..89.75
# Output : ${OUT}/uv850_clim_${Y0}-${Y1}_${TAG}.nc  (u, v)
#          grid centres on multiples of RES: lon 0..360-RES, lat -90..90
#          RES=0.25 -> 1440x721, same lattice as data/drainage_curves_land.nc (tag_lat/tag_lon)
#          RES=1.5  -> 240x121, the paper's 1.5 deg grid
# NOTE   : the source is 0.625 x 0.5 deg, so a 0.25 deg output is a bilinear interpolation of it,
#          not native 0.25 deg ERA5 (none on Lorenz: /work/DATA/Reanalysis/ERA5_025 is empty).
#
# Usage  : bash make_uv850_clim.sh 1990 2021 0.25
#          bash make_uv850_clim.sh 2006 2015 1.5
set -euo pipefail
Y0=${1:-1990}
Y1=${2:-2021}
RES=${3:-0.25}
TAG=$(echo "${RES}" | sed 's/\./p/')               # 0.25 -> 0p25, 1.5 -> 1p5
NX=$(python3 -c "print(round(360/${RES}))")
NY=$(python3 -c "print(round(180/${RES})+1)")
SRC=/data92/PeterChang/Geography/wind_and_MSE/wind_data
OUT=/data92/PeterChang/Geography/Aerial-rivers/Lagrangian/data
mkdir -p "${OUT}"

GRID=${OUT}/grid_${TAG}.txt
cat > "${GRID}" <<EOG
gridtype = lonlat
xsize    = ${NX}
ysize    = ${NY}
xfirst   = 0
xinc     = ${RES}
yfirst   = -90
yinc     = ${RES}
EOG

for var in u v; do
  echo "[$(date +%T)] ${var}: timmean ${Y0}-${Y1}, remapbil -> ${NX}x${NY} (${RES} deg)"
  # time mean first (vector mean = mean of each component), then bilinear
  cdo -L -s -b F32 \
      -remapbil,"${GRID}" \
      -timmean -selyear,${Y0}/${Y1} \
      "${SRC}/${var}850_1990-2021.nc" "${OUT}/${var}850_clim_${Y0}-${Y1}_${TAG}.nc"
done

F=${OUT}/uv850_clim_${Y0}-${Y1}_${TAG}.nc
cdo -s -O merge "${OUT}/u850_clim_${Y0}-${Y1}_${TAG}.nc" "${OUT}/v850_clim_${Y0}-${Y1}_${TAG}.nc" "${F}"
rm "${OUT}/u850_clim_${Y0}-${Y1}_${TAG}.nc" "${OUT}/v850_clim_${Y0}-${Y1}_${TAG}.nc"

cdo -s griddes "${F}" | grep -E "xsize|ysize|xfirst|yfirst|xinc|yinc"
cdo -s infon "${F}"
echo "done: ${F}"
echo "copy to MacBook: scp lorenz:${F} Aerial-rivers/Lagrangian/data/"
