@echo off
set FROM=%1
set TO=%2
if "%FROM%"=="" set FROM=12
if "%TO%"=="" set TO=21

databricks fs mkdir dbfs:/Volumes/dev/complaints/raw/zips
for /L %%n in (%FROM%,1,%TO%) do (
    for %%f in (data\CCDB_Export_%%n_*.zip) do databricks fs cp "%%f" dbfs:/Volumes/dev/complaints/raw/zips/
)