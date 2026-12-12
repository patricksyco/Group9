# start_metabase.ps1 - starts Metabase (open-source, web-based) for the Group 9 Library DW.
#
# Expects the portable tools next to the Bachelors folder (see METABASE_README.md):
#   <tools>\jre\jdk-21...-jre\bin\java.exe      Eclipse Temurin Java 21 runtime
#   <tools>\metabase\metabase.jar               Metabase open-source edition
# Usage:   powershell -ExecutionPolicy Bypass -File start_metabase.ps1 [-Tools "D:\Bachelors\Data Mining\tools"]
# Then open http://localhost:3000
param([string]$Tools = "D:\Bachelors\Data Mining\tools")

$java = Get-ChildItem -Path (Join-Path $Tools "jre") -Recurse -Filter java.exe | Select-Object -First 1
if (-not $java) { throw "java.exe not found under $Tools\jre" }
$mb = Join-Path $Tools "metabase"
$env:MB_DB_FILE   = Join-Path $mb "data\metabase.db"      # Metabase's own settings database (H2)
$env:MB_JETTY_PORT = "3000"
$env:MB_PLUGINS_DIR = Join-Path $mb "plugins"
New-Item -ItemType Directory -Force (Join-Path $mb "data") | Out-Null
# Java on Windows opens an internal Unix-domain socket for NIO pipes; give it a short, writable folder
$sock = "C:\mbtmp"
New-Item -ItemType Directory -Force $sock | Out-Null
Set-Location $mb
& $java.FullName -Xmx1g "-Djdk.net.unixdomain.tmpdir=$sock" "-Djava.io.tmpdir=$sock" -jar (Join-Path $mb "metabase.jar")
