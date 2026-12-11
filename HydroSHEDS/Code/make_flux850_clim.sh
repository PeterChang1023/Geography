#!/bin/bash
# 850 hPa MSE flux and water vapour flux climatology 1990-2021 from ERA5 daily means (0.625 x 0.5 deg).
#   mean of daily products: qu = <q u>, qv = <q v>  [kg kg-1 m s-1];  mu = <MSE u>, mv = <MSE v>  [J kg-1 m s-1]
#   plus <u>, <v>, <q>, <mse>.  Longitudes rotated to -180..180.
set -euo pipefail
W=/data92/PeterChang/Geography/wind_and_MSE
OUT=/data92/PeterChang/Geography/HydroSHEDS/Data/ERA5/flux850_clim_1990-2021.nc
cdo -O -P 8 -b F32 -sellonlatbox,-180,180,-90,90 -timmean \
  -expr,"u=u;v=v;q=q;mse=mse;qu=q*u;qv=q*v;mu=mse*u;mv=mse*v" \
  -merge -settime,00:00:00 $W/wind_data/u850_1990-2021.nc -settime,00:00:00 $W/wind_data/v850_1990-2021.nc \
         -settime,00:00:00 $W/mse_data/q850_1990-2021.nc -settime,00:00:00 $W/mse_data/mse850_1990-2021.nc \
  $OUT
cdo -s info $OUT
