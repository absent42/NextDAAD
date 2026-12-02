# Pins lib\kittools.ps1 against the rules lib\tools.bat implemented.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$lib = "$root/authoring-kit/lib"
. "$lib/kitplatform.ps1"
. "$lib/kitconfig.ps1"
. "$lib/kittools.ps1"
$checks = 0
function Assert-Eq($actual, $expected, $what) {
    $script:checks++
    if ("$actual" -ne "$expected") { throw "kittools-selftest: $what - got '$actual', expected '$expected'" }
}
function Assert-PathEq($actual, $expected, $what) {
    $script:checks++
    $a = [IO.Path]::GetFullPath($actual)
    $e = [IO.Path]::GetFullPath($expected)
    if ($a -ne $e) { throw "kittools-selftest: $what - got '$actual' ($a), expected '$expected' ($e)" }
}
$kit = "$root/tests/out/kittools/kit"
if (Test-Path $kit) { Remove-Item $kit -Recurse -Force }
foreach ($d in 'lib', 'tools/ArkosTracker3/tools', 'tools/ffmpeg/bin', 'tools/sjasmplus/sjasmplus-1.23.1', 'alt/ff') {
    New-Item -ItemType Directory -Force "$kit/$d" | Out-Null
}
Copy-Item "$lib/toolversions.txt" "$kit/lib"
$x = $ExeSuffix
foreach ($f in "tools/ArkosTracker3/tools/SongToAky$x", "tools/ffmpeg/bin/ffmpeg$x", "tools/sjasmplus/sjasmplus-1.23.1/sjasmplus$x", "alt/ff/ffmpeg$x") {
    [IO.File]::WriteAllBytes("$kit/$f", [byte[]]@(0))
}
Push-Location $kit
try {
    $t = Resolve-KitTools @{} $kit
    Assert-Eq $t.TOOLSDIR 'tools' 'TOOLSDIR default'
    Assert-Eq $t.GFXDIR (Join-Path 'tools' 'gfx2next') 'GFXDIR default under TOOLSDIR'
    Assert-Eq $t.GFX (Join-Path (Join-Path 'tools' 'gfx2next') "gfx2next$x") 'GFX'
    Assert-PathEq $t.NDRC (Join-Path $lib "ndrc$x") 'NDRC is lib\ndrc beside kittools.ps1'
    Assert-Eq $t.NDRCVER '0.4.0' 'NDRCVER from toolversions.txt'
    Assert-Eq $t.ARKOSBIN (Join-Path (Join-Path 'tools' 'ArkosTracker3') 'tools') 'Arkos tools\ subfolder probed'
    Assert-Eq $t.S2A (Join-Path $t.ARKOSBIN "SongToAky$x") 'S2A'
    Assert-Eq $t.FFMPEGBIN (Join-Path (Join-Path 'tools' 'ffmpeg') 'bin') 'ffmpeg bin\ probed'
    Assert-Eq $t.SJASMPLUSBIN (Join-Path (Join-Path 'tools' 'sjasmplus') 'sjasmplus-1.23.1') 'nested sjasmplus folder'
    Assert-Eq $t.EMULATOR 'cspect' 'EMULATOR default'
    Assert-Eq $t.JNEXTDIR (Join-Path 'tools' 'jnext') 'JNEXTDIR default under TOOLSDIR'
    Assert-Eq $t.JNEXT (Join-Path (Join-Path 'tools' 'jnext') "jnext$x") 'JNEXT default'
    Assert-Eq $t.JNEXTIMG (Join-KitPath @($HOME, '.jnext', 'sdcard', 'cspect-next-1gb-fixed.img')) 'JNEXTIMG default'
    $tj = Resolve-KitTools @{ EMULATOR = 'JNext'; JNEXTDIR = 'alt\jn'; JNEXTIMG = 'x.img' } $kit
    Assert-Eq $tj.EMULATOR 'jnext' 'EMULATOR lower-cased'
    Assert-Eq $tj.JNEXT (Join-Path 'alt\jn' "jnext$x") 'JNEXTDIR override'
    Assert-Eq $tj.JNEXTIMG 'x.img' 'JNEXTIMG override'
    Assert-Eq (Resolve-KitTools @{ JNEXT = 'my\jn' } $kit).JNEXT 'my\jn' 'JNEXT full-path override'
    Assert-Eq $t.INTRONEX 'intro.nex' 'INTRONEX default'
    Assert-Eq $t.NEXFILE '' 'NEXFILE comes from CONFIG, no default here'
    Assert-Eq $env:FFMPEG $t.FFMPEG 'FFMPEG exported'
    Assert-Eq $env:VIDENC $t.VIDENC 'VIDENC exported'
    $t2 = Resolve-KitTools @{ FFMPEGDIR = 'alt\ff'; NDRCVER = '9.9.9'; NDRC = 'my\ndrc'; TOOLSDIR = 'elsewhere' } $kit
    Assert-Eq $t2.FFMPEG (Join-Path 'alt\ff' "ffmpeg$x") 'FFMPEGDIR override, root shape'
    Assert-Eq $t2.NDRCVER '9.9.9' 'NDRCVER override from CONFIG'
    Assert-Eq $t2.NDRC 'my\ndrc' 'NDRC override from CONFIG'
    Assert-Eq $t2.GFXDIR (Join-Path 'elsewhere' 'gfx2next') 'relocated TOOLSDIR carries the defaults'
} finally { Pop-Location }
# Relative TOOLSDIR resolves against the kit root even from elsewhere (Review Focus 4).
Push-Location $root
try {
    $t3 = Resolve-KitTools @{ TOOLSDIR = 'tools' } $kit
    Assert-Eq (Test-Path -LiteralPath (Join-Path $kit $t3.S2A)) $true 'relative S2A is kit-root relative'
} finally { Pop-Location }
# tools.bat:70's for /d has no early exit, so it keeps the LAST matching
# subfolder in name order. Two versioned folders pin that against a first-match bug.
$sjkit = "$root/tests/out/kittools/sjasm-multi"
if (Test-Path $sjkit) { Remove-Item $sjkit -Recurse -Force }
foreach ($d in 'tools/sjasmplus/sjasmplus-1.23.1', 'tools/sjasmplus/sjasmplus-1.24.0') {
    New-Item -ItemType Directory -Force "$sjkit/$d" | Out-Null
    [IO.File]::WriteAllBytes("$sjkit/$d/sjasmplus$x", [byte[]]@(0))
}
Push-Location $sjkit
try {
    $t4 = Resolve-KitTools @{} $sjkit
    Assert-Eq $t4.SJASMPLUSBIN (Join-Path (Join-Path 'tools' 'sjasmplus') 'sjasmplus-1.24.0') 'nested sjasmplus folder picks the LAST name, not the first'
} finally { Pop-Location }
$real = "$root/authoring-kit/lib/ndrc$x"
if (Test-Path $real) {
    $banner = Get-NdrcBanner $real
    Assert-Eq ($banner -like 'NDRC * --from-json') $true "banner shape ($banner)"
}
# Linux PATH fallback: a missing folder tool resolves to the PATH copy; on
# Windows the folder rule stands and Find-OnPath is always ''.
$fakeBin = "$root/tests/out/kittools/bin"
New-Item -ItemType Directory -Force $fakeBin | Out-Null
$fakeFf = "$fakeBin/ffmpeg$x"
[IO.File]::WriteAllText($fakeFf, "#!/bin/sh`nexit 0`n")
$fakeJn = "$fakeBin/jnext$x"
[IO.File]::WriteAllText($fakeJn, "#!/bin/sh`nexit 0`n")
if (-not $OnWindows) { & chmod +x $fakeFf }
if (-not $OnWindows) { & chmod +x $fakeJn }
$oldPath = $env:PATH
$env:PATH = $fakeBin + [IO.Path]::PathSeparator + $env:PATH
try {
    $t4 = Resolve-KitTools @{ FFMPEGDIR = 'nosuch' } $kit
    if ($OnWindows) {
        Assert-Eq $t4.FFMPEG (Join-Path 'nosuch' "ffmpeg$x") 'Windows: no PATH fallback'
        Assert-Eq (Find-OnPath 'ffmpeg') '' 'Windows: Find-OnPath is empty'
        Assert-Eq $t4.CSPECTCMD '' 'Windows: CSPECTCMD unused'
        Assert-Eq $t4.JNEXT (Join-Path (Join-Path 'tools' 'jnext') "jnext$x") 'Windows: no jnext PATH fallback'
    } else {
        Assert-Eq ([IO.Path]::GetFullPath($t4.FFMPEG)) ([IO.Path]::GetFullPath($fakeFf)) 'Linux: ffmpeg from PATH'
        Assert-Eq $t4.CSPECTCMD 'mono' 'Linux: CSPECTCMD defaults to mono'
        Assert-Eq ([IO.Path]::GetFullPath($t4.JNEXT)) ([IO.Path]::GetFullPath($fakeJn)) 'Linux: jnext from PATH'
    }
} finally { $env:PATH = $oldPath }
$t5 = Resolve-KitTools @{ CSPECTCMD = 'dotnet' } $kit
$wantCmd = ''
if (-not $OnWindows) { $wantCmd = 'dotnet' }
Assert-Eq $t5.CSPECTCMD $wantCmd 'CSPECTCMD override (Linux only)'
Assert-Eq (Get-DaadVerArg '') '-v3' 'DAADVER blank = version 3'
Assert-Eq (Get-DaadVerArg '3') '-v3' 'DAADVER=3'
Assert-Eq (Get-DaadVerArg '2') '' 'DAADVER=2 drops -v3'
Assert-Eq ($null -eq (Get-DaadVerArg '4')) 'True' 'DAADVER=4 refused'
Assert-Eq (Get-DaadLangArg '') 'EN' 'DAADLANG blank = EN'
Assert-Eq (Get-DaadLangArg 'es') 'ES' 'DAADLANG=es upper-cased'
Assert-Eq (Get-DaadLangArg ' PT ') 'PT' 'DAADLANG=PT trimmed'
Assert-Eq ($null -eq (Get-DaadLangArg 'IT')) 'True' 'DAADLANG=IT refused'
Write-Output "kittools-selftest: $checks checks passed"
