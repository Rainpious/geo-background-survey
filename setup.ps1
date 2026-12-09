$ErrorActionPreference = 'Stop'
# 建立本技能的离线 Python 运行时。
#   优先用外置介质包（GEO_MEDIA 指向含 uv.exe 与 windows-x64/ 的目录）；
#   介质不存在时按 bootstrap/windows-x64-sources.json 的固定地址就地下载，逐个校验 SHA256。
$root = $PSScriptRoot
$dest = Join-Path $root '.runtime'
$python = Join-Path $dest 'python/python.exe'
if ((Test-Path -LiteralPath $python) -and (Test-Path -LiteralPath (Join-Path $dest 'READY'))) {
    & $python (Join-Path $root 'workflow.py') doctor
    exit $LASTEXITCODE
}
if (Test-Path -LiteralPath $dest) { throw 'Incomplete .runtime already exists. Delete it and rerun.' }

$embedSha = '90b4e5b9898b72d744650524bff92377c367f44bd5fbd09e3148656c080ad907'
$embedUrl = 'https://www.python.org/ftp/python/3.13.14/python-3.13.14-embed-amd64.zip'
$uvUrl = 'https://files.pythonhosted.org/packages/2f/e0/718b433acf811388e309936524be5786b8e0cc8ff23128f9cc29a34c075b/uv-0.9.13-py3-none-win_amd64.whl'
$uvSha = '5732cd0fe09365fa5ad2c0a2d0c007bb152a2aa3c48e79f570eec13fc235d59d'

$cands = @($env:GEO_MEDIA, (Join-Path $root '.media'), (Join-Path $root '../shared/bootstrap'))
$media = $null
foreach ($cand in $cands) {
    if (-not $cand) { continue }
    if ((Test-Path -LiteralPath (Join-Path $cand 'uv.exe')) -and
        (Test-Path -LiteralPath (Join-Path $cand 'windows-x64/wheels'))) {
        $media = $cand; break
    }
}

$stage = Join-Path $root ('.runtime-build-' + [Guid]::NewGuid().ToString('N'))
$stagePython = Join-Path $stage 'python'
$cache = Join-Path $stage '_download'
New-Item -ItemType Directory -Force $stagePython | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem

function Get-Verified([string]$Url, [string]$OutFile, [string]$Sha, [string]$Label) {
    if (Test-Path -LiteralPath $OutFile) {
        if ((Get-FileHash -LiteralPath $OutFile -Algorithm SHA256).Hash -ieq $Sha) { return }
    }
    Write-Host "Downloading $Label ..."
    $old = $ProgressPreference; $ProgressPreference = 'SilentlyContinue'
    try { Invoke-WebRequest -Uri $Url -OutFile $OutFile -UseBasicParsing } finally { $ProgressPreference = $old }
    $got = (Get-FileHash -LiteralPath $OutFile -Algorithm SHA256).Hash
    if ($got -ine $Sha) { throw "$Label checksum mismatch. Expected $Sha, got $got" }
}

try {
    if ($media) {
        Write-Host "Offline media: $media"
        $uv = Join-Path $media 'uv.exe'
        $embed = Join-Path $media 'windows-x64/python-3.13.14-embed-amd64.zip'
        $wheels = Join-Path $media 'windows-x64/wheels'
    } else {
        Write-Host 'No offline media found; downloading from pinned official URLs (about 125 MB, first run only)'
        New-Item -ItemType Directory -Force $cache | Out-Null
        $embed = Join-Path $cache 'python-3.13.14-embed-amd64.zip'
        Get-Verified $embedUrl $embed $embedSha 'CPython 3.13.14 embed'
        $uvWhl = Join-Path $cache 'uv.whl'
        Get-Verified $uvUrl $uvWhl $uvSha 'uv 0.9.13'
        $uvDir = Join-Path $cache 'uv'
        [IO.Compression.ZipFile]::ExtractToDirectory($uvWhl, $uvDir)
        $uv = Get-ChildItem -LiteralPath $uvDir -Recurse -Filter 'uv.exe' | Select-Object -First 1 -ExpandProperty FullName
        if (-not $uv) { throw 'uv.exe not found inside the uv wheel' }

        $wheels = Join-Path $cache 'wheels'
        New-Item -ItemType Directory -Force $wheels | Out-Null
        $sources = Get-Content -Raw -LiteralPath (Join-Path $root 'bootstrap/windows-x64-sources.json') | ConvertFrom-Json
        $i = 0
        foreach ($w in $sources) {
            $i++
            Write-Progress -Activity 'Downloading dependencies' -Status "$i/$($sources.Count) $($w.wheel)" -PercentComplete (100 * $i / $sources.Count)
            Get-Verified $w.origin (Join-Path $wheels $w.wheel) $w.sha256 $w.wheel
        }
        Write-Progress -Activity 'Downloading dependencies' -Completed
    }

    [IO.Compression.ZipFile]::ExtractToDirectory($embed, $stagePython)
    [IO.File]::WriteAllLines((Join-Path $stagePython 'python313._pth'),
        [string[]]@('python313.zip', '.', '../site-packages', '../../tools', 'import site'),
        [Text.Encoding]::ASCII)
    $stagedExe = Join-Path $stagePython 'python.exe'
    $env:UV_CACHE_DIR = Join-Path $stage 'uv-cache'
    $env:UV_LINK_MODE = 'copy'
    & $uv pip install --offline --no-index --no-deps --no-cache --find-links $wheels --target (Join-Path $stage 'site-packages') --python $stagedExe -r (Join-Path $root 'bootstrap/windows-x64.lock')
    if ($LASTEXITCODE) { throw 'Python dependency installation failed.' }
    & $stagedExe (Join-Path $root 'workflow.py') doctor
    if ($LASTEXITCODE) { throw 'Embedded runtime import check failed.' }
    [IO.File]::WriteAllText((Join-Path $stage 'READY'), 'Windows x64 / CPython 3.13.14')
    if (Test-Path -LiteralPath $cache) { Remove-Item -LiteralPath $cache -Recurse -Force }
    Move-Item -LiteralPath $stage -Destination $dest
    Write-Output "Ready: $python"
} catch {
    if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue }
    throw
}
