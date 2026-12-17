#!/usr/bin/env python3
"""
Movieola AI — Universal Multi-Clip Assembly Engine
Monta 1 o N file (video parlati, video muti, B-roll, immagini, voiceover, musica)
in qualsiasi formato (16:9, 9:16, 1:1, 4:5, auto), in modalità automatica,
A-roll + B-roll o guidata da un piano JSON (edit-plan.json) creato da un agente AI.
Richiede solo Python 3 stdlib + FFmpeg/ffprobe.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

CANVAS_MAP = {
    "16:9": (1920, 1080),
    "9:16": (1080, 1920),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
}

PACING_DEFAULTS = {
    "calm": {"img_dur": 4.5, "broll_dur": 4.0, "fade": 0.45},
    "balanced": {"img_dur": 3.2, "broll_dur": 3.0, "fade": 0.30},
    "dynamic": {"img_dur": 2.0, "broll_dur": 2.0, "fade": 0.20},
}


def run_cmd(cmd: list[str], capture: bool = False) -> subprocess.CompletedProcess[str]:
    if capture:
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return subprocess.run(cmd, text=True)


def probe(path: str) -> dict[str, Any]:
    res = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            path,
        ],
        capture=True,
    )
    if res.returncode != 0:
        return {"duration": 0.0, "width": 0, "height": 0, "has_video": False, "has_audio": False}
    try:
        data = json.loads(res.stdout)
    except Exception:
        return {"duration": 0.0, "width": 0, "height": 0, "has_video": False, "has_audio": False}
    streams = data.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur = float(data.get("format", {}).get("duration") or (v or {}).get("duration") or 0.0)
    w = int(v.get("width") or 0) if v else 0
    h = int(v.get("height") or 0) if v else 0
    if v and w and h:
        rot = 0
        tags = v.get("tags") or {}
        if "rotate" in tags:
            try:
                rot = int(float(tags["rotate"]))
            except Exception:
                rot = 0
        else:
            for sd in v.get("side_data_list") or []:
                if "rotation" in sd:
                    try:
                        rot = int(float(sd["rotation"]))
                        break
                    except Exception:
                        pass
        if abs(rot) % 180 == 90:
            w, h = h, w
    return {
        "duration": dur,
        "width": w,
        "height": h,
        "has_video": v is not None,
        "has_audio": a is not None,
    }


def classify_kind(path: str) -> str:
    ext = Path(path).suffix.lower()
    if ext in AUDIO_EXTS:
        return "audio"
    if ext in IMAGE_EXTS:
        return "image"
    return "video"


def infer_canvas(orientation: str, first_video_meta: dict[str, Any] | None) -> tuple[int, int]:
    if orientation in CANVAS_MAP:
        return CANVAS_MAP[orientation]
    if first_video_meta and first_video_meta.get("width") and first_video_meta.get("height"):
        w, h = first_video_meta["width"], first_video_meta["height"]
        r = w / h
        if abs(r - 16 / 9) < 0.18:
            return CANVAS_MAP["16:9"]
        if abs(r - 9 / 16) < 0.15:
            return CANVAS_MAP["9:16"]
        if abs(r - 1.0) < 0.12:
            return CANVAS_MAP["1:1"]
        if abs(r - 4 / 5) < 0.10:
            return CANVAS_MAP["4:5"]
        # Ensure even dimensions capped at 1920
        scale = min(1.0, 1920.0 / max(w, h))
        tw = max(2, int(round((w * scale) / 2) * 2))
        th = max(2, int(round((h * scale) / 2) * 2))
        return (tw, th)
    return CANVAS_MAP["16:9"]


def collect_project_assets(project_dir: Path, explicit_inputs: list[str]) -> list[dict[str, Any]]:
    assets: list[dict[str, Any]] = []
    if explicit_inputs:
        for idx, p in enumerate(explicit_inputs):
            if os.path.isfile(p):
                kind = classify_kind(p)
                role = "music" if kind == "audio" else ("image" if kind == "image" else "main")
                assets.append({"path": os.path.abspath(p), "role": role, "kind": kind, "order": idx})
        return assets

    meta_file = project_dir / "project.json"
    if meta_file.is_file():
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            raw_assets = meta.get("assets") or []
            for idx, a in enumerate(sorted(raw_assets, key=lambda x: x.get("order", 0))):
                p = a.get("path", "")
                if p and os.path.isfile(p):
                    assets.append(
                        {
                            "path": p,
                            "role": a.get("role") or "main",
                            "kind": a.get("kind") or classify_kind(p),
                            "order": idx,
                            "name": a.get("name") or os.path.basename(p),
                        }
                    )
        except Exception as exc:
            print(f"[WARN] Impossibile leggere project.json: {exc}", flush=True)

    if not assets:
        # Fallback: scan media/ then root raw.*
        media_dir = project_dir / "media"
        candidates: list[Path] = []
        if media_dir.is_dir():
            candidates.extend(sorted(p for p in media_dir.iterdir() if p.is_file()))
        for p in sorted(project_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in VIDEO_EXTS:
                candidates.append(p)
        for idx, p in enumerate(candidates):
            ext = p.suffix.lower()
            if ext not in VIDEO_EXTS | AUDIO_EXTS | IMAGE_EXTS:
                continue
            kind = classify_kind(str(p))
            role = "music" if kind == "audio" else ("image" if kind == "image" else "main")
            assets.append({"path": str(p), "role": role, "kind": kind, "order": idx, "name": p.name})

    return assets


def normalize_segment(
    src: str,
    kind: str,
    out_mp4: str,
    width: int,
    height: int,
    fps: int,
    start: float | None = None,
    duration: float | None = None,
    mute: bool = False,
) -> float:
    """Renders one visual segment (video or image) into uniform H.264 + AAC 48kHz stereo."""
    vf_scale = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1,fps={fps},format=yuv420p"
    )

    if kind == "image":
        seg_dur = max(1.0, float(duration or 3.2))
        frames = max(1, int(round(seg_dur * fps)))
        # Subtle slow zoom-in on still images so they feel alive
        vf_img = (
            f"scale={int(width * 1.15)}:{int(height * 1.15)}:force_original_aspect_ratio=increase,"
            f"crop={int(width * 1.15)}:{int(height * 1.15)},"
            f"zoompan=z='min(zoom+0.0008,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps},"
            f"setsar=1,format=yuv420p"
        )
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-loop",
            "1",
            "-t",
            f"{seg_dur:.3f}",
            "-i",
            src,
            "-f",
            "lavfi",
            "-t",
            f"{seg_dur:.3f}",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=48000",
            "-vf",
            vf_img,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-shortest",
            out_mp4,
        ]
        res = run_cmd(cmd, capture=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg immagine fallito su {src}: {res.stderr[-300:]}")
        return seg_dur

    info = probe(src)
    total_dur = max(0.5, info["duration"])
    st = max(0.0, float(start or 0.0))
    if duration is not None:
        seg_dur = max(0.4, min(float(duration), max(0.4, total_dur - st)))
    else:
        seg_dur = max(0.4, total_dur - st)

    has_audio = info["has_audio"] and not mute
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if st > 0.01:
        cmd += ["-ss", f"{st:.3f}"]
    cmd += ["-t", f"{seg_dur:.3f}", "-i", src]
    if not has_audio:
        cmd += ["-f", "lavfi", "-t", f"{seg_dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]

    cmd += ["-vf", vf_scale, "-map", "0:v:0", "-map", "0:a:0" if has_audio else "1:a:0"]
    cmd += [
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-shortest",
        out_mp4,
    ]
    res = run_cmd(cmd, capture=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg video fallito su {src}: {res.stderr[-300:]}")
    return probe(out_mp4)["duration"] or seg_dur


def concat_segments(
    segments: list[tuple[str, float]],
    out_mp4: str,
    transition: str,
    fade_dur: float,
    crf: int,
) -> float:
    if len(segments) == 1:
        shutil.copyfile(segments[0][0], out_mp4)
        return segments[0][1]

    if transition == "fade" and len(segments) <= 24:
        # Build xfade + acrossfade filtergraph
        cmd = ["ffmpeg", "-v", "error", "-y"]
        for path, _ in segments:
            cmd += ["-i", path]

        v_filters: list[str] = []
        a_filters: list[str] = []
        offset = max(0.1, segments[0][1] - fade_dur)
        last_v = "0:v"
        last_a = "0:a"
        total = segments[0][1]

        for i in range(1, len(segments)):
            dur_i = segments[i][1]
            eff_fade = min(fade_dur, max(0.08, min(segments[i - 1][1], dur_i) * 0.35))
            v_out = f"v{i}"
            a_out = f"a{i}"
            v_filters.append(f"[{last_v}][{i}:v]xfade=transition=fade:duration={eff_fade:.3f}:offset={offset:.3f}[{v_out}]")
            a_filters.append(f"[{last_a}][{i}:a]acrossfade=d={eff_fade:.3f}:c1=tri:c2=tri[{a_out}]")
            total = offset + dur_i
            offset = max(0.1, total - fade_dur)
            last_v = v_out
            last_a = a_out

        fc = ";".join(v_filters + a_filters)
        cmd += [
            "-filter_complex",
            fc,
            "-map",
            f"[{last_v}]",
            "-map",
            f"[{last_a}]",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-movflags",
            "+faststart",
            out_mp4,
        ]
        res = run_cmd(cmd, capture=True)
        if res.returncode == 0:
            return probe(out_mp4)["duration"] or total
        print(f"[WARN] xfade fallback a taglio netto: {res.stderr[-200:]}", flush=True)

    # Clean concat demuxer (fast, zero sync drift, supports any number of clips)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
        for path, _ in segments:
            safe = path.replace("\\", "/").replace("'", "'\\''")
            tf.write(f"file '{safe}'\n")
        list_path = tf.name

    try:
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            list_path,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-movflags",
            "+faststart",
            out_mp4,
        ]
        res = run_cmd(cmd, capture=True)
        if res.returncode != 0:
            raise RuntimeError(f"Concat FFmpeg fallito: {res.stderr[-300:]}")
        return probe(out_mp4)["duration"] or sum(d for _, d in segments)
    finally:
        try:
            os.remove(list_path)
        except OSError:
            pass


def overlay_broll_on_main(
    main_mp4: str,
    main_dur: float,
    broll_segments: list[tuple[str, float]],
    out_mp4: str,
    crf: int,
) -> float:
    """Interleaves B-roll video cutaways over main A-roll while preserving main audio continuously."""
    if not broll_segments or main_dur < 3.0:
        shutil.copyfile(main_mp4, out_mp4)
        return main_dur

    # Distribute B-roll cutaways smoothly starting after 2.5s and ending 2.0s before the end
    usable_start = min(2.5, main_dur * 0.15)
    usable_end = max(usable_start + 1.0, main_dur - min(2.0, main_dur * 0.12))
    span = usable_end - usable_start
    count = len(broll_segments)
    slot = span / max(1, count)

    cmd = ["ffmpeg", "-v", "error", "-y", "-i", main_mp4]
    filters: list[str] = []
    last_v = "0:v"

    placed = 0
    for idx, (b_path, b_dur) in enumerate(broll_segments):
        start_at = usable_start + idx * slot
        clip_len = min(b_dur, max(1.2, slot * 0.65))
        end_at = min(usable_end, start_at + clip_len)
        if end_at - start_at < 0.8:
            continue
        in_idx = placed + 1
        cmd += ["-i", b_path]
        shifted = f"br{in_idx}"
        out_v = f"ov{in_idx}"
        filters.append(f"[{in_idx}:v]setpts=PTS-STARTPTS+{start_at:.3f}/TB[{shifted}]")
        filters.append(
            f"[{last_v}][{shifted}]overlay=0:0:enable='between(t,{start_at:.3f},{end_at:.3f})':eof_action=pass[{out_v}]"
        )
        last_v = out_v
        placed += 1

    if placed == 0:
        shutil.copyfile(main_mp4, out_mp4)
        return main_dur

    cmd += [
        "-filter_complex",
        ";".join(filters),
        "-map",
        f"[{last_v}]",
        "-map",
        "0:a:0",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        out_mp4,
    ]
    res = run_cmd(cmd, capture=True)
    if res.returncode != 0:
        print(f"[WARN] Overlay B-roll fallito ({res.stderr[-200:]}), mantengo traccia principale.", flush=True)
        shutil.copyfile(main_mp4, out_mp4)
        return main_dur
    return probe(out_mp4)["duration"] or main_dur


def mix_audio_and_brand(
    video_mp4: str,
    total_dur: float,
    voiceover_path: str | None,
    music_path: str | None,
    music_db: float,
    target_lufs: float,
    brand_mark: str | None,
    out_mp4: str,
    crf: int,
) -> None:
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", video_mp4]
    in_count = 1
    vo_idx = None
    mus_idx = None
    bug_idx = None

    if voiceover_path and os.path.isfile(voiceover_path):
        cmd += ["-i", voiceover_path]
        vo_idx = in_count
        in_count += 1

    if music_path and os.path.isfile(music_path):
        cmd += ["-stream_loop", "-1", "-t", f"{total_dur:.3f}", "-i", music_path]
        mus_idx = in_count
        in_count += 1

    if brand_mark and os.path.isfile(brand_mark):
        cmd += ["-i", brand_mark]
        bug_idx = in_count
        in_count += 1

    v_map = "0:v:0"
    a_map = "0:a:0"
    fc: list[str] = []

    if bug_idx is not None:
        fc.append(f"[{bug_idx}:v]scale=iw*min(1\\,120/iw):-1,format=rgba,colorchannelmixer=aa=0.9[bug]")
        fc.append(f"[0:v][bug]overlay=W-w-36:36[vfinal]")
        v_map = "[vfinal]"

    fade_start = max(0.0, total_dur - 1.4)
    if vo_idx is not None and mus_idx is not None:
        fc.append(f"[0:a]volume=0.85[a0]")
        fc.append(f"[{vo_idx}:a]aresample=48000,aformat=channel_layouts=stereo[avo]")
        fc.append(
            f"[{mus_idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume={music_db}dB,"
            f"afade=t=out:st={fade_start:.2f}:d=1.3[amus]"
        )
        fc.append(f"[a0][avo][amus]amix=inputs=3:duration=first:normalize=0,loudnorm=I={target_lufs}:TP=-1.5:LRA=9[afinal]")
        a_map = "[afinal]"
    elif vo_idx is not None:
        fc.append(f"[0:a]volume=0.65[a0]")
        fc.append(f"[{vo_idx}:a]aresample=48000,aformat=channel_layouts=stereo[avo]")
        fc.append(f"[a0][avo]amix=inputs=2:duration=first:normalize=0,loudnorm=I={target_lufs}:TP=-1.5:LRA=9[afinal]")
        a_map = "[afinal]"
    elif mus_idx is not None:
        fc.append(
            f"[{mus_idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume={music_db}dB,"
            f"afade=t=out:st={fade_start:.2f}:d=1.3[amus]"
        )
        fc.append(f"[0:a][amus]amix=inputs=2:duration=first:normalize=0,loudnorm=I={target_lufs}:TP=-1.5:LRA=9[afinal]")
        a_map = "[afinal]"
    else:
        fc.append(f"[0:a]loudnorm=I={target_lufs}:TP=-1.5:LRA=9[afinal]")
        a_map = "[afinal]"

    if fc:
        cmd += ["-filter_complex", ";".join(fc)]
    cmd += [
        "-map",
        v_map,
        "-map",
        a_map,
        "-c:v",
        "libx264" if bug_idx is not None else "copy",
    ]
    if bug_idx is not None:
        cmd += ["-preset", "fast", "-crf", str(crf), "-pix_fmt", "yuv420p"]
    cmd += ["-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out_mp4]

    res = run_cmd(cmd, capture=True)
    if res.returncode != 0:
        print(f"[WARN] Audio/brand post-mix fallback ({res.stderr[-220:]}): copio master diretto.", flush=True)
        shutil.copyfile(video_mp4, out_mp4)


def build_atempo_chain(speed: float) -> str:
    """Builds a valid FFmpeg atempo filter chain for any speed in [0.25, 4.0]."""
    s = max(0.25, min(4.0, float(speed or 1.0)))
    if abs(s - 1.0) < 0.005:
        return ""
    parts: list[str] = []
    while s > 2.0:
        parts.append("atempo=2.0")
        s /= 2.0
    while s < 0.5:
        parts.append("atempo=0.5")
        s /= 0.5
    parts.append(f"atempo={s:.4f}")
    return ",".join(parts)


def render_nle_gap(out_mp4: str, width: int, height: int, fps: int, duration: float, bg_color: str = "#000000") -> float:
    dur = max(0.05, float(duration))
    color_hex = (bg_color or "#000000").lstrip("#")
    if len(color_hex) != 6:
        color_hex = "000000"
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-t", f"{dur:.3f}", "-i", f"color=c=0x{color_hex}:s={width}x{height}:r={fps}",
        "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        out_mp4,
    ]
    run_cmd(cmd, capture=True)
    return dur


def render_nle_visual_clip(
    clip: dict[str, Any],
    out_mp4: str,
    width: int,
    height: int,
    fps: int,
    bg_color: str = "#000000",
) -> float:
    """Renders a single NLE V1 clip (video or image) honoring trim, speed, fit, Ken Burns, transform, color & audio."""
    src = clip.get("path") or ""
    kind = clip.get("kind") or classify_kind(src)
    speed = max(0.25, min(4.0, float(clip.get("speed") or 1.0)))
    src_in = max(0.0, float(clip.get("sourceIn") or 0.0))
    src_out = float(clip.get("sourceOut") or 0.0)
    dur_override = float(clip.get("duration") or 0.0)
    fit = clip.get("fit") or "cover"
    ken_burns = clip.get("kenBurns") or ("zoom-in" if kind == "image" else "none")
    scale_pct = max(0.2, min(3.0, float(clip.get("scale") or 1.0)))
    pos_x = max(-100.0, min(100.0, float(clip.get("posX") or 0.0)))
    pos_y = max(-100.0, min(100.0, float(clip.get("posY") or 0.0)))
    rotation = float(clip.get("rotation") or 0.0)
    flip_h = bool(clip.get("flipH", False))
    flip_v = bool(clip.get("flipV", False))
    brightness = max(-0.5, min(0.5, float(clip.get("brightness") or 0.0)))
    contrast = max(0.5, min(2.0, float(clip.get("contrast") if clip.get("contrast") is not None else 1.0)))
    saturation = max(0.0, min(2.5, float(clip.get("saturation") if clip.get("saturation") is not None else 1.0)))
    muted = bool(clip.get("muted", False))
    vol_db = float(clip.get("volumeDb") if clip.get("volumeDb") is not None else 0.0)
    fade_in = max(0.0, float(clip.get("fadeInSec") or 0.0))
    fade_out = max(0.0, float(clip.get("fadeOutSec") or 0.0))
    color_hex = (bg_color or "#000000").lstrip("#")
    if len(color_hex) != 6:
        color_hex = "000000"

    # Build post-fit transform + color filters
    post_filters: list[str] = []
    if flip_h:
        post_filters.append("hflip")
    if flip_v:
        post_filters.append("vflip")
    if abs(rotation) > 0.1:
        rad = rotation * math.pi / 180.0
        post_filters.append(f"rotate={rad:.5f}:ow={width}:oh={height}:c=0x{color_hex}")
    if abs(scale_pct - 1.0) > 0.01 or abs(pos_x) > 0.2 or abs(pos_y) > 0.2:
        sw = max(2, int(round((width * scale_pct) / 2) * 2))
        sh = max(2, int(round((height * scale_pct) / 2) * 2))
        ox = int(round((pos_x / 100.0) * (width * 0.5)))
        oy = int(round((pos_y / 100.0) * (height * 0.5)))
        if scale_pct >= 1.0:
            cx = max(0, min(sw - width, (sw - width) // 2 - ox))
            cy = max(0, min(sh - height, (sh - height) // 2 - oy))
            post_filters.append(f"scale={sw}:{sh},crop={width}:{height}:{cx}:{cy}")
        else:
            px = max(0, min(width - sw, (width - sw) // 2 + ox))
            py = max(0, min(height - sh, (height - sh) // 2 + oy))
            post_filters.append(f"scale={sw}:{sh},pad={width}:{height}:{px}:{py}:0x{color_hex}")
    if abs(brightness) > 0.005 or abs(contrast - 1.0) > 0.005 or abs(saturation - 1.0) > 0.005:
        post_filters.append(f"eq=brightness={brightness:.3f}:contrast={contrast:.3f}:saturation={saturation:.3f}")
    post_str = ("," + ",".join(post_filters)) if post_filters else ""

    if kind == "image":
        seg_dur = max(0.3, dur_override or (src_out - src_in) or 3.5)
        frames = max(1, int(round(seg_dur * fps)))

        if ken_burns != "none":
            z_expr = "1.0"
            x_expr = "iw/2-(iw/zoom/2)"
            y_expr = "ih/2-(ih/zoom/2)"
            if ken_burns == "zoom-in":
                z_expr = f"min(1.0+0.14*(on/{frames}),1.16)"
            elif ken_burns == "zoom-out":
                z_expr = f"max(1.16-0.14*(on/{frames}),1.0)"
            elif ken_burns == "pan-left":
                z_expr = "1.14"
                x_expr = f"(iw-iw/zoom)*(on/{frames})"
            elif ken_burns == "pan-right":
                z_expr = "1.14"
                x_expr = f"(iw-iw/zoom)*(1.0-on/{frames})"
            pre_w = int(round((width * 1.2) / 2) * 2)
            pre_h = int(round((height * 1.2) / 2) * 2)
            if fit == "contain":
                base_vf = f"scale={pre_w}:{pre_h}:force_original_aspect_ratio=decrease,pad={pre_w}:{pre_h}:(ow-iw)/2:(oh-ih)/2:0x{color_hex}"
            else:
                base_vf = f"scale={pre_w}:{pre_h}:force_original_aspect_ratio=increase,crop={pre_w}:{pre_h}"
            vf = f"{base_vf},zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={width}x{height}:fps={fps}{post_str},setsar=1,format=yuv420p"
            cmd = [
                "ffmpeg", "-v", "error", "-y",
                "-loop", "1", "-t", f"{seg_dur:.3f}", "-i", src,
                "-f", "lavfi", "-t", f"{seg_dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                "-vf", vf,
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                out_mp4,
            ]
        elif fit == "blur-bg":
            fc = (
                f"[0:v]split=2[bg][fg];"
                f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},boxblur=24:4[bgb];"
                f"[fg]scale={width}:{height}:force_original_aspect_ratio=decrease[fgs];"
                f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,fps={fps}{post_str},setsar=1,format=yuv420p[vout]"
            )
            cmd = [
                "ffmpeg", "-v", "error", "-y",
                "-loop", "1", "-t", f"{seg_dur:.3f}", "-i", src,
                "-f", "lavfi", "-t", f"{seg_dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                "-filter_complex", fc,
                "-map", "[vout]", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                out_mp4,
            ]
        else:
            if fit == "contain":
                base_vf = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:0x{color_hex}"
            else:
                base_vf = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
            vf = f"{base_vf},fps={fps}{post_str},setsar=1,format=yuv420p"
            cmd = [
                "ffmpeg", "-v", "error", "-y",
                "-loop", "1", "-t", f"{seg_dur:.3f}", "-i", src,
                "-f", "lavfi", "-t", f"{seg_dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                "-vf", vf,
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                out_mp4,
            ]
        res = run_cmd(cmd, capture=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg NLE image failed for {src}: {res.stderr[-300:]}")
        return seg_dur

    # Video clip
    meta = probe(src)
    src_dur = meta["duration"] or 5.0
    eff_out = src_out if src_out > src_in + 0.05 else src_dur
    raw_span = max(0.1, min(src_dur - src_in, eff_out - src_in))
    out_dur = max(0.1, raw_span / speed)

    pts_filter = f"setpts=(PTS-STARTPTS)/{speed:.4f}," if abs(speed - 1.0) > 0.005 else "setpts=PTS-STARTPTS,"
    has_audio = meta["has_audio"] and not muted

    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{src_in:.3f}", "-t", f"{raw_span:.3f}", "-i", src]
    if not has_audio:
        cmd += ["-f", "lavfi", "-t", f"{out_dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]

    if fit == "blur-bg":
        fc_v = (
            f"[0:v]{pts_filter}split=2[bg][fg];"
            f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},boxblur=24:4[bgb];"
            f"[fg]scale={width}:{height}:force_original_aspect_ratio=decrease[fgs];"
            f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,fps={fps}{post_str},setsar=1,format=yuv420p[vout]"
        )
    elif fit == "contain":
        fc_v = f"[0:v]{pts_filter}scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:0x{color_hex},fps={fps}{post_str},setsar=1,format=yuv420p[vout]"
    else:
        fc_v = f"[0:v]{pts_filter}scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps}{post_str},setsar=1,format=yuv420p[vout]"

    if has_audio:
        a_parts: list[str] = ["asetpts=PTS-STARTPTS"]
        at = build_atempo_chain(speed)
        if at:
            a_parts.append(at)
        if abs(vol_db) > 0.1:
            a_parts.append(f"volume={vol_db:.1f}dB")
        if fade_in > 0.02:
            a_parts.append(f"afade=t=in:st=0:d={min(fade_in, out_dur * 0.45):.3f}")
        if fade_out > 0.02:
            a_parts.append(f"afade=t=out:st={max(0.0, out_dur - fade_out):.3f}:d={min(fade_out, out_dur * 0.45):.3f}")
        a_parts.append("aresample=48000")
        fc = f"{fc_v};[0:a]{','.join(a_parts)}[aout]"
        cmd += ["-filter_complex", fc, "-map", "[vout]", "-map", "[aout]"]
    else:
        cmd += ["-filter_complex", fc_v, "-map", "[vout]", "-map", "1:a:0"]

    cmd += [
        "-t", f"{out_dur:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        out_mp4,
    ]
    res = run_cmd(cmd, capture=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg NLE video failed for {src}: {res.stderr[-300:]}")
    return out_dur


def render_from_nle_timeline(
    timeline_data: dict[str, Any],
    tmp: str,
    width: int,
    height: int,
    fps: int,
    crf: int,
    target_lufs: float,
    brand_mark: str | None,
    out_mp4: str,
) -> float:
    """Renders a complete multi-track NleTimelineState (V1 sequential, V2 overlays, A1/A2 audio mix)."""
    clips = [c for c in (timeline_data.get("clips") or []) if c.get("path") and os.path.isfile(c["path"])]
    bg_color = timeline_data.get("bgColor") or "#000000"

    v1_clips = sorted([c for c in clips if c.get("track") == "V1"], key=lambda c: float(c.get("timelineStart") or 0.0))
    v2_clips = sorted([c for c in clips if c.get("track") == "V2"], key=lambda c: float(c.get("timelineStart") or 0.0))
    audio_clips = [c for c in clips if c.get("track") in ("A1", "A2") and not bool(c.get("muted", False))]

    if not v1_clips and not v2_clips:
        raise RuntimeError("La timeline non contiene nessuna clip video o immagine su V1/V2.")

    # 1. Build V1 sequential stream (respecting timelineStart gaps + per-clip transitions)
    v1_segs: list[tuple[str, float, str, float]] = []
    cursor = 0.0
    for idx, c in enumerate(v1_clips):
        t_start = max(0.0, float(c.get("timelineStart") or 0.0))
        if t_start > cursor + 0.08:
            gap_out = os.path.join(tmp, f"nle-gap-{idx:03d}.mp4")
            gap_d = render_nle_gap(gap_out, width, height, fps, t_start - cursor, bg_color)
            v1_segs.append((gap_out, gap_d, "none", 0.0))
            cursor += gap_d
        seg_out = os.path.join(tmp, f"nle-v1-{idx:03d}.mp4")
        print(f"[INFO] V1 clip {idx + 1}/{len(v1_clips)}: {os.path.basename(c['path'])}", flush=True)
        d = render_nle_visual_clip(c, seg_out, width, height, fps, bg_color)
        tr = c.get("transitionIn") or "none"
        if tr not in ("fade", "slide"):
            tr = "none"  # valori sconosciuti (es. "cut"): taglio netto, la durata resta quella della timeline
        tr_d = float(c.get("transitionDur") or 0.35)
        v1_segs.append((seg_out, d, tr, tr_d))
        cursor += d

    if not v1_segs:
        # Only V2 overlays exist -> create base canvas duration covering all V2 clips
        max_end = max(float(c.get("timelineStart") or 0.0) + float(c.get("duration") or 3.0) for c in v2_clips)
        base_out = os.path.join(tmp, "nle-base-gap.mp4")
        render_nle_gap(base_out, width, height, fps, max_end, bg_color)
        v1_segs.append((base_out, max_end, "none", 0.0))

    # Concatenate V1 (with optional xfade when any clip has transitionIn != none)
    base_video = os.path.join(tmp, "nle-v1-master.mp4")
    has_tr = any(tr != "none" for (_, _, tr, _) in v1_segs[1:])
    if len(v1_segs) == 1:
        shutil.copyfile(v1_segs[0][0], base_video)
        total_dur = v1_segs[0][1]
    elif not has_tr:
        total_dur = concat_segments([(p, d) for (p, d, _, _) in v1_segs], base_video, "cut", 0.0, crf)
    else:
        # Pairwise / chained xfade supporting per-clip transition type
        cmd = ["ffmpeg", "-v", "error", "-y"]
        for p, _, _, _ in v1_segs:
            cmd += ["-i", p]
        fc_parts: list[str] = []
        cur_v, cur_a = "[0:v]", "[0:a]"
        offset = v1_segs[0][1]
        for idx in range(1, len(v1_segs)):
            _, seg_d, tr, tr_d = v1_segs[idx]
            eff_fade = min(max(0.05, tr_d), v1_segs[idx - 1][1] * 0.4, seg_d * 0.4) if tr != "none" else 0.02
            xf_name = "slideleft" if tr == "slide" else "fade"
            start_at = max(0.0, offset - eff_fade)
            next_v = f"[xv{idx}]"
            next_a = f"[xa{idx}]"
            fc_parts.append(f"{cur_v}[{idx}:v]xfade=transition={xf_name}:duration={eff_fade:.3f}:offset={start_at:.3f}{next_v}")
            fc_parts.append(f"{cur_a}[{idx}:a]acrossfade=d={eff_fade:.3f}{next_a}")
            cur_v, cur_a = next_v, next_a
            offset = start_at + seg_d
        cmd += [
            "-filter_complex", ";".join(fc_parts),
            "-map", cur_v, "-map", cur_a,
            "-c:v", "libx264", "-preset", "fast", "-crf", str(crf), "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            base_video,
        ]
        res = run_cmd(cmd, capture=True)
        if res.returncode != 0:
            print(f"[WARN] xfade fallback a taglio netto: {res.stderr[-220:]}", flush=True)
            total_dur = concat_segments([(p, d) for (p, d, _, _) in v1_segs], base_video, "cut", 0.0, crf)
        else:
            total_dur = offset

    # 2. Composite V2 Overlays (B-roll / Images PiP or fullscreen cover)
    current_visual = base_video
    if v2_clips:
        print(f"[INFO] Composizione {len(v2_clips)} overlay su traccia V2...", flush=True)
        ov_cmd = ["ffmpeg", "-v", "error", "-y", "-i", current_visual]
        ov_filters: list[str] = []
        v_cur = "[0:v]"
        ov_idx = 1
        for idx, c in enumerate(v2_clips):
            ov_seg = os.path.join(tmp, f"nle-v2-{idx:03d}.mp4")
            d = render_nle_visual_clip({**c, "muted": True}, ov_seg, width, height, fps, bg_color)
            t_start = max(0.0, float(c.get("timelineStart") or 0.0))
            t_end = min(total_dur, t_start + d)
            if t_end <= t_start + 0.05:
                continue
            ov_cmd += ["-i", ov_seg]
            opac = max(0.05, min(1.0, float(c.get("opacity") if c.get("opacity") is not None else 1.0)))
            radius = max(0, int(round(float(c.get("borderRadius") or 0))))
            chain = f"[{ov_idx}:v]setpts=PTS-STARTPTS+{t_start:.3f}/TB,format=rgba"
            if opac < 0.99:
                chain += f",colorchannelmixer=aa={opac:.3f}"
            if radius > 0:
                r = min(radius, min(width, height) // 4)
                chain += (
                    f",geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='if("
                    f"gt(abs(W/2-X),W/2-{r})*gt(abs(H/2-Y),H/2-{r}),"
                    f"if(lte(hypot({r}-(W/2-abs(W/2-X)),{r}-(H/2-abs(H/2-Y))),{r}),alpha(X,Y),0),alpha(X,Y))'"
                )
            ov_lbl = f"[ov{idx}]"
            next_v = f"[vc{idx}]"
            ov_filters.append(f"{chain}{ov_lbl}")
            ov_filters.append(f"{v_cur}{ov_lbl}overlay=0:0:enable='between(t,{t_start:.3f},{t_end:.3f})':eof_action=pass{next_v}")
            v_cur = next_v
            ov_idx += 1

        if ov_filters:
            ov_out = os.path.join(tmp, "nle-v1v2.mp4")
            ov_cmd += [
                "-filter_complex", ";".join(ov_filters),
                "-map", v_cur, "-map", "0:a",
                "-c:v", "libx264", "-preset", "fast", "-crf", str(crf), "-pix_fmt", "yuv420p",
                "-c:a", "copy",
                ov_out,
            ]
            res = run_cmd(ov_cmd, capture=True)
            if res.returncode == 0:
                current_visual = ov_out
            else:
                print(f"[WARN] Overlay V2 fallback: {res.stderr[-220:]}", flush=True)

    # 3. Mix multi-track audio (V1 audio + A1 Voice + A2 Music) + optional Brand Bug
    mix_cmd = ["ffmpeg", "-v", "error", "-y", "-i", current_visual]
    a_filters: list[str] = [f"[0:a]aresample=48000[a0]"]
    mix_inputs: list[str] = ["[a0]"]
    inp_idx = 1

    for idx, c in enumerate(audio_clips):
        src = c["path"]
        t_start = max(0.0, float(c.get("timelineStart") or 0.0))
        src_in = max(0.0, float(c.get("sourceIn") or 0.0))
        dur = max(0.1, float(c.get("duration") or 5.0))
        speed = max(0.25, min(4.0, float(c.get("speed") or 1.0)))
        vol_db = float(c.get("volumeDb") if c.get("volumeDb") is not None else (-16.0 if c.get("track") == "A2" else 0.0))
        if bool(c.get("duckUnderVoice")) and c.get("track") == "A2":
            vol_db = min(vol_db, -18.0)
        fade_in = max(0.0, float(c.get("fadeInSec") or 0.0))
        fade_out = max(0.0, float(c.get("fadeOutSec") or 0.0))

        mix_cmd += ["-i", src]
        raw_span = dur * speed
        parts = [
            f"atrim=start={src_in:.3f}:duration={raw_span:.3f}",
            "asetpts=PTS-STARTPTS",
        ]
        at = build_atempo_chain(speed)
        if at:
            parts.append(at)
        parts.append(f"volume={vol_db:.1f}dB")
        if fade_in > 0.02:
            parts.append(f"afade=t=in:st=0:d={min(fade_in, dur * 0.45):.3f}")
        if fade_out > 0.02:
            parts.append(f"afade=t=out:st={max(0.0, dur - fade_out):.3f}:d={min(fade_out, dur * 0.45):.3f}")
        delay_ms = int(round(t_start * 1000))
        if delay_ms > 0:
            parts.append(f"adelay={delay_ms}|{delay_ms}")
        parts.append("aresample=48000")
        lbl = f"[at{idx}]"
        a_filters.append(f"[{inp_idx}:a]{','.join(parts)}{lbl}")
        mix_inputs.append(lbl)
        inp_idx += 1

    bug_idx: int | None = None
    if brand_mark and os.path.isfile(brand_mark):
        mix_cmd += ["-i", brand_mark]
        bug_idx = inp_idx
        inp_idx += 1

    if len(mix_inputs) > 1:
        a_filters.append(
            f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=0,"
            f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11[aout]"
        )
    else:
        a_filters.append(f"[a0]loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11[aout]")

    v_map = "0:v"
    if bug_idx is not None:
        a_filters.append(
            f"[{bug_idx}:v]scale=iw*0.28:-1,format=rgba,colorchannelmixer=aa=0.82[bug];"
            f"[0:v][bug]overlay=W-w-36:36[vout]"
        )
        v_map = "[vout]"

    mix_cmd += [
        "-filter_complex", ";".join(a_filters),
        "-map", v_map, "-map", "[aout]",
        "-t", f"{total_dur:.3f}",
        "-c:v", "libx264" if bug_idx is not None else "copy",
    ]
    if bug_idx is not None:
        mix_cmd += ["-preset", "fast", "-crf", str(crf), "-pix_fmt", "yuv420p"]
    mix_cmd += ["-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out_mp4]

    res = run_cmd(mix_cmd, capture=True)
    if res.returncode != 0:
        print(f"[WARN] NLE final mix fallback ({res.stderr[-220:]}): copio video base.", flush=True)
        shutil.copyfile(current_visual, out_mp4)
    return total_dur


def main() -> int:
    ap = argparse.ArgumentParser(description="Movieola AI Universal Multi-Clip Assembler")
    ap.add_argument("--project", default="", help="Cartella del progetto (legge project.json / media/)")
    ap.add_argument("--inputs", nargs="*", default=[], help="Lista esplicita di file media (alternativa a --project)")
    ap.add_argument("--plan", default="", help="File JSON EDL opzionale generato da un agente AI")
    ap.add_argument("--timeline", default="", help="File JSON NleTimelineState generato dall'editor manuale")
    ap.add_argument("--mode", choices=["auto", "sequence", "broll-overlay"], default="auto")
    ap.add_argument("--orientation", choices=["auto", "16:9", "9:16", "1:1", "4:5", "custom"], default="auto")
    ap.add_argument("--pacing", choices=["calm", "balanced", "dynamic"], default="balanced")
    ap.add_argument("--transition", choices=["cut", "fade"], default="cut")
    ap.add_argument("--target-duration", type=float, default=0.0, help="Durata target opzionale in secondi")
    ap.add_argument("--music-db", type=float, default=-999.0, help="Volume musica in dB")
    ap.add_argument("--brand", default="", help="Percorso a brand.json opzionale")
    ap.add_argument("--apply-bug", action="store_true", help="Applica filigrana logo del brand se disponibile")
    ap.add_argument("--quality", choices=["preview", "final"], default="preview")
    ap.add_argument("--title", default="", help="Nome file di output (senza estensione)")
    ap.add_argument("--out", default="", help="Percorso completo di output .mp4")
    ap.add_argument("--captions", default="", help="JSON con parole collocate sulla timeline e stile (sottotitoli bruciati)")
    args = ap.parse_args()

    project_dir = Path(args.project).resolve() if args.project else Path.cwd()
    brand_cfg: dict[str, Any] = {}
    if args.brand and os.path.isfile(args.brand):
        try:
            brand_cfg = json.loads(Path(args.brand).read_text(encoding="utf-8"))
        except Exception:
            brand_cfg = {}

    fps = int(brand_cfg.get("delivery", {}).get("fps") or 30)
    crf = int(
        brand_cfg.get("delivery", {}).get("crfFinal" if args.quality == "final" else "crfPreview")
        or (18 if args.quality == "final" else 23)
    )
    target_lufs = float(brand_cfg.get("audio", {}).get("finalTargetLufs") or -14.0)
    pacing_cfg = PACING_DEFAULTS[args.pacing]

    brand_mark: str | None = None
    if args.apply_bug and brand_cfg:
        assets_dir = brand_cfg.get("post", {}).get("assetsDir") or ""
        mark_file = brand_cfg.get("post", {}).get("markFile") or ""
        if assets_dir and mark_file:
            candidate = os.path.join(assets_dir, mark_file)
            if os.path.isfile(candidate):
                brand_mark = candidate

    # Load explicit NLE manual timeline or AI EDL plan if provided
    nle_data: dict[str, Any] | None = None
    if args.timeline and os.path.isfile(args.timeline):
        nle_data = json.loads(Path(args.timeline).read_text(encoding="utf-8"))
        print(f"[INFO] Caricata timeline NLE manuale: {args.timeline}", flush=True)

    plan_data: dict[str, Any] | None = None
    if args.plan and os.path.isfile(args.plan):
        plan_data = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        print(f"[INFO] Caricato piano di regia AI: {args.plan}", flush=True)

    assets = collect_project_assets(project_dir, args.inputs)
    if not assets and not plan_data and not nle_data:
        print("[ERR] Nessun file media trovato nel progetto. Aggiungi uno o più video, immagini o audio.", flush=True)
        return 1

    # Determine output canvas
    first_visual = next((a for a in assets if a["kind"] in ("video", "image")), None)
    if not first_visual and nle_data:
        first_clip = next((c for c in (nle_data.get("clips") or []) if c.get("kind") in ("video", "image")), None)
        if first_clip:
            first_visual = {"path": first_clip["path"]}
    first_meta = probe(first_visual["path"]) if first_visual else None
    orient = (nle_data or {}).get("aspectRatio") or (plan_data or {}).get("orientation") or args.orientation
    width, height = infer_canvas(orient, first_meta)
    print(f"[INFO] Canvas target: {width}x{height} @ {fps}fps (qualità={args.quality}, crf={crf})", flush=True)

    finals_dir = project_dir / "finals"
    build_dir = project_dir / "build"
    finals_dir.mkdir(parents=True, exist_ok=True)
    build_dir.mkdir(parents=True, exist_ok=True)

    safe_title = (args.title or project_dir.name or "montaggio").strip()
    safe_title = "".join(c if c.isalnum() or c in ("-", "_", " ") else "-" for c in safe_title).strip() or "montaggio"
    suffix = "-anteprima" if args.quality == "preview" else ""
    out_mp4 = args.out or str(finals_dir / f"{safe_title}{suffix}.mp4")

    with tempfile.TemporaryDirectory(prefix="movieola-mc-") as tmp:
        if nle_data and isinstance(nle_data.get("clips"), list):
            total_dur = render_from_nle_timeline(
                nle_data,
                tmp,
                width,
                height,
                fps,
                crf,
                target_lufs,
                brand_mark,
                out_mp4,
            )
            if args.captions and os.path.isfile(args.captions):
                # Sottotitoli con lo stile scelto, impressi dopo il montaggio
                from captions_burn import burn as burn_captions

                print("[INFO] Applico i sottotitoli...", flush=True)
                captioned = os.path.join(tmp, "captioned.mp4")
                if burn_captions(out_mp4, args.captions, captioned, crf) == 0 and os.path.isfile(captioned):
                    shutil.move(captioned, out_mp4)
            # Contact sheet & exit
            sheet_path = str(build_dir / "review-multiclip.jpg")
            step_sec = max(1.0, total_dur / 9.0)
            run_cmd(
                [
                    "ffmpeg", "-v", "error", "-y", "-i", out_mp4,
                    "-vf", f"fps=1/{step_sec:.2f},scale=320:-2,tile=3x3",
                    "-frames:v", "1", "-update", "1", sheet_path,
                ],
                capture=True,
            )
            print(f"[OK] Render timeline NLE completato ({total_dur:.1f}s): {out_mp4}", flush=True)
            return 0

        if plan_data and isinstance(plan_data.get("segments"), list):
            # AI-directed EDL execution
            seg_files: list[tuple[str, float]] = []
            for idx, seg in enumerate(plan_data["segments"]):
                src = seg.get("source") or seg.get("path")
                if not src or not os.path.isfile(src):
                    continue
                kind = classify_kind(src)
                st = float(seg.get("start") or 0.0)
                end = seg.get("end")
                dur = (float(end) - st) if end is not None else seg.get("duration")
                seg_out = os.path.join(tmp, f"plan-{idx:03d}.mp4")
                print(f"[INFO] Segmento {idx + 1}/{len(plan_data['segments'])}: {os.path.basename(src)}", flush=True)
                actual_dur = normalize_segment(
                    src,
                    kind,
                    seg_out,
                    width,
                    height,
                    fps,
                    start=st,
                    duration=float(dur) if dur is not None else None,
                    mute=bool(seg.get("mute", False)),
                )
                seg_files.append((seg_out, actual_dur))
            if not seg_files:
                print("[ERR] Il piano di regia non contiene segmenti validi.", flush=True)
                return 1
            assembled = os.path.join(tmp, "assembled.mp4")
            total_dur = concat_segments(
                seg_files,
                assembled,
                plan_data.get("transition") or args.transition,
                pacing_cfg["fade"],
                crf,
            )
            voiceover_path = plan_data.get("voiceover")
            music_path = plan_data.get("music")
            has_speech = bool(voiceover_path) or any(not bool(s.get("mute", False)) for s in plan_data["segments"])
        else:
            # Classify project Media Bin by role
            intros = [a for a in assets if a["role"] == "intro" and a["kind"] in ("video", "image")]
            mains = [a for a in assets if a["role"] == "main" and a["kind"] in ("video", "image")]
            brolls = [a for a in assets if a["role"] in ("broll", "image") and a["kind"] in ("video", "image")]
            outros = [a for a in assets if a["role"] == "outro" and a["kind"] in ("video", "image")]
            voiceovers = [a for a in assets if a["role"] == "voiceover" or (a["kind"] == "audio" and a["role"] == "main")]
            musics = [a for a in assets if a["role"] == "music" or (a["kind"] == "audio" and a["role"] != "voiceover")]

            voiceover_path = voiceovers[0]["path"] if voiceovers else None
            music_path = musics[0]["path"] if musics else None

            use_broll_overlay = (
                args.mode == "broll-overlay" or (args.mode == "auto" and len(mains) > 0 and len(brolls) > 0)
            )

            print(
                f"[INFO] Libreria: {len(mains)} principali, {len(brolls)} B-roll/foto, "
                f"{len(intros)} intro, {len(outros)} outro, {len(musics)} musica, {len(voiceovers)} voiceover",
                flush=True,
            )

            if use_broll_overlay:
                print("[INFO] Modalità A-roll + B-roll attiva: audio principale continuo con tagli di copertura B-roll.", flush=True)
                main_segs: list[tuple[str, float]] = []
                for idx, a in enumerate(mains):
                    seg_out = os.path.join(tmp, f"main-{idx:03d}.mp4")
                    print(f"[INFO] Preparo clip principale {idx + 1}/{len(mains)}: {os.path.basename(a['path'])}", flush=True)
                    d = normalize_segment(a["path"], a["kind"], seg_out, width, height, fps)
                    main_segs.append((seg_out, d))
                main_joined = os.path.join(tmp, "main-joined.mp4")
                main_dur = concat_segments(main_segs, main_joined, "cut", pacing_cfg["fade"], crf)

                broll_segs: list[tuple[str, float]] = []
                for idx, a in enumerate(brolls):
                    seg_out = os.path.join(tmp, f"broll-{idx:03d}.mp4")
                    print(f"[INFO] Preparo B-roll {idx + 1}/{len(brolls)}: {os.path.basename(a['path'])}", flush=True)
                    d = normalize_segment(
                        a["path"],
                        a["kind"],
                        seg_out,
                        width,
                        height,
                        fps,
                        duration=pacing_cfg["img_dur"] if a["kind"] == "image" else pacing_cfg["broll_dur"],
                        mute=True,
                    )
                    broll_segs.append((seg_out, d))

                body_mp4 = os.path.join(tmp, "body-broll.mp4")
                body_dur = overlay_broll_on_main(main_joined, main_dur, broll_segs, body_mp4, crf)

                final_seq: list[tuple[str, float]] = []
                for idx, a in enumerate(intros):
                    seg_out = os.path.join(tmp, f"intro-{idx:03d}.mp4")
                    final_seq.append((seg_out, normalize_segment(a["path"], a["kind"], seg_out, width, height, fps)))
                final_seq.append((body_mp4, body_dur))
                for idx, a in enumerate(outros):
                    seg_out = os.path.join(tmp, f"outro-{idx:03d}.mp4")
                    final_seq.append((seg_out, normalize_segment(a["path"], a["kind"], seg_out, width, height, fps)))

                assembled = os.path.join(tmp, "assembled.mp4")
                total_dur = concat_segments(final_seq, assembled, args.transition, pacing_cfg["fade"], crf)
                has_speech = True
            else:
                ordered_visuals = intros + mains + brolls + outros
                if not ordered_visuals:
                    print("[ERR] Nessuna clip video o immagine trovata da montare.", flush=True)
                    return 1

                # Optional proportional trim when target_duration is set
                per_clip_cap: float | None = None
                if args.target_duration > 1.0:
                    per_clip_cap = max(1.2, args.target_duration / len(ordered_visuals))
                elif args.mode == "auto" and args.pacing == "dynamic" and len(ordered_visuals) >= 3 and not voiceover_path:
                    # Check if clips are silent B-roll: trim long clips to punchy rhythm
                    probed_audio = [probe(a["path"])["has_audio"] for a in ordered_visuals if a["kind"] == "video"]
                    if not any(probed_audio):
                        per_clip_cap = pacing_cfg["broll_dur"]

                seg_files = []
                has_speech = bool(voiceover_path)
                for idx, a in enumerate(ordered_visuals):
                    seg_out = os.path.join(tmp, f"seq-{idx:03d}.mp4")
                    print(f"[INFO] Elaboro clip {idx + 1}/{len(ordered_visuals)}: {os.path.basename(a['path'])}", flush=True)
                    info = probe(a["path"]) if a["kind"] == "video" else {"duration": pacing_cfg["img_dur"], "has_audio": False}
                    if info.get("has_audio"):
                        has_speech = True
                    start_at = 0.0
                    dur_cap = per_clip_cap
                    if a["kind"] == "image":
                        dur_cap = per_clip_cap or pacing_cfg["img_dur"]
                    elif dur_cap and info["duration"] > dur_cap + 1.5:
                        # Take a visually rich middle slice
                        start_at = max(0.0, (info["duration"] - dur_cap) * 0.3)

                    actual_dur = normalize_segment(
                        a["path"],
                        a["kind"],
                        seg_out,
                        width,
                        height,
                        fps,
                        start=start_at,
                        duration=dur_cap,
                        mute=bool(music_path and not has_speech),
                    )
                    seg_files.append((seg_out, actual_dur))

                assembled = os.path.join(tmp, "assembled.mp4")
                total_dur = concat_segments(seg_files, assembled, args.transition, pacing_cfg["fade"], crf)

        eff_music_db = args.music_db if args.music_db > -200 else (-18.0 if has_speech else -8.0)
        print(f"[INFO] Finalizzazione audio (target {target_lufs} LUFS) -> {out_mp4}", flush=True)
        mix_audio_and_brand(
            assembled,
            total_dur,
            voiceover_path,
            music_path,
            eff_music_db,
            target_lufs,
            brand_mark,
            out_mp4,
            crf,
        )

    # Generate contact sheet for visual verification
    sheet_path = str(build_dir / "review-multiclip.jpg")
    step_sec = max(1.0, total_dur / 9.0)
    run_cmd(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            out_mp4,
            "-vf",
            f"fps=1/{step_sec:.2f},scale=320:-2,tile=3x3",
            "-frames:v",
            "1",
            "-update",
            "1",
            sheet_path,
        ],
        capture=True,
    )
    print(f"[OK] Montaggio completato ({total_dur:.1f}s): {out_mp4}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
