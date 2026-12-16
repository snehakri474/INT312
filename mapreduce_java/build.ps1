$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$SrcDir = Join-Path $PSScriptRoot "src"
$BuildDir = Join-Path $PSScriptRoot "build"
$JarDir = Join-Path $RootDir "recommender\artifacts"
$JarPath = Join-Path $JarDir "cinematch-mapreduce.jar"

New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null
New-Item -ItemType Directory -Force -Path $JarDir | Out-Null

$HadoopCp = (& hadoop.cmd classpath --glob) -join ";"
$JavaFiles = Get-ChildItem -Path $SrcDir -Recurse -Filter "*.java" | ForEach-Object { $_.FullName }

Write-Host "Compiling $($JavaFiles.Count) Java MapReduce source files..."
& javac -source 1.8 -target 1.8 -encoding UTF-8 -cp $HadoopCp -d $BuildDir $JavaFiles
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Packaging $JarPath..."
& jar cfe $JarPath "com.cinematch.mapreduce.CineMatchDriver" -C $BuildDir .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Built $JarPath successfully."
