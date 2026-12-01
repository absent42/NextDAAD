# NextDAAD authoring kit - video cutscene encode pass (NXV v2, SP15).
# Called by lib\build.ps1 (cwd = kit root) BEFORE its staging pass.
# Encodes VIDEO\NNN.mp4 -> VIDEO\NNN.vid via lib\videnc whenever the
# .vid is stale: missing, older than its .mp4, or its cached ARGUMENT
# VECTOR (shape/fps/options - see below) no longer matches the current
# CONFIG.BAT, or the source's size differs from the one encoded. The .vid beside the source is the encode cache, so a slow
# encode runs once per source/config change, not once per build. Cache
# identity is a sidecar file, VIDEO\NNN.vid.args, holding an 8-hex-char hash of the exact videnc
# argument list used for that video's last successful encode, then the
# source's size in bytes; changing
# VIDASPECT/VIDFPS/VIDOPTS/VIDOPTS_NNN changes the hash and forces a
# re-encode automatically - nothing to delete by hand. Shape and options
# come from CONFIG.BAT:
#   VIDASPECT   - shape for every encode: a preset (full 16:9 scope
#                 classic classic-wide), an explicit WIDTHxHEIGHT
#                 (width 256 or 320), or a bare display-aspect number
#                 (e.g. 2.35, or 2,35 in a comma-decimal locale) for a
#                 derived free height at 320 wide. Blank = full (320x256).
#   VIDFPS      - frames per second. Blank = the encoder default: 25
#                 compressed; an uncompressed clip takes the fastest
#                 steady rate up to 25 its shape keeps. A rate given is
#                 never changed: with no route the clip goes uncompressed
#                 only where its shape keeps that rate.
#   VIDOPTS     - extra videnc options for every encode. --retime lives
#                 here: the Next composites at 50 Hz so 25 fps is the
#                 only cadence-clean rate, and any source that is not
#                 already at VIDFPS is BLENDED to it automatically (SP17
#                 T0). VIDOPTS=--retime drop restores the old nearest-
#                 frame behaviour; --retime mci opts into motion-
#                 compensated interpolation for slow pans/zooms. Like
#                 every option here it is part of the hashed argument
#                 vector below, so changing it re-encodes that title.
#                 --prefilter [FILTER] (opt-in, default off): temporal
#                 denoise before scaling; the bare flag is a
#                 conservative hqdn3d.
#                 Options of the old compressed format (--tile-slack,
#                 --kf-cadence, --stream-budget, --budget-target,
#                 --byte-cap, --no-merge) are dropped with a notice: the
#                 encoder refuses them. A compressed 256-wide shape
#                 (classic, classic-wide, 256x1-192) gets --direct with a
#                 notice: the compressed route plays only 320 wide; with
#                 --compressed or --sparse-hold the build stops instead.
#                 --direct writes an uncompressed clip of full pictures,
#                 tear-free, at --fps or else the fastest steady rate.
#                 With neither --direct nor --compressed: compressed,
#                 uncompressed where compressed plays fewer frames a
#                 second or under 10 in 100 on time (the encoder decides);
#                 with --fps, uncompressed only at that rate.
#   VIDOPTS_NNN - extra options for video NNN only (3-digit number),
#                 appended AFTER VIDOPTS. For most repeated options
#                 videnc takes the last occurrence, so VIDOPTS_NNN wins
#                 over VIDOPTS, each such pair named per clip - EXCEPT
#                 --aspect, which videnc always takes over --shape. So a
#                 VIDOPTS_NNN --shape/--aspect leaves VIDASPECT's shape
#                 args out for that video, and a bare --width takes its
#                 height from the global shape's ratio (--shape X is
#                 passed as --aspect X); each with a notice.
#   VIDPROFILE  - DEPRECATED v1 name, honored one release: n0-n4 map
#                 to the nearest v2 shape (and, when VIDFPS is blank,
#                 the nearest legal fps for that v1 profile's own baked
#                 rate) when VIDASPECT is blank.
# An encode videnc refuses names the remedy - fix the config and
# rebuild. Requires ffmpeg
# (tools\ffmpeg\bin\ffmpeg.exe - see tools\README.txt); nothing here
# is needed unless numeric-named .mp4 files exist in VIDEO\.

# -Src: the game's source root (build.ps1 passes it); VIDEO\ is read there.
# -Config: the config files build.ps1 read, in order (default: CONFIG.BAT and
# CONFIG.local.BAT in the current folder); their VID lines are checked below.
param([string]$Src = (Get-Location).Path, [string[]]$Config = @())
. (Join-Path $PSScriptRoot 'kitplatform.ps1')

$videoDir = Join-Path $Src 'VIDEO'
$sources = @(Get-ChildItem -LiteralPath $videoDir -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match '(?i)\.(mp4|mkv)$' } |
    Where-Object { $_.BaseName -match '^\d+$' })

# Video settings the build would otherwise ignore without a word: unknown VID names,
# per-clip keys with no source, lines the config reader skips, keys set twice in a file.
if (-not $Config.Count) { $Config = @((Join-Path (Get-Location).Path 'CONFIG.BAT'), (Join-Path (Get-Location).Path 'CONFIG.local.BAT')) }
$haveNum = @{}
foreach ($s in $sources) { $haveNum['{0:D3}' -f [int]$s.BaseName] = 1 }
$knownVid = '^(VIDASPECT|VIDFPS|VIDOPTS|VIDPROFILE|VIDTOOLSDIR|VIDENC|VIDROUTE|(VIDOPTS|VIDAUTO|VIDROUTE)_\d{3})$'
foreach ($file in $Config) {
    if (-not $file -or -not (Test-Path -LiteralPath $file -PathType Leaf)) { continue }
    $leaf = Split-Path -Leaf $file
    $count = @{}
    $dupDone = @{}
    $lineNo = 0
    foreach ($line in [IO.File]::ReadAllLines($file, [Text.Encoding]::GetEncoding(28591))) {
        $lineNo++
        if ($line -notmatch '(?i)^\s*set\s+"?VID') { continue }
        $m = [regex]::Match($line, '^\s*set\s+"?([A-Za-z0-9_]+)=(.*?)"?\s*$', 'IgnoreCase')
        if (-not $m.Success) {
            Write-Host "  warning: $leaf line ${lineNo} is not read: '$($line.Trim())' - write it as SET NAME=value, with no space before the ="
            continue
        }
        $name = $m.Groups[1].Value.ToUpperInvariant()
        $count[$name] = 1 + $(if ($count.ContainsKey($name)) { $count[$name] } else { 0 })
        # the config reader takes values as written: %NAME% is not expanded
        $ref = [regex]::Match($m.Groups[2].Value, '%[A-Za-z0-9_]+%')
        if ($ref.Success) {
            Write-Host "  warning: $name in $leaf uses $($ref.Value), which the build does not expand - it is read as written, '$($m.Groups[2].Value)'; write the whole value out on one SET line"
        } elseif ($count[$name] -ge 2 -and -not $dupDone.ContainsKey($name)) {
            $dupDone[$name] = 1
            $used = [Environment]::GetEnvironmentVariable($name)
            $usedTxt = if ($used) { "'$used'" } else { 'blank' }
            Write-Host "  warning: $name is set more than once in $leaf; the build uses the last value set, $usedTxt"
        }
        if ($count[$name] -gt 1) { continue }
        if ($name -notmatch $knownVid) {
            $hint = if ($name -match '_\d+$') { ' - options for one clip go in VIDOPTS_NNN, NNN its three-digit number' } else { '' }
            Write-Host "  warning: $name (in $leaf) is not a video setting the build reads; it is ignored$hint"
        } elseif ($name -match '^(VIDOPTS|VIDAUTO)_(\d{3})$' -and $m.Groups[2].Value -and -not $haveNum.ContainsKey($Matches[2])) {
            Write-Host "  warning: $name (in $leaf) is for clip $($Matches[2]), but VIDEO has no $($Matches[2]).mp4 or .mkv; it is ignored"
        }
    }
}
if (-not $sources) { exit 0 }

# Two sources for one clip number are refused, never picked between (kitmodel.source_conflicts mirrors).
# A .vid is a source too unless it is a source's own encode (same name, .vid.args beside it).
$srcBase = @{}
foreach ($s in $sources) { $srcBase[$s.BaseName.ToUpperInvariant()] = 1 }
$readyVids = @(Get-ChildItem -LiteralPath $videoDir -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match '(?i)\.vid$' -and $_.BaseName -match '^\d+$' -and
        $haveNum.ContainsKey('{0:D3}' -f [int]$_.BaseName) -and
        -not ($srcBase.ContainsKey($_.BaseName.ToUpperInvariant()) -and (Test-Path -LiteralPath "$($_.FullName).args" -PathType Leaf)) })
$dupSources = $false
$dupGroups = [System.Collections.Generic.List[object]]@(@($sources) + $readyVids | Group-Object { '{0:D3}' -f [int]$_.BaseName } | Where-Object { $_.Count -gt 1 })
$dupGroups.Sort([Comparison[object]]{ param($a, $b) [StringComparer]::Ordinal.Compare($a.Name, $b.Name) })
foreach ($g in $dupGroups) {
    $names = [string[]]@($g.Group | ForEach-Object { $_.Name })
    [Array]::Sort($names, [StringComparer]::OrdinalIgnoreCase)
    $dupVid = @($g.Group | Where-Object { $_.Extension -ieq '.vid' })
    $dupSrc = @($g.Group | Where-Object { $_.Extension -ine '.vid' })
    if ($g.Count -eq 2 -and $dupVid.Count -eq 1 -and $dupVid[0].BaseName -ieq $dupSrc[0].BaseName) {
        # the source's own name: an encode that lost its sidecar, or a hand-made clip
        $vn = $dupVid[0].Name; $sn = $dupSrc[0].Name
        Write-Host "ERROR: clip $($g.Name): $vn beside $sn has no build record ($vn.args) - delete $vn if the build made it, or remove $sn to keep a hand-made clip"
    } else {
        $list = (@($names[0..($names.Count - 2)]) -join ', ') + ' and ' + $names[-1]
        Write-Host "ERROR: clip $($g.Name) has more than one source in VIDEO ($list) - keep one of them"
    }
    $dupSources = $true
}
if ($dupSources) { exit 1 }

# Encoder GENERATION stamp, salted into the sidecar hash below. The
# arg-vector hash alone cannot see encoder-INTERNAL output changes (a
# re-tuned constant re-shapes the bytes with an identical CLI), so bump
# this string whenever nxv2enc.py changes what it emits for unchanged
# args - same discipline as build-tests.ps1's $vidLegSettlementTag.
# pal9: display-lattice palettes with a true 9th blue bit.
# pal9b: lattice snap rounds to the nearest level (not truncation).
# pal9c: dither = blue-noise 32x32 void-and-cluster threshold tile,
# default amplitude 0.5 of a quantization step (--dither overrides).
# pal9e: --stream-budget defaults to an auto-derived value, not 1.0.
# pal9f: a copy body prices as min(LDI T, DMA T) instead of always
# LDI, gated on NXV2_COPY_DMA_MIN.
# pal9g: NXV2_RUN_DMA_MIN=71; fill_t chunks-and-gates like copy_t
# (previously took a whole-length min).
# pal9h: the supply gate's busy term is true decode wall time
# including the audio phase (previously omitted).
# pal9i: a source at a different fps is BLENDED to the target rate
# (not dropped/duplicated); --retime drop restores the old behaviour.
# pal9k: the adaptive tile ladder walks WHOLE LINES only (quarter/
# half/whole band), and a finer rung must preserve the frame's
# modelled supply cost (busy+wire), not just its byte count. Band
# importance stays sqrt(err2) (pal9i's weight) - pal9j's raw-err2
# experiment was reverted the same sitting (net loss on fixture 008).
# pal9l: NXV2_COPY_DMA_MIN=81; copy_dma cost includes the new
# copy_dma_path_t term.
# pal9m: keyframe-span chunks price at the chunked-DMA copy rate,
# bounded to 0.95 of the frame period; drift/staleness triggers use
# 4x4 local-mean PSNR (STALE_LM_DB 15.0, DRIFT_LM_T 1.5/3.0); NXBO/NXBC
# dispatch costs t_op_run 487.2, t_op_copy 336.3, t_skip 141.6/210.7,
# fill_cpu 16.70, fetch_short 19.80, copy_dma_per_b 5.08; composition
# factors re-derived (supersedes pal9h's factors).
# pal9n: direct-serve wire gate: DIRECT_TRANSPORT_FACTOR=1.00
# (per-byte), DIRECT_FRAME_OVERHEAD_MS=2.2 (fixed).
# pal9o: cadence no longer forces a full keyframe span; it schedules a
# ROLLING REFRESH spread across ordinary delta frames inside the
# normal per-frame caps, with carry-over under contention.
# Trigger-forced keyframes (cut/dissolve/staleness/drift) are unchanged.
# pal9p: the roll is strictly opportunistic - each armed frame is
# scheduled without it first, and the roll gets only the byte budget
# motion did not want; a forced position discharges on "was painted
# this frame", not on exact value equality.
# pal9q: the audio ring is the whole 8192-byte audio bank (was 2560);
# the per-frame audio bound is 3072 (was 2544); fps floors are stereo
# 10.17 / mono 7.60. Removes the low-fps pace contention pal9p priced.
# pal9r: merge_kstar prices a bridged byte at the supply gate's own
# exchange rate lambda (19.9 T/B), not fetch_long; a 16-bit COPY pays
# t_skip16 instead of copy_dma_path_t.
# pal9s: NXV2_DMA_CHUNK=240 (was 256); copy_dma_chunk and fill_dma_min
# follow it.
# pal9t: build_palette_block nudges any palette entry packing to $E3
# so the video player, which has no dodge of its own, never gets sent
# a wire-transparent entry; the TRANSP_COLLISION/TRANSP_REMAP lattice
# exclusion targets the live $E3 pair ((255,0,219)/(255,0,255)).
# PAIRED STAMP: tests\build-tests.ps1's $vidLegSettlementTag keys the
# repo's fixture encode caches off this same encoder state and must
# carry the identical value - bump both together, noting the change in
# each (Assert-VidEraInSync checks they agree before staging any video
# fixture).
# pal9u: the dodge target is byte0+4 (green one step up), matching the
# interpreter's l2_palette_load dodge, so a net-caught colour renders
# identically in video and stills. Supersedes pal9t's dodge-output byte.
# pal9v: TMODEL_COEFFS re-fit to the 8c0cb61 chunk-loop SMC change
# (per-chunk savings COPY flat -279 T, COPY gapped -233 T, RUN flat
# -173 T, RUN gapped -127 T), against fresh 2026-09-15 silicon
# NXBO/NXBC/NXBK bench rows: dispatch envelopes, fetch_long, fill_cpu,
# fill_dma_setup, copy_dma_per_b and copy_dma_path_t move;
# fill_dma_path_t and four DMA trailing-chunk terms are new;
# copy_dma_setup, fetch_short and fill_dma_per_b are HELD.
# TMODEL_COMPOSITION_FACTOR is HELD - R is a
# ratio against the model; it kept its margin at pal9v density on
# hardware (2026-09-16). Test fixture bytes
# move both ways: streamed 007-009 grew, resident 001-006 shrank, as
# T-derived emission thresholds move even where no frame is budget-bound
# (006): merge K* 24.0 -> 22.4 B, absorb_max 139 -> 94 B.
# pal9w: sitting-5 model. COPY threshold 81->53 B (crossovers 53.75
# flat / 67.88-68.61 gapped; RUN stays 71). Event-term model prices
# every op via EVENT_TERMS/TMODEL_COEFFS at the frame's file offset
# (factors flat 1.10/gapped 1.09, audio_factor 0.86, pool 75 banks,
# FILLMIN 30). Direct model: DIRECT_FRAME_OVERHEAD_MS retired for a
# per-byte + gapped-column + fixed direct_frame_ms (routes 256x167@25,
# 320x105@25, 320x256/192@12.5). Bytes: resident shrank <=47616 B,
# streamed grew <=400896 B, direct reshaped/unchanged, no gate refusal.
# raw1: BUMP - --direct output changed layout. --direct writes the raw
# layout (flags $13: sound sectors ending in a tag byte, a palette sector
# on each scene's first frame, pixels in surface order), gated by the KS3
# raw bench fit (RAW_K) on a frame without a palette plus a scene-cut
# check; mono sound when stereo does not hold rate. Delta encodes unchanged.
# raw2: BUMP - the raw gate is refitted (KS3 2026-11-25: trimmed reader,
# counted frame-program overhead, mono sound from the zxnDMA at its measured
# sample period), so it admits different shapes and picks the sound form
# differently (280x224@25 is now stereo). Raw bytes per form unchanged.
# raw3: BUMP - --direct-sound auto encodes mono when the clip's scene cuts outrun stereo; explicit stereo warns and encodes.
# sp5: BUMP - three-screen compressed clips (flags $73); uncompressed clips written as full pictures in the same layout; a clip with no route falls back to uncompressed on rate or on-time share.
$encoderGeneration = 'sp5'

# --opt=value reads as --opt value wherever options are inspected (settingsmodel mirrors these).
function Get-OptName([string]$t) {
    if ($t.StartsWith('--') -and $t.Contains('=')) { return $t.Substring(0, $t.IndexOf('=')) }
    return $t
}
function Test-Opt([string[]]$argList, [string]$flag) {
    foreach ($t in $argList) { if ((Get-OptName $t) -ceq $flag) { return $true } }
    return $false
}
# A 256-wide picture of 192 lines or fewer, as the shape options name it: --aspect
# with --width 256 (the height is at most 192), else --shape, else a bare --width 256.
function Get-Shape256([string[]]$argList) {
    $width = Get-LastValue $argList '--width'
    if (Test-Opt $argList '--aspect') { if ($width -ceq '256') { return '256 wide' }; return $null }
    $shape = Get-LastValue $argList '--shape'
    if ($null -ne $shape) {
        if ($shape -cmatch '^(classic|classic-wide)$' -or
            ($shape -cmatch '^256x(\d+)$' -and [int]$Matches[1] -ge 1 -and [int]$Matches[1] -le 192)) { return $shape }
        return $null
    }
    if ($width -ceq '256') { return '256 wide' }
    return $null
}

# vidtune's settingsmodel.normalize_args mirrors this: same vector, same hash.
$deltaOnly = @{ '--byte-cap' = 1; '--stream-budget' = 1; '--budget-target' = 1
                '--tile-slack' = 1; '--kf-cadence' = 1; '--no-merge' = 0 }
function Convert-RetiredArgs([string[]]$argList) {
    $r = Remove-Units $argList $deltaOnly
    $kept = [Collections.Generic.List[string]]::new()
    foreach ($t in $r.Args) { $kept.Add($t) }
    $dropped = $r.Gone
    $shape256 = $null
    $conflict = $null
    if (-not (Test-Opt $kept '--direct')) {
        $asked = $null
        for ($i = 0; $i -lt $kept.Count; $i++) {
            $n = Get-OptName $kept[$i]
            if ($n -ceq '--compressed') { $asked = '--compressed' }
        }
        if (-not $asked -and (Test-Opt $kept '--sparse-hold')) {
            $v = Get-LastValue $kept '--sparse-hold'
            $asked = if ($v) { "--sparse-hold $v" } else { '--sparse-hold' }
        }
        $shape = Get-Shape256 $kept
        if ($shape) {
            # an explicit compressed route is never rewritten to --direct
            if ($asked) { $conflict = @($shape, $asked) }
            else { $shape256 = $shape; $kept.Add('--direct') }
        }
    }
    return [PSCustomObject]@{ Args = @($kept); Dropped = @($dropped); Shape256 = $shape256; Conflict = $conflict }
}

# A clip's own options win over the global ones; vidtune's settingsmodel.set_aside
# mirrors this. Set aside only on a conflict, so a vector without one is unchanged.
$routeOpts = @{ '--direct' = 0; '--compressed' = 0; '--sparse-hold' = 1 }
$directOnly = @{ '--direct-surface' = 1; '--stall-budget' = 1 }
function Remove-Units([string[]]$argList, [hashtable]$table) {
    $kept = [Collections.Generic.List[string]]::new()
    $gone = [Collections.Generic.List[string]]::new()
    for ($i = 0; $i -lt $argList.Count; $i++) {
        $t = $argList[$i]
        $n = Get-OptName $t
        if ($table.Keys -ccontains $n) {
            $unit = $t
            if ($n -ceq $t -and $table[$n] -and ($i + 1) -lt $argList.Count -and -not $argList[$i + 1].StartsWith('--')) {
                $i++
                $unit = "$t $($argList[$i])"
            }
            $gone.Add($unit)
        } else {
            $kept.Add($t)
        }
    }
    return [PSCustomObject]@{ Args = @($kept); Gone = @($gone) }
}
function Get-LastValue([string[]]$argList, [string]$flag) {
    $v = $null
    for ($i = 0; $i -lt $argList.Count; $i++) {
        if ($argList[$i] -ceq $flag -and ($i + 1) -lt $argList.Count) { $v = $argList[$i + 1] }
        elseif ($argList[$i].StartsWith("$flag=")) { $v = $argList[$i].Substring($flag.Length + 1) }
    }
    return $v
}
# The last unit of an option as written: --opt, --opt=value or --opt value.
function Get-LastUnit([string[]]$argList, [string]$flag) {
    $u = $null
    for ($i = 0; $i -lt $argList.Count; $i++) {
        if ((Get-OptName $argList[$i]) -cne $flag) { continue }
        $u = $argList[$i]
        if ($u -ceq $flag -and ($i + 1) -lt $argList.Count -and -not $argList[$i + 1].StartsWith('--')) { $u = "$u $($argList[$i + 1])" }
    }
    return $u
}
# An option given more than once in one line: the encoder uses the last; the earlier
# ones that differ are named. vidtune's settingsmodel.repeats mirrors this.
function Get-Repeats([string[]]$argList, [string]$where) {
    $units = [ordered]@{}
    for ($i = 0; $i -lt $argList.Count; $i++) {
        $t = $argList[$i]
        $n = Get-OptName $t
        if (-not $n.StartsWith('--') -or $deltaOnly.Keys -ccontains $n) { continue }
        if ($n -cne $t) { $unit = $t; $key = $t.Substring($n.Length + 1) }
        elseif (($i + 1) -lt $argList.Count -and -not $argList[$i + 1].StartsWith('--')) { $unit = "$t $($argList[$i + 1])"; $key = $argList[$i + 1] }
        else { $unit = $t; $key = $null }
        if (-not $units.Contains($n)) { $units[$n] = [Collections.Generic.List[object]]::new() }
        $units[$n].Add(@($unit, $key))
    }
    $notes = [Collections.Generic.List[string]]::new()
    foreach ($n in $units.Keys) {
        $list = $units[$n]
        $last = $list[$list.Count - 1]
        $earlier = [Collections.Generic.List[string]]::new()
        for ($j = 0; $j -lt $list.Count - 1; $j++) {
            if ($list[$j][1] -cne $last[1] -and -not $earlier.Contains($list[$j][0])) { $earlier.Add($list[$j][0]) }
        }
        if ($earlier.Count) { $notes.Add("$($last[0]) replaces the earlier $($earlier -join ', ') in $where") }
    }
    return @($notes)
}
function Set-AsideGlobal([string[]]$glob, [string[]]$per, [string]$vidFps = '') {
    $notes = [Collections.Generic.List[string]]::new()
    $shape = Get-LastValue $per '--shape'
    $perAspect = Test-Opt $per '--aspect'
    if ((Test-Opt $per '--shape') -and -not $perAspect -and (Test-Opt $glob '--aspect')) {
        $r = Remove-Units $glob @{ '--aspect' = 1; '--width' = 1 }
        $glob = $r.Args
        $notes.Add("$(Get-LastUnit $per '--shape') replaces the global $($r.Gone -join ' ')")
    }
    if ($perAspect -and (Test-Opt $glob '--shape')) {
        $notes.Add("$(Get-LastUnit $per '--aspect') replaces the global $(Get-LastUnit $glob '--shape')")
    }
    # the clip's route: --direct, --compressed, --sparse-hold, else a 256-wide shape (uncompressed only)
    $own = $null; $ownUnit = $null
    $s256 = if ($perAspect -or (Test-Opt $per '--shape') -or (Test-Opt $per '--width')) { Get-Shape256 $per } else { $null }
    if (Test-Opt $per '--direct') { $own = 'uncompressed'; $ownUnit = '--direct' }
    elseif (Test-Opt $per '--compressed') { $own = 'compressed'; $ownUnit = '--compressed' }
    elseif (Test-Opt $per '--sparse-hold') {
        $own = 'compressed'; $v = Get-LastValue $per '--sparse-hold'
        $ownUnit = if ($v) { "--sparse-hold $v" } else { '--sparse-hold' }
    } elseif ($s256) {
        $own = 'uncompressed'
        $ownUnit = if ($s256 -ceq '256 wide') { Get-LastUnit $per '--width' } else { Get-LastUnit $per '--shape' }
    }
    if ($own) {
        $clash = $false
        foreach ($t in $glob) {
            $n = Get-OptName $t
            if ($routeOpts.Keys -ccontains $n) {
                $named = if ($n -ceq '--direct') { 'uncompressed' } else { 'compressed' }
                if ($named -ne $own) { $clash = $true }
            }
        }
        if ($clash) {
            $table = $routeOpts.Clone()
            if ($own -eq 'compressed') { foreach ($k in $directOnly.Keys) { $table[$k] = $directOnly[$k] } }
            $r = Remove-Units $glob $table
            $glob = $r.Args
            $notes.Add("$ownUnit replaces the global $($r.Gone -join ' ')")
        }
    }
    # any other option in both: the clip's (later) one is used; both stay in the vector
    $seen = @{}
    foreach ($t in $per) {
        $n = Get-OptName $t
        if (-not $n.StartsWith('--') -or $seen.ContainsKey($n) -or $deltaOnly.Keys -ccontains $n) { continue }
        $seen[$n] = 1
        $g = Get-LastUnit $glob $n
        $p = Get-LastUnit $per $n
        if (-not $g -or $g -ceq $p) { continue }
        $fpsCount = @($glob | Where-Object { (Get-OptName $_) -ceq '--fps' }).Count
        $label = if ($n -ceq '--fps' -and $vidFps -and $fpsCount -eq 1) { "VIDFPS=$vidFps" } else { "the global $g" }
        $notes.Add("$p replaces $label")
    }
    return [PSCustomObject]@{ Args = @($glob); Notes = @($notes) }
}

function Get-ArgHash([string[]]$argList) {
    $joined = ((@($encoderGeneration) + $argList) -join ' ')
    $md5 = [System.Security.Cryptography.MD5]::Create()
    try {
        $hashBytes = $md5.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($joined))
    } finally {
        $md5.Dispose()
    }
    return (-join ($hashBytes | ForEach-Object { $_.ToString('x2') })).Substring(0, 8)
}

# Shape resolution: VIDASPECT wins; a set-but-unmapped VIDPROFILE is a
# deprecation shim (v1 kit name, one release). Blank = the encoder's
# default shape (full, 320x256).
$shapeArgs = @()          # --shape or --aspect (global, VIDASPECT-derived)
$profileFpsArg = $null    # VIDPROFILE's own mapped fps, used only if VIDFPS is blank
$aspect = $env:VIDASPECT
if ($aspect -and $env:VIDPROFILE) {
    Write-Host "  note: VIDPROFILE=$($env:VIDPROFILE) is set aside: VIDASPECT=$aspect sets the shape; remove VIDPROFILE (deprecated)"
}
if (-not $aspect -and $env:VIDPROFILE) {
    $map = @{ n0 = 'full'; n1 = 'classic'; n2 = 'classic-wide';
              n3 = '16:9'; n4 = 'scope'; auto = '' }
    # v1's own baked fps per profile (CHANGELOG.md: N0 12.5, N1 20,
    # N2 25, N3 16.67, N4 20) - respected here so an old VIDPROFILE
    # config does not silently jump to v2's 25fps default and risk a
    # gate refusal from a now-illegal fps.
    $profileFps = @{ n0 = 12.5; n1 = 20; n2 = 25; n3 = 16.67; n4 = 20 }
    $prof = $env:VIDPROFILE.ToLower()
    if ($map.ContainsKey($prof)) {
        $aspect = $map[$prof]
        $shapeNote = "shape '$(if ($aspect) { $aspect } else { 'full' })'"
        if (-not $env:VIDFPS -and $profileFps.ContainsKey($prof)) {
            # The sound floor (nxv2enc.min_fps_for) is 10.17; every v1
            # profile rate (12.5-25) sits above it, so the raise is a no-op.
            $floor = 10.17
            $orig = $profileFps[$prof]
            $profileFpsArg = if ($orig -lt $floor) { $floor } else { $orig }
            $fpsNote = if ($orig -lt $floor) {
                "fps $profileFpsArg (v1 $prof was ${orig}fps, below the audio floor $floor - raised to it)"
            } else {
                "fps $profileFpsArg (v1 $prof's own rate)"
            }
            Write-Host "  note: VIDPROFILE is deprecated (v1 profiles are gone) - using $shapeNote and $fpsNote; set VIDASPECT/VIDFPS instead"
        } else {
            Write-Host "  note: VIDPROFILE is deprecated (v1 profiles are gone) - using $shapeNote; set VIDASPECT instead"
        }
    } else {
        Write-Host "ERROR: VIDPROFILE '$($env:VIDPROFILE)' unknown (and deprecated) - set VIDASPECT instead (see CONFIG.BAT)"
        exit 1
    }
}
if ($aspect) {
    if ($aspect -match '^(full|16:9|scope|classic|classic-wide)$') {
        $shapeArgs = @('--shape', $aspect)             # preset name
    } elseif ($aspect -match '^\d{2,4}x\d{1,4}$') {
        $shapeArgs = @('--shape', $aspect)             # WIDTHxHEIGHT
    } elseif ($aspect -match '^\d+([.,]\d+)?$') {
        # bare number = display aspect, free height at 320 wide; comma
        # (comma-decimal locales) normalized to dot for the encoder
        $shapeArgs = @('--aspect', ($aspect -replace ',', '.'))
    } else {
        Write-Host "ERROR: VIDASPECT '$aspect' not understood - accepted forms: a preset (full, 16:9, scope, classic, classic-wide), an explicit WIDTHxHEIGHT (e.g. 320x150), or a decimal aspect ratio (e.g. 2.35 or 2,35)"
        exit 1
    }
}
$fpsArgs = @()
if ($env:VIDFPS) {
    # comma decimal (12,5) reaches the encoder as 12.5, as VIDASPECT's does
    $fpsArgs = @('--fps', $(if ($env:VIDFPS -match '^\d+,\d+$') { $env:VIDFPS -replace ',', '.' } else { $env:VIDFPS }))
} elseif ($profileFpsArg) {
    # Invariant-culture string: $profileFpsArg is a computed [double]
    # (7.60/10.17 or a v1 profile rate) - on a comma-decimal system its
    # default ToString would emit "24,4" and break videnc's own --fps
    # parsing, the same locale pitfall VIDASPECT's comma form works
    # around above.
    $fpsArgs = @('--fps', $profileFpsArg.ToString([System.Globalization.CultureInfo]::InvariantCulture))
}

# Extra options: VIDOPTS (every encode) then VIDOPTS_NNN (that video
# only) - appended after the shape args, below, per video.
$globalOpts = @()
if ($env:VIDOPTS) { $globalOpts = @($env:VIDOPTS -split '\s+' | Where-Object { $_ }) }

# VIDASPECT or VIDFPS against VIDOPTS (--aspect wins over --shape, else VIDOPTS, later, is
# used), and an option repeated in VIDOPTS; vidtune's settingsmodel.global_conflicts mirrors.
$vaGlobal = if ($env:VIDASPECT) { "VIDASPECT=$env:VIDASPECT" } else { "VIDPROFILE=$env:VIDPROFILE" }
if ($shapeArgs.Count -and $shapeArgs[0] -ceq '--shape') {
    if (Test-Opt $globalOpts '--aspect') {
        Write-Host "  note: $(Get-LastUnit $globalOpts '--aspect') in VIDOPTS replaces $vaGlobal"
    } elseif ((Test-Opt $globalOpts '--shape') -and (Get-LastValue $globalOpts '--shape') -cne $shapeArgs[1]) {
        Write-Host "  note: $(Get-LastUnit $globalOpts '--shape') in VIDOPTS replaces $vaGlobal"
    }
} elseif ($shapeArgs.Count) {
    if (Test-Opt $globalOpts '--aspect') {
        if ((Get-LastValue $globalOpts '--aspect') -cne $shapeArgs[1]) {
            Write-Host "  note: $(Get-LastUnit $globalOpts '--aspect') in VIDOPTS replaces $vaGlobal"
        }
    } elseif (Test-Opt $globalOpts '--shape') {
        Write-Host "  note: $vaGlobal replaces $(Get-LastUnit $globalOpts '--shape') in VIDOPTS"
    }
}
if ($fpsArgs.Count -and (Test-Opt $globalOpts '--fps') -and (Get-LastValue $globalOpts '--fps') -cne $fpsArgs[1]) {
    $fpsFrom = if ($env:VIDFPS) { "VIDFPS=$env:VIDFPS" } else { "the rate of VIDPROFILE=$env:VIDPROFILE" }
    Write-Host "  note: $(Get-LastUnit $globalOpts '--fps') in VIDOPTS replaces $fpsFrom"
}
foreach ($note in (Get-Repeats $globalOpts 'VIDOPTS')) { Write-Host "  note: $note" }

# Build each source's effective argument vector (used both to decide
# whether the cache is stale and, unchanged, to invoke the encoder) and
# check it against the mtime + sidecar-hash cache.
$plan = @()
foreach ($clip in $sources) {
    $vid = [IO.Path]::ChangeExtension($clip.FullName, 'vid')
    $sidecar = "$vid.args"
    $num3 = '{0:D3}' -f [int]$clip.BaseName
    $perOpts = @()
    $perRaw = [Environment]::GetEnvironmentVariable("VIDOPTS_$num3")
    if ($perRaw) { $perOpts = @($perRaw -split '\s+' | Where-Object { $_ }) }

    # A per-video --shape/--aspect wins outright over VIDASPECT (videnc takes
    # --aspect over --shape whatever the order), so VIDASPECT is left out, with
    # a notice. A bare --width takes its height from the global shape's ratio.
    $shapeNotes = @()
    $vaLabel = if ($env:VIDASPECT) { "VIDASPECT=$env:VIDASPECT" } else { "VIDPROFILE=$env:VIDPROFILE" }
    $glob = @($shapeArgs + $fpsArgs + $globalOpts)
    if ((Test-Opt $perOpts '--shape') -or (Test-Opt $perOpts '--aspect')) {
        if ($shapeArgs.Count) {
            $own = if (Test-Opt $perOpts '--aspect') { Get-LastUnit $perOpts '--aspect' } else { Get-LastUnit $perOpts '--shape' }
            $shapeNotes += "$own replaces $vaLabel"
            $glob = @($fpsArgs + $globalOpts)
        }
    } elseif (Test-Opt $perOpts '--width') {
        $w = Get-LastUnit $perOpts '--width'
        $vaAspect = $shapeArgs.Count -and $shapeArgs[0] -ceq '--aspect'
        if (Test-Opt $globalOpts '--aspect') {
            $shapeNotes += "$w takes its height from the global $(Get-LastUnit $globalOpts '--aspect')"
        } elseif ($vaAspect) {
            $shapeNotes += "$w takes its height from $vaLabel"
        } elseif (Test-Opt $globalOpts '--shape') {
            $shapeNotes += "$w takes its height from the ratio of the global $(Get-LastUnit $globalOpts '--shape')"
        } elseif ($shapeArgs.Count) {
            $shapeNotes += "$w takes its height from the ratio of $vaLabel"
        }
        if (-not (Test-Opt $glob '--aspect')) {
            # --shape X becomes --aspect X: the ratio of that shape at the clip's width
            $glob = @($glob | ForEach-Object { if ((Get-OptName $_) -ceq '--shape') { '--aspect' + $_.Substring(7) } else { $_ } })
        }
    }
    $aside = Set-AsideGlobal $glob $perOpts $env:VIDFPS
    $conv = Convert-RetiredArgs @(@($aside.Args) + $perOpts)
    if ($conv.Conflict) {
        $shapeFrom = if ((Test-Opt $perOpts '--shape') -or (Test-Opt $perOpts '--width')) { "VIDOPTS_$num3" } elseif ((Test-Opt $globalOpts '--shape') -or (Test-Opt $globalOpts '--width')) { 'VIDOPTS' } else { 'VIDASPECT' }
        $askedFrom = if ((Test-Opt $perOpts '--compressed') -or (Test-Opt $perOpts '--sparse-hold')) { "VIDOPTS_$num3" } else { 'VIDOPTS' }
        Write-Host "ERROR: ${num3}: shape $($conv.Conflict[0]) (from $shapeFrom) plays only on the 256-wide screen, which the compressed route does not use, and $($conv.Conflict[1]) (from $askedFrom) asks for the compressed route - remove one of them, or choose a 320-wide shape"
        exit 1
    }
    $videoArgs = @($conv.Args)
    $hash = Get-ArgHash $videoArgs

    # Sidecar: "hash size" (the source's length; file times do not survive a clone), so a
    # replaced source of another size re-encodes even when older. A hash-only sidecar
    # (earlier kits) matches when the hash and file times do, and gains the size. kitmodel mirrors.
    $srcStamp = "$($clip.Length)"
    $stale = $false
    $upgrade = $false
    if (-not (Test-Path -LiteralPath $vid)) {
        $stale = $true
    } elseif ((Get-Item -LiteralPath $vid).LastWriteTime -lt $clip.LastWriteTime) {
        $stale = $true
    } elseif (-not (Test-Path -LiteralPath $sidecar)) {
        $stale = $true
    } else {
        $prev = (Get-Content -Raw -Encoding ASCII -ErrorAction SilentlyContinue -LiteralPath $sidecar)
        $fields = @(if ($prev) { $prev.Trim() -split '\s+' })
        if (-not $fields.Count -or $fields[0] -ne $hash) { $stale = $true }
        elseif ($fields.Count -eq 1) { $upgrade = $true }
        elseif ($fields[1] -ne $srcStamp) { $stale = $true }
    }
    if ($upgrade) { [IO.File]::WriteAllText($sidecar, "$hash $srcStamp", [Text.Encoding]::ASCII) }
    if ($stale) {
        $plan += [PSCustomObject]@{
            Src = $clip; Vid = $vid; Sidecar = $sidecar
            Args = $videoArgs; Hash = $hash; PerRaw = $perRaw; Num3 = $num3; SrcStamp = $srcStamp
            Dropped = $conv.Dropped; Shape256 = $conv.Shape256; Aside = @($shapeNotes + $aside.Notes)
            Repeats = @(Get-Repeats $perOpts "VIDOPTS_$num3")
        }
    }
}
if (-not $plan) { exit 0 }

# lib\kittools.ps1 resolved ffmpeg already, probing both an install root and
# its bin\ subfolder. Take its answer rather than repeating the probe here
# and drifting from it; the fallback only matters if this script is run
# directly rather than from BUILD.BAT.
$ffmpeg = if ($env:FFMPEG) { $env:FFMPEG } else { Join-KitPath @($env:TOOLSDIR, 'ffmpeg', 'bin', "ffmpeg$ExeSuffix") }
if (-not (Test-Path -LiteralPath $ffmpeg)) {
    Write-Host "ERROR: ffmpeg not found at $ffmpeg (needed to encode VIDEO\*.mp4)"
    Write-Host "       Download it - see tools\README.txt - or set FFMPEGDIR in"
    Write-Host "       CONFIG.BAT to an ffmpeg you already have installed"
    exit 1
}

# Encoder resolution: the standalone videnc.exe (SHIPPED with the kit -
# no Python needed, the normal authoring path) is preferred; the
# lib\videnc.py script (Python 3 + Pillow + numpy) is the fallback for
# anyone who has Python anyway or wants to modify the encoder.
# videnc.exe is probed in BOTH tool locations: the configured TOOLSDIR
# and the kit's own tools\ (a TOOLSDIR override - e.g. the maintainer's
# CONFIG.local.BAT pointing at the repo toolchain - must not hide the
# kit-slot exe). Python candidates are probed for BOTH Pillow and numpy
# (both are hard dependencies of nxv2enc.py), not mere presence: py -3
# and python can be different installs, and picking one missing either
# package fails mid-encode.
$kitRoot = Split-Path -Parent $PSScriptRoot
$enc = $null
$exeCandidates = @(
    $(if ($env:VIDENC) { $env:VIDENC } else { Join-KitPath @($env:TOOLSDIR, 'vidtools', "videnc$ExeSuffix") }),
    (Join-KitPath @($kitRoot, 'tools', 'vidtools', "videnc$ExeSuffix"))
) | Where-Object { $_ } | Select-Object -Unique
foreach ($exe in $exeCandidates) {
    # >1MB check: a clone made without git-lfs leaves a tiny text
    # POINTER file at this path, not the real (5MB) launcher - skip it
    # and fall through to the Python script rather than "running" text.
    if ((Test-Path -LiteralPath $exe) -and (Get-Item -LiteralPath $exe).Length -gt 1MB) { $enc = @($exe); break }
}
if (-not $enc) {
    $py = Find-Python @('PIL', 'numpy')
    if ($py) { $enc = @($py) + @((Join-Path $PSScriptRoot 'videnc.py')) }
}
if (-not $enc) {
    Write-Host 'ERROR: no encoder for VIDEO\*.mp4 - videnc.exe not found and no Python 3 with Pillow + numpy'
    Write-Host "       Easiest: restore the kit's tools\vidtools\ folder whole - videnc.exe needs its _internal\ (see tools\README.txt)"
    Write-Host '       Or install Python 3 (https://www.python.org/) plus: pip install Pillow numpy'
    exit 1
}

foreach ($item in $plan) {
    $clip = $item.Src
    $vid = $item.Vid
    $desc = ($item.Args -join ' ')
    if (-not $desc) { $desc = 'no options: full 320x256, the encoder chooses the route and rate' }
    if ($item.PerRaw) {
        Write-Host "  $($item.Num3): applying VIDOPTS_$($item.Num3)=$($item.PerRaw)"
    }
    foreach ($note in $item.Aside) { Write-Host "  $($item.Num3): its own $note" }
    foreach ($note in $item.Repeats) { Write-Host "  $($item.Num3): $note" }
    if ($item.Dropped.Count) {
        Write-Host "  $($item.Num3): dropped $($item.Dropped -join ' ') - options of the old compressed format, which the encoder no longer takes; remove them from VIDOPTS / VIDOPTS_$($item.Num3)"
    }
    if ($item.Shape256) {
        Write-Host "  $($item.Num3): shape $($item.Shape256) is not offered compressed - encoding it uncompressed (--direct)"
    }
    Write-Host "  encoding $($clip.Name) -> $([IO.Path]::GetFileName($vid)) ($desc)"
    $encArgs = $item.Args
    & $enc[0] $enc[1..($enc.Length)] $clip.FullName $vid --ffmpeg $ffmpeg @encArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERROR: videnc failed on $($clip.Name)"
        if (Test-Path -LiteralPath $vid) { Remove-Item -LiteralPath $vid -Force }
        if (Test-Path -LiteralPath $item.Sidecar) { Remove-Item -LiteralPath $item.Sidecar -Force }
        exit 1
    }
    [IO.File]::WriteAllText($item.Sidecar, "$($item.Hash) $($item.SrcStamp)", [Text.Encoding]::ASCII)
}
exit 0
