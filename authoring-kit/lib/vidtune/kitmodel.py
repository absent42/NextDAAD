"""Kit discovery and CONFIG.BAT reading for vidtune.

Mirrors lib/video.ps1's reading of the same file - that script is the
authority; on any divergence, video.ps1 wins and this module is wrong.
"""
import hashlib
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .settingsmodel import build_arg_vector, global_conflicts, profile_notes

_SET_RE = re.compile(r'^\s*set\s+"?([A-Za-z0-9_]+)=(.*?)"?\s*$', re.IGNORECASE)

PATH_KEYS = {
    "TOOLSDIR", "GFXDIR", "ARKOSDIR", "CSPECTDIR", "FFMPEGDIR",
    "SJASMPLUSDIR", "NEXTDAWDIR", "VIDTOOLSDIR", "NDRC", "NEXFILE",
    "INTRONEX", "JNEXTDIR", "JNEXT", "JNEXTIMG",
}


def find_kit_root(start):
    # VIDEO\ lives in each game folder now, so lib/video.ps1 marks the kit.
    p = Path(start).resolve()
    for cand in (p, *p.parents):
        if (cand / "CONFIG.BAT").is_file() and (cand / "lib" / "video.ps1").is_file():
            return cand
    return None


def game_paths(kit_root, game_dir, game_cfg=None):
    """(video dir, game .CFG or None, VIDOPTS write target) for a game
    folder, or for the kit root itself in legacy mode."""
    kit_root, game_dir = Path(kit_root), Path(game_dir)
    if game_dir.resolve() == kit_root.resolve():
        return kit_root / "VIDEO", None, kit_root / "CONFIG.local.BAT"
    # vidtune.ps1 passes Resolve-KitGame's CfgFile (named from the .DSF as
    # found on disk); the folder name is only a fallback for direct runs.
    cfg = Path(game_cfg) if game_cfg else game_dir / f"{game_dir.name}.CFG"
    return game_dir / "VIDEO", cfg, cfg


@dataclass
class KitConfig:
    vid_aspect: str = ""
    vid_fps: str = ""
    vid_opts: str = ""
    toolsdir: str = "tools"
    vidtoolsdir: str = ""
    per_clip: dict = field(default_factory=dict)
    # VIDAUTO_NNN: vidtune's marker that Auto was accepted; the build never reads it.
    auto_accepted: dict = field(default_factory=dict)
    vidprofile: str = ""
    ffmpegdir: str = ""


def _read_sets(path, into):
    p = Path(path)
    if not p.is_file():
        return
    # Latin-1 and \r, \n, \r\n breaks only, as kitconfig.ps1's ReadAllLines
    # (str.splitlines would also split on \x85 and other controls).
    with p.open(encoding="latin-1", newline=None) as f:
        lines = f.read().split("\n")
    for line in lines:
        m = _SET_RE.match(line)
        if m:
            # No strip: cmd's SET keeps a leading space after '='; the
            # regex's trailing \s*$ already drops trailing whitespace.
            name = m.group(1).upper()
            value = m.group(2)
            # Non-Windows hosts: a CONFIG written on Windows keeps working.
            if os.name != "nt" and name in PATH_KEYS:
                value = value.replace("\\", "/")
            into[name] = value


_KNOWN_VID = re.compile(r"^(VIDASPECT|VIDFPS|VIDOPTS|VIDPROFILE|VIDTOOLSDIR|VIDENC|VIDROUTE|"
                        r"(VIDOPTS|VIDAUTO|VIDROUTE)_\d{3})$")
_VID_LINE = re.compile(r'^\s*set\s+"?VID', re.IGNORECASE)


def config_warnings(config_path, clip_nums, local_path=None, game_cfg=None):
    """The lines video.ps1 prints before encoding (without its indent): VID
    keys it would ignore, malformed SET lines, duplicates, VIDPROFILE set aside."""
    if local_path is None:
        local_path = Path(config_path).with_name("CONFIG.local.BAT")
    files = [config_path] + ([game_cfg] if game_cfg is not None else []) + [local_path]
    merged = {}
    for f in files:
        _read_sets(f, merged)
    out = []
    for f in files:
        p = Path(f)
        if not p.is_file():
            continue
        count, dup_done = {}, set()
        text = p.read_bytes().decode("latin-1").replace("\r\n", "\n").replace("\r", "\n")
        for line_no, line in enumerate(text.split("\n"), 1):
            if not _VID_LINE.match(line):
                continue
            m = _SET_RE.match(line)
            if not m:
                out.append(f"warning: {p.name} line {line_no} is not read: '{line.strip()}' - "
                           f"write it as SET NAME=value, with no space before the =")
                continue
            name = m.group(1).upper()
            count[name] = count.get(name, 0) + 1
            # the config reader takes values as written: %NAME% is not expanded
            ref = re.search(r"%[A-Za-z0-9_]+%", m.group(2))
            if ref:
                out.append(f"warning: {name} in {p.name} uses {ref.group(0)}, which the build does "
                           f"not expand - it is read as written, '{m.group(2)}'; write the whole "
                           f"value out on one SET line")
            elif count[name] >= 2 and name not in dup_done:
                dup_done.add(name)
                used = merged.get(name, "")
                used = f"'{used}'" if used else "blank"
                out.append(f"warning: {name} is set more than once in {p.name}; the build uses "
                           f"the last value set, {used}")
            if count[name] > 1:
                continue
            per = re.fullmatch(r"(VIDOPTS|VIDAUTO)_(\d{3})", name)
            if not _KNOWN_VID.match(name):
                hint = (" - options for one clip go in VIDOPTS_NNN, NNN its three-digit number"
                        if re.search(r"_\d+$", name) else "")
                out.append(f"warning: {name} (in {p.name}) is not a video setting the build "
                           f"reads; it is ignored{hint}")
            elif per and m.group(2) and per.group(2) not in clip_nums:
                n = per.group(2)
                out.append(f"warning: {name} (in {p.name}) is for clip {n}, but VIDEO has no "
                           f"{n}.mp4 or .mkv; it is ignored")
    aspect, profile = merged.get("VIDASPECT", ""), merged.get("VIDPROFILE", "")
    fps = merged.get("VIDFPS", "")
    if aspect and profile:
        out.append(f"note: VIDPROFILE={profile} is set aside: VIDASPECT={aspect} sets the shape; "
                   f"remove VIDPROFILE (deprecated)")
    prof = profile_notes(aspect, fps, profile)
    out += prof
    if prof and prof[0].startswith("ERROR"):
        return out      # the build stops at an unknown VIDPROFILE
    out += ["note: " + n for n in global_conflicts(aspect, fps, merged.get("VIDOPTS", ""), profile)]
    return out


def parse_config(config_path, local_path=None, game_cfg=None):
    # Last-wins within and across files, as cmd's SET is. lib/kitconfig.ps1
    # implements the same grammar; tests/kitconfig-selftest.ps1 pins it.
    # Layers: CONFIG.BAT, game_cfg (GAME dropped), CONFIG.local.BAT.
    vals = {}
    _read_sets(config_path, vals)
    if game_cfg is not None:
        game = {}
        _read_sets(game_cfg, game)
        game.pop("GAME", None)
        vals.update(game)
    if local_path is None:
        local_path = Path(config_path).with_name("CONFIG.local.BAT")
    _read_sets(local_path, vals)
    cfg = KitConfig()
    for name, value in vals.items():
        if name == "VIDASPECT":
            cfg.vid_aspect = value
        elif name == "VIDFPS":
            cfg.vid_fps = value
        elif name == "VIDOPTS":
            cfg.vid_opts = value
        elif name == "TOOLSDIR":
            cfg.toolsdir = value or "tools"
        elif name == "VIDTOOLSDIR":
            cfg.vidtoolsdir = value
        elif name == "FFMPEGDIR":
            cfg.ffmpegdir = value
        elif name == "VIDPROFILE":
            cfg.vidprofile = value
        elif name.startswith("VIDOPTS_"):
            suffix = name[len("VIDOPTS_"):]
            if suffix.isdigit() and len(suffix) == 3:
                if value:
                    cfg.per_clip[suffix] = value
                else:
                    cfg.per_clip.pop(suffix, None)   # SET X= deletes, as cmd
        elif name.startswith("VIDAUTO_"):
            suffix = name[len("VIDAUTO_"):]
            if suffix.isdigit() and len(suffix) == 3 and value:
                cfg.auto_accepted[suffix] = value
    # VIDROUTE_NNN (vidtune 0.12) marked kit defaults chosen, written only with
    # no options: read as VIDAUTO_NNN; the next save of the clip removes it.
    for name, value in vals.items():
        suffix = name[len("VIDROUTE_"):]
        if name.startswith("VIDROUTE_") and suffix.isdigit() and len(suffix) == 3 and value \
                and suffix not in cfg.per_clip:
            cfg.auto_accepted.setdefault(suffix, "accepted")
    return cfg


@dataclass
class Clip:
    num3: str
    mp4: Path
    vid: Path
    sidecar: Path


def list_clips(src_root):
    # src_root holds VIDEO\: the game folder, or the kit root in legacy mode.
    clips = []
    video = Path(src_root, "VIDEO")
    sources = sorted(list(video.glob("*.mp4")) + list(video.glob("*.mkv")))
    for mp4 in sources:
        if not mp4.stem.isdigit():
            continue
        vid = mp4.with_suffix(".vid")
        clips.append(Clip(f"{int(mp4.stem):03d}", mp4, vid,
                          Path(str(vid) + ".args")))
    clips.sort(key=lambda c: c.num3)
    return clips


def source_conflicts(clips):
    """{clip number: video.ps1's refusal line} for a number with more than one source; a
    .vid of a source's number counts unless it is that source's own encode (same name,
    sidecar). vidtune refuses to write a clip so named."""
    by_num = {}
    own = set()
    for c in clips:
        by_num.setdefault(c.num3, []).append(c.mp4.name)
        if c.sidecar.is_file():
            own.add(c.vid.name.upper())
    if clips:
        for v in sorted(clips[0].mp4.parent.iterdir()):
            if v.is_file() and v.suffix.lower() == ".vid" and v.stem.isdigit() \
                    and v.name.upper() not in own and f"{int(v.stem):03d}" in by_num:
                by_num[f"{int(v.stem):03d}"].append(v.name)
    out = {}
    for num, names in sorted(by_num.items()):
        if len(names) < 2:
            continue
        names = sorted(names, key=str.upper)
        vids = [n for n in names if n.lower().endswith(".vid")]
        srcs = [n for n in names if not n.lower().endswith(".vid")]
        if len(names) == 2 and len(vids) == 1 and Path(vids[0]).stem.upper() == Path(srcs[0]).stem.upper():
            # the source's own name: an encode that lost its sidecar, or a hand-made clip
            out[num] = (f"ERROR: clip {num}: {vids[0]} beside {srcs[0]} has no build record "
                        f"({vids[0]}.args) - delete {vids[0]} if the build made it, or remove "
                        f"{srcs[0]} to keep a hand-made clip")
        else:
            out[num] = (f"ERROR: clip {num} has more than one source in VIDEO "
                        f"({', '.join(names[:-1])} and {names[-1]}) - keep one of them")
    return out


def duplicate_sources(clips):
    """video.ps1's refusal lines for clip numbers with more than one source."""
    return [line for _num, line in sorted(source_conflicts(clips).items())]


_STAMP_RE = re.compile(r"^\$encoderGeneration = '([A-Za-z0-9]+)'", re.MULTILINE)


def read_generation_stamp(kit_root):
    ps1 = Path(kit_root, "lib", "video.ps1")
    if not ps1.is_file():
        return None
    m = _STAMP_RE.search(ps1.read_text(errors="replace"))
    return m.group(1) if m else None


def arg_hash(stamp, args):
    joined = " ".join([stamp] + list(args))
    return hashlib.md5(joined.encode("utf-8")).hexdigest()[:8]


def source_stamp(path):
    """The source's size as video.ps1 records it (file times do not survive a clone)."""
    return str(Path(path).stat().st_size)


def clip_state(clip, cfg, stamp):
    """(tuned, stale) as video.ps1 decides it: a sidecar "hash size" must match
    the source; a hash-only sidecar (earlier kits) matches on the hash."""
    tuned = clip.num3 in cfg.per_clip
    if stamp is None or not clip.vid.is_file():
        return tuned, True
    if clip.vid.stat().st_mtime < clip.mp4.stat().st_mtime:
        return tuned, True
    if not clip.sidecar.is_file():
        return tuned, True
    want = arg_hash(stamp, build_arg_vector(cfg, clip.num3))
    have = clip.sidecar.read_text(errors="replace").split()
    if not have or have[0] != want:
        return tuned, True
    return tuned, len(have) > 1 and have[1] != source_stamp(clip.mp4)
