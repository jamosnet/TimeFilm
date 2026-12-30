#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
纯直出延时合成器 —— 无预分析 / 无事件检测 / 无静止抽稀 / 无淡入淡出

与 make_change_timelapse_v15.py（智能版）的关系：
    两者互相独立。本脚本完全放弃扫描预分析，把照片按文件名顺序
    当作独立的帧匀速播放，严格 1:1 遵守时间轴；智能版的
    变化检测 / 事件延长 / 静止抽稀在这里一律不存在。

与智能版相比的额外好处：
    - 旋转在"帧级"完成（每张照片读完先转正，再画时间戳，再编码），
      因此单次编码即可，没有智能版的二阶段全片重编码，
      速度约快一倍、画质少一次有损压缩。
    - 时间戳画在转正后的画面上，任何 --rotate 角度下都在左上角且正立。

用法示例：
    python make_timelapse_pure.py "F:\\2026-12-29" --output "F:\\out.mp4" --rotate 180 --width 2560
    python make_timelapse_pure.py "F:\\2026-12-29" --start 06:05:00 --end 08:25:00 --rotate 180

版本记录
--------
P1 | 2026-12-30
    初版：按时间轴纯直出；帧级旋转；单次编码；文件名时间戳（左上角）；
    --start/--end 时间段筛选；Unicode 路径安全读图。
"""

import argparse
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# 帧级旋转：与智能版 ffmpeg 滤镜方向一致（90=顺时针右转，270=逆时针左转）
ROTATE_CODE = {
    90: cv2.ROTATE_90_CLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
}


def natural_key(path):
    # 按文件名中的数字自然排序：IMG_2.jpg 排在 IMG_10.jpg 前面
    return [int(x) if x.isdigit() else x.lower()
            for x in re.split(r"(\d+)", path.name)]


def imread_unicode(path):
    # cv2.imread 在 Windows 中文路径下会失败，改用字节流 + imdecode 绕过
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
    except (OSError, IOError):
        return None
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def file_timestamp(path):
    # 从文件名解析拍摄时间，返回 datetime；失败返回 None。
    # 支持 20261129_110730 / 20261129-110730 / 20261129110730 等格式。
    name = path.name
    m = re.search(r"(\d{4})(\d{2})(\d{2})[_\-\s]?(\d{2})(\d{2})(\d{2})", name)
    digits = "".join(m.groups()) if m else None
    if not digits:
        m2 = re.search(r"(\d{14})", name)
        digits = m2.group(1) if m2 else None
    if not digits:
        return None
    try:
        return datetime.strptime(digits, "%Y%m%d%H%M%S")
    except ValueError:
        return None


def parse_time_arg(s, base_date):
    # 解析 --start/--end：支持 HH:MM[:SS]（日期取首张照片当天）
    # 和 YYYY-MM-DD HH:MM[:SS]（跨天素材用）。失败返回 None。
    s = s.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%H:%M:%S", "%H:%M"):
        try:
            dt = datetime.strptime(s, fmt)
        except ValueError:
            continue
        if "%Y" not in fmt:          # 只给时刻：借用首张照片的日期
            dt = dt.replace(year=base_date.year, month=base_date.month,
                            day=base_date.day)
        return dt
    return None


def add_timestamp(img, text):
    # 左上角白字黑描边时间戳；调用时画面已转正，所以永远正立
    if not text:
        return img
    if not isinstance(text, str):            # 传入 datetime 时转成显示格式
        text = text.strftime("%Y-%m-%d %H:%M:%S")
    h, w = img.shape[:2]
    scale = max(0.6, h / 1000.0 * 0.9)           # 字号随画面高度缩放
    thickness = max(1, int(round(scale * 1.8)))  # 描边粗细同步缩放
    x = int(w * 0.018)                           # 与智能版一致的边距比例
    y = int(h * 0.035) + int(22 * scale)
    cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale,
                (0, 0, 0), thickness + 2, cv2.LINE_AA)   # 黑描边（略粗，先画）
    cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale,
                (255, 255, 255), thickness, cv2.LINE_AA)  # 白字盖在上面
    return img


def main():
    ap = argparse.ArgumentParser(
        description="纯直出延时合成器：无预分析、每张照片按时间轴匀速出帧")

    # ---------- 路径与输出 ----------
    ap.add_argument("image_dir", help="照片目录（只读，不修改照片）")
    ap.add_argument("--output", default="timelapse_pure.mp4",
                    help="输出视频路径，默认当前目录下 timelapse_pure.mp4")

    # ---------- 画布尺寸 ----------
    # 输出宽度；高度按第一张照片（转正后）的宽高比自动推导，无需指定。
    ap.add_argument("--width", type=int, default=1920,
                    help="输出视频宽度，高度按原图比例自动推导，默认 1920")

    # ---------- 时间轴与旋转 ----------
    # 每张照片固定输出的帧数，直接决定总时长：时长 ≈ 照片数 x 帧数 / fps。
    # 纯直出没有抽稀和事件延长，这个值就是唯一的时长旋钮。
    ap.add_argument("--frames-per-photo", type=int, default=1,
                    help="每张照片输出几帧，默认 1（严格时间轴）")
    ap.add_argument("--fps", type=int, default=30, help="视频帧率，默认 30")
    ap.add_argument("--rotate", type=int, choices=[0, 90, 180, 270], default=0,
                    help="画面旋转角度；90=顺时针右转，180=倒转，270=逆时针左转")
    ap.add_argument("--no-timestamp", action="store_true",
                    help="不在画面左上角显示文件名时间")

    # ---------- 时间段筛选 ----------
    # 只合成 --start ~ --end 之间的照片（按文件名时间戳）。
    ap.add_argument("--start", default=None,
                    help="起始时间：HH:MM[:SS] 或 YYYY-MM-DD HH:MM[:SS]")
    ap.add_argument("--end", default=None,
                    help="结束时间：HH:MM[:SS] 或 YYYY-MM-DD HH:MM[:SS]")

    # ---------- 编码 ----------
    ap.add_argument("--crf", type=int, default=18,
                    help="x264 质量因子，越小质量越高体积越大，默认 18")
    ap.add_argument("--preset", default="medium",
                    help="x264 预设，默认 medium")
    ap.add_argument("--threads", type=int, default=0,
                    help="编码线程数；0=自动（默认），内存紧张时设小值")
    ap.add_argument("--tune", default=None,
                    help="x264 tune，如 zerolatency（降低编码内存）")
    ap.add_argument("--ffmpeg", default="ffmpeg", help="ffmpeg 可执行文件路径")

    args = ap.parse_args()

    if args.frames_per_photo < 1:
        raise SystemExit("--frames-per-photo 必须 >= 1。")

    # ---------- 收集照片 ----------
    image_dir = Path(args.image_dir)
    if not image_dir.is_dir():
        raise SystemExit("照片目录不存在：{}".format(image_dir))
    files = sorted([p for p in image_dir.iterdir()
                    if p.is_file() and p.suffix.lower() in IMAGE_EXTS],
                   key=natural_key)
    if not files:
        raise SystemExit("目录里没有照片：{}".format(image_dir))

    # ---------- 时间段筛选（按文件名时间戳） ----------
    if args.start or args.end:
        stamps = [(p, file_timestamp(p)) for p in files]
        base = next((t for _, t in stamps if t), None)
        if base is None:
            raise SystemExit("照片文件名中找不到时间戳，无法使用 --start/--end。")
        t0 = parse_time_arg(args.start, base) if args.start else None
        t1 = parse_time_arg(args.end, base) if args.end else None
        if args.start and t0 is None:
            raise SystemExit("--start 时间格式无效：{}".format(args.start))
        if args.end and t1 is None:
            raise SystemExit("--end 时间格式无效：{}".format(args.end))
        kept = [p for p, t in stamps if t and (not t0 or t >= t0)
                and (not t1 or t <= t1)]
        print("时间段筛选：{} 张 -> {} 张（{} ~ {}）".format(
            len(files), len(kept),
            t0.strftime("%m-%d %H:%M:%S") if t0 else "起点",
            t1.strftime("%m-%d %H:%M:%S") if t1 else "终点"), flush=True)
        if len(kept) < 1:
            raise SystemExit("时间段内没有照片。")
        files = kept

    # ---------- 读第一张，确定画布 ----------
    first = imread_unicode(files[0])
    if first is None:
        raise SystemExit("无法读取第一张照片：{}".format(files[0]))
    if args.rotate in ROTATE_CODE:
        first = cv2.rotate(first, ROTATE_CODE[args.rotate])  # 转正后再量尺寸
    src_h, src_w = first.shape[:2]
    out_w = args.width
    out_h = int(round(out_w * float(src_h) / src_w))
    if out_h % 2:                    # 编码器要求宽高为偶数
        out_h += 1
    print("画布：{}x{}（原图转正后 {}x{}，旋转 {} 度，帧级旋转）".format(
        out_w, out_h, src_w, src_h, args.rotate), flush=True)

    # ---------- 启动 ffmpeg（单次编码，rawvideo 管道输入） ----------
    output_path = Path(args.output)
    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [args.ffmpeg, "-y",
           "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", "{}x{}".format(out_w, out_h),
           "-r", str(args.fps), "-i", "-",
           "-an", "-c:v", "libx264", "-preset", args.preset,
           "-crf", str(args.crf), "-pix_fmt", "yuv420p",
           "-movflags", "+faststart"]
    if args.threads > 0:
        cmd += ["-threads", str(args.threads)]
    if args.tune:
        cmd += ["-tune", args.tune]
    cmd.append(str(output_path))
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stderr=subprocess.PIPE)

    # ---------- 逐张合成 ----------
    total_frames = 0
    try:
        for i, path in enumerate(files):
            img = imread_unicode(path)
            if img is None:
                print("跳过（读取失败）：{}".format(path.name), flush=True)
                continue
            if args.rotate in ROTATE_CODE:
                img = cv2.rotate(img, ROTATE_CODE[args.rotate])  # 帧级转正
            # 画布比例与原图一致（仅取整差异），直接缩放即可，无需模糊补边
            if img.shape[1] != out_w or img.shape[0] != out_h:
                img = cv2.resize(img, (out_w, out_h),
                                 interpolation=cv2.INTER_AREA)
            if not args.no_timestamp:
                img = add_timestamp(img, file_timestamp(path))  # 转正后画字，永远左上角正立
            raw = img.tobytes()
            for _ in range(args.frames_per_photo):   # 同一帧重复 N 次
                proc.stdin.write(raw)
                total_frames += 1
            if (i + 1) % 50 == 0:
                print("合成 {}/{} 张；累计帧数={}".format(
                    i + 1, len(files), total_frames), flush=True)
    except BrokenPipeError:
        print("ffmpeg 提前退出：", proc.stderr.read().decode(
            errors="replace")[-800:], file=sys.stderr)
        raise SystemExit(1)
    finally:
        try:
            proc.stdin.close()
        except OSError:
            pass
    ret = proc.wait()
    if ret != 0:
        print("ffmpeg 返回码 {}：{}".format(
            ret, proc.stderr.read().decode(errors="replace")[-800:]),
            file=sys.stderr)
        raise SystemExit(ret)

    print("\n纯直出合成完成：{}".format(output_path.resolve()))
    print("照片 {} 张 -> 帧 {} -> 时长约 {:.2f} 秒（{}fps，每张 {} 帧，"
          "无抽稀无事件延长，严格时间轴）".format(
              len(files), total_frames,
              total_frames / float(args.fps), args.fps,
              args.frames_per_photo))


if __name__ == "__main__":
    main()
