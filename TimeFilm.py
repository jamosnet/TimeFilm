#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
时光成影 —— 照片延时视频合成器（Tkinter 图形界面版）

与命令行版 make_timelapse_pure.py 的关系：
    合成逻辑完全一致：无预分析 / 无事件检测 / 无静止抽稀 / 无淡入淡出，
    照片按文件名顺序当独立帧匀速输出，严格 1:1 遵守时间轴；
    旋转在帧级完成，单次编码。本文件把所有参数搬进了界面并做了增强。

版本记录
--------
P13 | 2026-12-31
    新增图标：icon.ico（金色时钟+电影胶片，256x256），Tk 窗口
    与任务栏使用，exe 图标同步使用；icon.ico 随程序目录分发。
    ffmpeg 下载代理策略修正：直连优先，失败后改用系统代理
    设置（动态读取），不再写死任何内网代理地址，分发给别人
    也能正常工作。
    版本号升到 v1.4。
P12 | 2026-12-31
    新增 ffmpeg 自动安装：合成前自动定位（用户路径 > 程序目录 >
    PATH）；都没有则弹窗询问，同意后从官方源自动下载（约 90MB，
    带进度显示），解出 ffmpeg.exe/ffprobe.exe 到程序目录并自动
    继续合成；直连失败自动走本机代理（192.168.8.217:10809）重试；
    下载可随时取消。程序目录已有 ffmpeg.exe 时启动即自动使用。
    版本号升到 v1.3。
P11 | 2026-12-31
    脚本文件名定为 TimeFilm.py（与打包 exe 同名）。
    时间段筛选默认填入：选完照片目录后自动把素材的真实起止
    时间填进开始/结束框（如 2026-12-30 07:14:49），用户可改
    可清空；提示文案同步微调。
    版本号升到 v1.2。
P10 | 2026-12-31
    脚本文件名与软件名统一：make_timelapse_gui.py -> 时光成影.py。
    时间提示恢复常显并全部使用具体真实时间示例（如
    2026-12-30 05:06:07）：选完目录用素材的真实起止时间做示例，
    没选目录用今天的日期做示例；悬停显示、点进去输入自动收起。
    版本号升到 v1.1。
P9 | 2026-12-31
    时间提示收敛：没选目录/没数据时不再弹任何提示，悬停且
    有素材真实时间时才弹出；点进输入框要打字时立即收起，
    不再遮挡下方参数。窗口标题加版本号（v1.0 起步）；
    确定打包名 TimeFilm.exe。
P8 | 2026-12-31
    工具更名：纯直出延时合成器 -> 时光成影；窗口标题、日志文件
    名（时光成影.log）同步更换。
    修复：ffmpeg 运行时不再弹出无输出的前台控制台窗口
    （CREATE_NO_WINDOW 隐藏，进度看界面日志和进度条）；
    开始/结束时间输入框增加浮动提示，内容为素材的真实
    时间范围和填写示例，选完目录后自动更新；提示内容
    为空时显示通用格式说明（不再静默不弹）；鼠标悬停或
    点进输入框都会显示；自动探针实测提示窗可见。
P6 | 2026-12-31
    新增图片裁剪：按原图像素指定上/下/左/右各裁掉多少，
    在旋转之前生效（避免与旋转叠加时产生方向歧义）；
    裁剪后画布比例自动跟着变，输出宽度仍按界面设置。
    超出原图尺寸的裁剪量会自动收紧，裁得只剩极小画面时直接报错。
P5 | 2026-12-31
    修复：界面轮询函数里 while True + else 的写法导致轮询在第一次
    执行就抛 NameError，且 pythonw 下异常被静默吞掉——表现为点了
    开始后日志、进度、弹窗全部没反应。改为常规循环并在循环前初始化
    done；同时接管 Tk 回调异常，任何界面层报错都会落进日志文件。
    布局全部改用 grid，日志滚动条正常停靠在日志框右侧。
    水印默认加深色描边光晕（可关），白色水印在白色画面上也看得见。
P4 | 2026-12-31
    界面紧凑化；日志同时写入同目录“延时合成器.log”（隐藏 cmd 后
    出问题也有据可查，并接管未捕获异常）；时间戳可选四个角落；
    新增水印：选择一张透明底 PNG 贴在画面上，位置同样四角可选、
    大小按画面宽度百分比缩放（纯 OpenCV alpha 混合，无额外依赖）；
    输出名自动按照片目录生成；时间段下方展示素材真实时间范围。
P3 | 2026-12-31
    输出视频名自动按照片目录生成（目录旁：<目录名>_延时.mp4）；
    tune 参数界面加白话说明；时间段筛选下方展示素材的真实时间
    范围，让填写的示例跟着素材走。
P2 | 2026-12-31
    升级为 Tkinter 图形界面版：全部参数可视化配置；后台线程合成，
    界面实时显示进度和日志；支持中途取消（取消时已写入的帧仍会
    正常收尾成完整 mp4）；目录选择后即时统计照片数量并预估时长。
    修复：ffmpeg 输出改走临时文件，避免管道缓冲塞满导致
    ffmpeg 与 Python 互相等待的死锁。
"""

import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback
import tkinter as tk
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import cv2
import numpy as np

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# 运行日志文件：与脚本同目录，隐藏 cmd 后出问题可在这里查
LOG_PATH = Path(__file__).resolve().parent / "时光成影.log"

# 软件版本号：显示在窗口标题和日志里，随版本记录一起维护
APP_VERSION = "v1.4"

# 帧级旋转：与智能版 ffmpeg 滤镜方向一致（90=顺时针右转，270=逆时针左转）
ROTATE_CODE = {
    90: cv2.ROTATE_90_CLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
}

CORNERS = ["左上", "右上", "左下", "右下"]

# x264 预设选项，越靠右速度越慢、质量越高
X264_PRESETS = ["ultrafast", "superfast", "veryfast", "faster", "fast",
                "medium", "slow", "slower", "veryslow"]

# x264 tune 选项，界面里“（无）”代表不加 -tune 参数
X264_TUNES = ["（无）", "zerolatency", "fastdecode", "animation"]

# ffmpeg 自动下载源：依次尝试；代理只在直连失败后作为备选，
# 从系统代理设置里动态读取（自动适配装了代理软件的机器），
# 不写死任何内网地址，分发给别人也能正常工作
FFMPEG_URLS = [
    "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
    "https://github.com/BtbN/FFmpeg-Builds/releases/latest/download/"
    "ffmpeg-master-latest-win64-gpl.zip",
]


def _proxy_candidates():
    # 代理候选列表：第一个是直连，其后是系统里配置的代理（去重）
    cands = [None]
    for url in urllib.request.getproxies().values():
        if url and url not in cands:
            cands.append(url)
    return cands


def app_dir():
    # 程序所在目录：打包成 exe 后取 exe 所在目录，脚本运行取脚本目录
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def find_ffmpeg(custom):
    # 按优先级定位 ffmpeg：用户指定路径 > 程序目录 > 系统 PATH；
    # 都没有返回 None（交给上层询问是否自动下载）
    custom = (custom or "").strip()
    if custom and custom != "ffmpeg":
        p = Path(custom)
        if p.is_file():
            return str(p)
    bundled = app_dir() / "ffmpeg.exe"
    if bundled.is_file():
        return str(bundled)
    return shutil.which("ffmpeg")


def download_ffmpeg(log, progress, stop_event):
    # 下载官方 ffmpeg 构建包并解出 ffmpeg.exe / ffprobe.exe 到程序目录；
    # 返回 (ffmpeg 路径, 错误消息)。进度回调 progress(已下载字节, 总字节)
    target_dir = app_dir()
    zip_path = target_dir / "ffmpeg_download.zip"
    errors = []
    for url in FFMPEG_URLS:
        for proxy in _proxy_candidates():
            if stop_event.is_set():
                return None, "下载已取消"
            tag = "（走系统代理 {}）".format(proxy) if proxy else ""
            try:
                log("尝试下载：{}{}".format(url, tag))
                handlers = []
                if proxy:
                    handlers.append(urllib.request.ProxyHandler(
                        {"http": proxy, "https": proxy}))
                opener = urllib.request.build_opener(*handlers)
                resp = opener.open(urllib.request.Request(
                    url, headers={"User-Agent": "TimeFilm/1.0"}), timeout=30)
                total = int(resp.headers.get("Content-Length") or 0)
                done = 0
                with open(zip_path, "wb") as f:
                    while True:
                        if stop_event.is_set():
                            resp.close()
                            return None, "下载已取消"
                        chunk = resp.read(256 * 1024)
                        if not chunk:
                            break
                        f.write(chunk)
                        done += len(chunk)
                        progress(done, total)
                log("下载完成，共 {:.1f} MB，正在解压...".format(
                    done / 1048576))
                extracted = []
                with zipfile.ZipFile(zip_path) as z:
                    for info in z.infolist():
                        name = Path(info.filename).name.lower()
                        if name in ("ffmpeg.exe", "ffprobe.exe"):
                            with z.open(info) as src, \
                                    open(target_dir / name, "wb") as dst:
                                shutil.copyfileobj(src, dst)
                            extracted.append(name)
                try:
                    zip_path.unlink()
                except OSError:
                    pass
                if "ffmpeg.exe" in extracted:
                    return str(target_dir / "ffmpeg.exe"), ""
                errors.append("{}{}：压缩包里没找到 ffmpeg.exe".format(url, tag))
                log("失败：{}".format(errors[-1]))
            except Exception as e:
                errors.append("{}{}：{}".format(url, tag, e))
                log("失败：{}".format(errors[-1]))
    return None, "；".join(errors)


def _log_file(msg):
    # 把一条日志追加到日志文件，失败时静默（不能因为日志拖垮主流程）
    try:
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write("[{}] {}\n".format(
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


# ============ 合成核心（与命令行版共用逻辑） ============

def natural_key(path):
    # 按文件名中的数字自然排序：IMG_2.jpg 排在 IMG_10.jpg 前面
    return [int(x) if x.isdigit() else x.lower()
            for x in re.split(r"(\d+)", path.name)]


def imread_unicode(path, flags=cv2.IMREAD_COLOR):
    # cv2.imread 在 Windows 中文路径下会失败，改用字节流 + imdecode 绕过
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
    except (OSError, IOError):
        return None
    if data.size == 0:
        return None
    return cv2.imdecode(data, flags)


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


def parse_time_text(s, base_date):
    # 解析时间段输入：支持 HH:MM[:SS]（日期取首张照片当天）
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


def apply_crop(img, crop):
    # 按原图像素裁剪，旋转前生效；超出尺寸的裁剪量自动收紧，
    # 至少保留 1 像素高度/宽度
    top, bottom, left, right = crop
    h, w = img.shape[:2]
    top = min(max(0, top), h - 1)
    left = min(max(0, left), w - 1)
    bottom = min(max(0, bottom), h - top - 1)
    right = min(max(0, right), w - left - 1)
    return img[top:h - bottom, left:w - right]


def _corner_xy(corner, box_w, box_h, canvas_w, canvas_h):
    # 四个角落通用定位：返回文字/水印左上角应放的 (x, y)
    mx, my = int(canvas_w * 0.02), int(canvas_h * 0.03)   # 统一安全边距
    x = mx if corner.startswith("左") else canvas_w - mx - box_w
    y = my if "上" in corner else canvas_h - my - box_h
    return max(0, x), max(0, y)


def add_timestamp(img, text, corner="左上"):
    # 白字黑描边时间戳；调用时画面已转正，任何旋转角度下都正立
    if not text:
        return img
    if not isinstance(text, str):            # 传入 datetime 时转成显示格式
        text = text.strftime("%Y-%m-%d %H:%M:%S")
    h, w = img.shape[:2]
    scale = max(0.6, h / 1000.0 * 0.9)           # 字号随画面高度缩放
    thickness = max(1, int(round(scale * 1.8)))  # 描边粗细同步缩放
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX,
                                  scale, thickness)
    x, y = _corner_xy(corner, tw, th, w, h)
    # cv2.putText 的 y 是基线位置，往下挪一个字高看起来才贴边
    y += th
    cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale,
                (0, 0, 0), thickness + 2, cv2.LINE_AA)   # 黑描边（略粗，先画）
    cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale,
                (255, 255, 255), thickness, cv2.LINE_AA)  # 白字盖在上面
    return img


def load_watermark(path, canvas_w, size_pct):
    # 读取透明底水印图并按画面宽度百分比缩放；返回 (BGRA图, 错误消息)
    wm = imread_unicode(path, cv2.IMREAD_UNCHANGED)
    if wm is None:
        return None, "无法读取水印图片：{}".format(path)
    if wm.ndim == 2:                          # 灰度图补一个不透明通道
        wm = cv2.cvtColor(wm, cv2.COLOR_GRAY2BGRA)
    elif wm.shape[2] == 3:                    # 不带 alpha 的彩色图按不透明处理
        alpha = np.full(wm.shape[:2], 255, np.uint8)
        wm = np.dstack([wm, alpha])
    target_w = max(1, int(canvas_w * size_pct / 100.0))
    target_h = max(1, int(round(wm.shape[0] * target_w / wm.shape[1])))
    wm = cv2.resize(wm, (target_w, target_h), interpolation=cv2.INTER_AREA)
    return wm, ""


def add_watermark(img, wm, corner, outline=True):
    # 把带 alpha 通道的水印按角落 alpha 混合贴到画面上；
    # outline=True 时在水印边缘先垫一圈半透明深色光晕，
    # 白色水印落在白色画面上也能看清
    h, w = img.shape[:2]
    h2, w2 = wm.shape[:2]
    if w2 > w or h2 > h:                      # 水印比画面还大就不贴
        return img
    x, y = _corner_xy(corner, w2, h2, w, h)

    if outline:
        alpha_u8 = wm[:, :, 3]
        # 描边宽度随水印尺寸走，取奇数卷积核
        k = max(3, min(h2, w2) // 25 * 2 + 1)
        dilated = cv2.dilate(alpha_u8, np.ones((k, k), np.uint8))
        ring = np.clip(dilated.astype(np.int16) - alpha_u8.astype(np.int16),
                       0, 255).astype(np.float32) / 255.0 * 0.55
        # 只在水印外侧的环带里垫黑，环带与水印本体不重叠，先后画互不影响
        roi = img[y:y + h2, x:x + w2]
        roi[:] = (roi.astype(np.float32) * (1.0 - ring[..., None])).astype(
            np.uint8)

    roi = img[y:y + h2, x:x + w2].astype(np.float32)
    alpha = wm[:, :, 3:4].astype(np.float32) / 255.0
    blended = roi * (1.0 - alpha) + wm[:, :, :3].astype(np.float32) * alpha
    img[y:y + h2, x:x + w2] = blended.astype(np.uint8)
    return img


def count_photos(image_dir):
    # 只数文件不动照片，用于界面即时反馈
    d = Path(image_dir)
    if not d.is_dir():
        return None
    return sum(1 for p in d.iterdir()
               if p.is_file() and p.suffix.lower() in IMAGE_EXTS)


def collect_files(image_dir, start_text, end_text):
    # 收集照片并按时间段筛选，返回 (文件列表, 错误消息)；错误时列表为空
    d = Path(image_dir)
    files = sorted([p for p in d.iterdir()
                    if p.is_file() and p.suffix.lower() in IMAGE_EXTS],
                   key=natural_key)
    if not files:
        return [], "目录里没有照片：{}".format(d)

    if not start_text and not end_text:
        return files, ""

    stamps = [(p, file_timestamp(p)) for p in files]
    base = next((t for _, t in stamps if t), None)
    if base is None:
        return [], "照片文件名中找不到时间戳，无法使用时间段筛选。"
    t0 = parse_time_text(start_text, base) if start_text else None
    t1 = parse_time_text(end_text, base) if end_text else None
    if start_text and t0 is None:
        return [], "开始时间格式无效：{}".format(start_text)
    if end_text and t1 is None:
        return [], "结束时间格式无效：{}".format(end_text)
    kept = [p for p, t in stamps if t and (not t0 or t >= t0)
            and (not t1 or t <= t1)]
    if not kept:
        return [], "时间段内没有照片（{} ~ {}）。".format(
            t0.strftime("%m-%d %H:%M:%S") if t0 else "起点",
            t1.strftime("%m-%d %H:%M:%S") if t1 else "终点")
    return kept, "时间段筛选：{} 张 -> {} 张".format(len(files), len(kept))


def _err_tail(err_file):
    # 读取 ffmpeg 输出文件的最后一段，用于出错时定位原因
    try:
        err_file.seek(0)
        return err_file.read().decode(errors="replace")[-800:]
    except OSError:
        return "（无法读取 ffmpeg 输出）"


def compose(params, log, progress, stop_event):
    # 合成主流程。log/progress 为回调（在后台线程被调用），
    # stop_event 被 set 时尽快收尾并返回。
    # 返回 (是否成功, 结果消息)
    files, err = collect_files(params["image_dir"],
                               params["start"], params["end"])
    if err and not files:
        return False, err
    if err:
        log(err)

    # 读第一张确定画布尺寸：裁剪（原图像素）-> 旋转 -> 量尺寸
    rotate = params["rotate"]
    crop = params["crop"]
    first = imread_unicode(files[0])
    if first is None:
        return False, "无法读取第一张照片：{}".format(files[0])
    if any(crop):
        first = apply_crop(first, crop)
        fh, fw = first.shape[:2]
        if fh < 16 or fw < 16:
            return False, "裁剪量过大：第一张照片只剩 {}x{} 像素。".format(fw, fh)
        log("裁剪：上{} 下{} 左{} 右{}（原图像素，旋转前生效）".format(*crop))
    if rotate in ROTATE_CODE:
        first = cv2.rotate(first, ROTATE_CODE[rotate])
    src_h, src_w = first.shape[:2]
    out_w = params["width"]
    out_h = int(round(out_w * float(src_h) / src_w))
    if out_h % 2:                    # 编码器要求宽高为偶数
        out_h += 1
    log("画布：{}x{}（原图转正后 {}x{}，旋转 {} 度）".format(
        out_w, out_h, src_w, src_h, rotate))

    # 水印只读一次、缩放一次，后面每帧只做混合
    wm = None
    if params["wm_path"]:
        wm, wm_err = load_watermark(params["wm_path"], out_w,
                                    params["wm_size"])
        if wm is None:
            return False, wm_err
        log("水印：{}（{}x{}，{}角，宽度 {}%）".format(
            Path(params["wm_path"]).name, wm.shape[1], wm.shape[0],
            params["wm_corner"], params["wm_size"]))

    # 拼接 ffmpeg 命令（单次编码，rawvideo 管道输入）
    output_path = Path(params["output"])
    if output_path.parent and str(output_path.parent):
        output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [params["ffmpeg"], "-y",
           "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", "{}x{}".format(out_w, out_h),
           "-r", str(params["fps"]), "-i", "-",
           "-an", "-c:v", "libx264", "-preset", params["preset"],
           "-crf", str(params["crf"]), "-pix_fmt", "yuv420p",
           "-movflags", "+faststart"]
    if params["threads"] > 0:
        cmd += ["-threads", str(params["threads"])]
    if params["tune"]:
        cmd += ["-tune", params["tune"]]
    cmd.append(str(output_path))
    log("启动 ffmpeg：{}".format(" ".join(cmd)))

    # ffmpeg 的输出走临时文件而不是管道：管道缓冲塞满会造成
    # ffmpeg 与 Python 互相等待的死锁，临时文件没有这个风险
    with tempfile.TemporaryFile() as err_file:
        try:
            proc = subprocess.Popen(
                cmd, stdin=subprocess.PIPE,
                stdout=err_file, stderr=err_file,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                # 隐藏 ffmpeg 控制台窗口：它的输出都进了临时文件，
                # 弹个黑窗口在前台只挡视线
        except FileNotFoundError:
            return False, "找不到 ffmpeg：{}（请检查 ffmpeg 路径设置）".format(
                params["ffmpeg"])

        # 逐张合成；写帧时检查取消标记，取消后立即断流收尾
        total_frames = 0
        cancelled = False
        try:
            for i, path in enumerate(files):
                if stop_event.is_set():
                    cancelled = True
                    log("收到取消请求，正在收尾已写入的帧...")
                    break
                img = imread_unicode(path)
                if img is None:
                    log("跳过（读取失败）：{}".format(path.name))
                    continue
                if any(crop):
                    img = apply_crop(img, crop)  # 原图裁剪，旋转前生效
                if rotate in ROTATE_CODE:
                    img = cv2.rotate(img, ROTATE_CODE[rotate])  # 帧级转正
                # 画布比例与原图一致（仅取整差异），直接缩放即可，无需模糊补边
                if img.shape[1] != out_w or img.shape[0] != out_h:
                    img = cv2.resize(img, (out_w, out_h),
                                     interpolation=cv2.INTER_AREA)
                if params["show_timestamp"]:
                    img = add_timestamp(img, file_timestamp(path),
                                        params["stamp_corner"])
                if wm is not None:
                    img = add_watermark(img, wm, params["wm_corner"],
                                        params["wm_outline"])
                raw = img.tobytes()
                for _ in range(params["frames_per_photo"]):  # 同一帧重复 N 次
                    proc.stdin.write(raw)
                    total_frames += 1
                progress(i + 1, len(files), total_frames)
        except BrokenPipeError:
            # ffmpeg 提前退出多半是参数不对，把它的报错尾巴翻出来
            return False, _err_tail(err_file)
        finally:
            try:
                proc.stdin.close()
            except OSError:
                pass

        ret = proc.wait()
        if ret != 0 and not cancelled:
            return False, "ffmpeg 返回码 {}：\n{}".format(
                ret, _err_tail(err_file))

    seconds = total_frames / float(params["fps"])
    msg = "{}完成：{}\n照片 {} 张 -> 帧 {} -> 时长约 {:.2f} 秒（{}fps，每张 {} 帧）".format(
        "已取消，" if cancelled else "合成", output_path.resolve(),
        len(files), total_frames, seconds, params["fps"],
        params["frames_per_photo"])
    return True, msg


# ============ 图形界面 ============

class Tooltip:
    # 悬停浮动提示：只在有内容时出现（没数据就安静，不打扰）；
    # 鼠标移入显示、移出或点进输入框（要打字了）立即收起；
    # get_text 回调每次显示时取最新文案，内容跟着素材走
    def __init__(self, widget, get_text):
        self.widget = widget
        self.get_text = get_text
        self.tip = None
        widget.bind("<Enter>", self._show)
        widget.bind("<Leave>", self._hide)
        widget.bind("<FocusIn>", self._hide)     # 点进去要打字，收起别挡视线
        widget.bind("<FocusOut>", self._hide)

    def _show(self, _):
        text = self.get_text()
        if not text:
            return                               # 没内容就不弹
        self._hide(None)                          # 防止叠出多个提示窗
        x = self.widget.winfo_rootx() + 10
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 2
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)       # 去掉窗口边框，像系统提示
        self.tip.attributes("-topmost", True)    # 保证盖在其他窗口上面
        self.tip.wm_geometry("+{}+{}".format(x, y))
        tk.Label(self.tip, text=text, justify="left", background="#ffffe0",
                 relief="solid", borderwidth=1,
                 font=("Microsoft YaHei UI", 9)).pack()
        self.tip.update_idletasks()              # 立即完成布局，确保显示

    def _hide(self, _):
        if self.tip:
            self.tip.destroy()
            self.tip = None


class TimelapseGUI:

    def __init__(self, root):
        self.root = root
        root.title("时光成影 {}".format(APP_VERSION))
        root.geometry("760x680")
        root.minsize(680, 560)
        # 窗口/任务栏图标：用程序目录下的 icon.ico（打包时随 exe 一起分发）
        ico = app_dir() / "icon.ico"
        if ico.is_file():
            try:
                root.iconbitmap(str(ico))
            except tk.TclError:
                pass

        self.log_q = queue.Queue()      # 后台线程 -> 界面的日志队列
        self.ui_q = queue.Queue()       # 后台线程 -> 界面的进度队列
        self.info_q = queue.Queue()     # 后台扫描 -> 界面的提示信息队列
        self.stop_event = threading.Event()
        self.worker = None
        self.s_count = ""               # 状态行：照片数量部分
        self.s_range = ""               # 状态行：素材时间范围部分
        # 时间提示：永远有具体真实时间的填写示例（不出现 YYYY 占位符）
        self.time_hint = self._default_time_hint()

        self._build_vars()
        self._build_layout()
        # 程序目录里已有 ffmpeg.exe（上次自动装的）就直接用
        bundled = app_dir() / "ffmpeg.exe"
        if bundled.is_file():
            self.var_ffmpeg.set(str(bundled))
        root.after(100, self._poll_queues)
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        # Tk 定时器/事件回调里抛的异常也要落日志，否则 pythonw 下无声无息
        root.report_callback_exception = self._tk_excepthook
        _log_file("---- 会话开始（时光成影 {}）----".format(APP_VERSION))

    @staticmethod
    def _tk_excepthook(exc, val, tb):
        _log_file("界面回调异常：\n" + "".join(
            traceback.format_exception(exc, val, tb)))

    # ---------- 时间提示文案 ----------
    @staticmethod
    def _default_time_hint():
        # 没选目录时的示例：用今天的真实日期造一个具体时间
        now = datetime.now()
        full = now.strftime("%Y-%m-%d %H:%M:%S")
        return ("填写示例：{}\n"
                "也可以只填时刻 {}（日期自动取素材当天）\n"
                "选完照片目录后，这里会换成素材的真实时间范围".format(
                    full, now.strftime("%H:%M:%S")))

    # ---------- 控件变量 ----------
    def _build_vars(self):
        self.var_dir = tk.StringVar()
        self.var_out = tk.StringVar()
        self.var_width = tk.StringVar(value="1920")
        self.var_frames = tk.StringVar(value="1")
        self.var_fps = tk.StringVar(value="30")
        self.var_rotate = tk.StringVar(value="0 不旋转")
        self.var_stamp = tk.BooleanVar(value=True)      # 显示时间戳
        self.var_stamp_corner = tk.StringVar(value="左上")
        self.var_wm = tk.StringVar()                    # 水印透明 PNG 路径
        self.var_wm_corner = tk.StringVar(value="右下")
        self.var_wm_size = tk.StringVar(value="20")     # 水印宽度占画面 %
        self.var_wm_outline = tk.BooleanVar(value=True)  # 深色描边光晕
        self.var_crop_t = tk.StringVar(value="0")   # 裁剪：原图上边像素
        self.var_crop_b = tk.StringVar(value="0")   # 裁剪：原图下边像素
        self.var_crop_l = tk.StringVar(value="0")   # 裁剪：原图左边像素
        self.var_crop_r = tk.StringVar(value="0")   # 裁剪：原图右边像素
        self.var_start = tk.StringVar()
        self.var_end = tk.StringVar()
        self.var_crf = tk.StringVar(value="18")
        self.var_preset = tk.StringVar(value="medium")
        self.var_threads = tk.StringVar(value="0")
        self.var_tune = tk.StringVar(value=X264_TUNES[0])
        self.var_ffmpeg = tk.StringVar(value="ffmpeg")

    # ---------- 紧凑布局（全部 grid，不混用 place） ----------
    def _build_layout(self):
        pad = dict(padx=4, pady=2)
        frm = ttk.Frame(self.root, padding=8)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(0, weight=1)

        # 行1：照片目录
        box = ttk.Frame(frm)
        box.grid(row=0, column=0, sticky="ew", **pad)
        ttk.Label(box, text="照片目录：").pack(side="left")
        ttk.Entry(box, textvariable=self.var_dir).pack(
            side="left", fill="x", expand=True, padx=4)
        ttk.Button(box, text="浏览", command=self.pick_dir).pack(side="left")

        # 行2：输出视频
        box = ttk.Frame(frm)
        box.grid(row=1, column=0, sticky="ew", **pad)
        ttk.Label(box, text="输出视频：").pack(side="left")
        ttk.Entry(box, textvariable=self.var_out).pack(
            side="left", fill="x", expand=True, padx=4)
        ttk.Button(box, text="浏览", command=self.pick_out).pack(side="left")

        # 行3：状态行（数量/预估时长/素材时间范围 合并成一行）
        self.lbl_status = ttk.Label(frm, text="（选好照片目录后显示统计信息）",
                                    foreground="#666666")
        self.lbl_status.grid(row=2, column=0, sticky="w", **pad)

        ttk.Separator(frm).grid(row=3, column=0, sticky="ew", pady=4)

        # 行4：宽度 / fps / 每张帧数 / 旋转（一行摆完）
        box = ttk.Frame(frm)
        box.grid(row=4, column=0, sticky="w", **pad)
        for label, var, w in (("宽度", self.var_width, 6),
                              ("fps", self.var_fps, 4),
                              ("每张帧数", self.var_frames, 4)):
            ttk.Label(box, text=label).pack(side="left")
            ttk.Entry(box, textvariable=var, width=w).pack(
                side="left", padx=(0, 8))
        ttk.Label(box, text="旋转").pack(side="left")
        ttk.Combobox(box, textvariable=self.var_rotate, width=10,
                     state="readonly",
                     values=["0 不旋转", "90 顺时针", "180 倒转",
                             "270 逆时针"]).pack(side="left")

        # 行5：裁剪（原图像素，旋转前生效）
        box = ttk.Frame(frm)
        box.grid(row=5, column=0, sticky="w", **pad)
        ttk.Label(box, text="裁剪（原图像素）上").pack(side="left")
        ttk.Entry(box, textvariable=self.var_crop_t, width=6).pack(
            side="left", padx=(0, 6))
        ttk.Label(box, text="下").pack(side="left")
        ttk.Entry(box, textvariable=self.var_crop_b, width=6).pack(
            side="left", padx=(0, 6))
        ttk.Label(box, text="左").pack(side="left")
        ttk.Entry(box, textvariable=self.var_crop_l, width=6).pack(
            side="left", padx=(0, 6))
        ttk.Label(box, text="右").pack(side="left")
        ttk.Entry(box, textvariable=self.var_crop_r, width=6).pack(
            side="left", padx=(0, 6))
        ttk.Label(box, text="（0=不裁；旋转前生效，画面比例自动跟着变）",
                  foreground="#666666").pack(side="left")

        # 行6：时间戳开关+位置 / 水印图片
        box = ttk.Frame(frm)
        box.grid(row=6, column=0, sticky="ew", **pad)
        ttk.Checkbutton(box, text="时间戳", variable=self.var_stamp).pack(
            side="left")
        ttk.Combobox(box, textvariable=self.var_stamp_corner, width=6,
                     state="readonly", values=CORNERS).pack(
            side="left", padx=(0, 12))
        ttk.Label(box, text="水印图片：").pack(side="left")
        ttk.Entry(box, textvariable=self.var_wm).pack(
            side="left", fill="x", expand=True, padx=4)
        ttk.Button(box, text="浏览", command=self.pick_wm).pack(side="left")

        # 行7：水印选项 + 开始/结束时间
        box = ttk.Frame(frm)
        box.grid(row=7, column=0, sticky="w", **pad)
        ttk.Label(box, text="水印角").pack(side="left")
        ttk.Combobox(box, textvariable=self.var_wm_corner, width=6,
                     state="readonly", values=CORNERS).pack(
            side="left", padx=(0, 4))
        ttk.Label(box, text="宽%").pack(side="left")
        ttk.Entry(box, textvariable=self.var_wm_size, width=4).pack(
            side="left", padx=(0, 8))
        ttk.Checkbutton(box, text="深色描边", variable=self.var_wm_outline).pack(
            side="left", padx=(0, 12))
        ttk.Label(box, text="开始").pack(side="left")
        self.e_start = ttk.Entry(box, textvariable=self.var_start, width=20)
        self.e_start.pack(side="left", padx=(0, 4))
        ttk.Label(box, text="结束").pack(side="left")
        self.e_end = ttk.Entry(box, textvariable=self.var_end, width=20)
        self.e_end.pack(side="left", padx=(0, 4))
        # 悬停弹出素材真实时间示例；没选目录时不弹，点进去输入自动收起
        Tooltip(self.e_start, lambda: self.time_hint)
        Tooltip(self.e_end, lambda: self.time_hint)

        ttk.Separator(frm).grid(row=8, column=0, sticky="ew", pady=4)

        # 行8：编码参数一行摆完
        box = ttk.Frame(frm)
        box.grid(row=9, column=0, sticky="w", **pad)
        ttk.Label(box, text="CRF").pack(side="left")
        ttk.Entry(box, textvariable=self.var_crf, width=4).pack(
            side="left", padx=(0, 8))
        ttk.Label(box, text="预设").pack(side="left")
        ttk.Combobox(box, textvariable=self.var_preset, width=10,
                     state="readonly", values=X264_PRESETS).pack(
            side="left", padx=(0, 8))
        ttk.Label(box, text="线程").pack(side="left")
        ttk.Entry(box, textvariable=self.var_threads, width=4).pack(
            side="left", padx=(0, 8))
        ttk.Label(box, text="tune").pack(side="left")
        ttk.Combobox(box, textvariable=self.var_tune, width=10,
                     state="readonly", values=X264_TUNES).pack(
            side="left", padx=(0, 8))
        ttk.Label(box, text="ffmpeg").pack(side="left")
        ttk.Entry(box, textvariable=self.var_ffmpeg, width=10).pack(side="left")

        # 行9：tune 白话说明
        ttk.Label(frm, text="tune：一般保持（无）。zerolatency=加快出片、降低内存占用；"
                            "fastdecode=让播放器解码更省力；animation=适合动画/图形内容",
                  foreground="#666666").grid(row=10, column=0, sticky="w", **pad)

        # 行10：按钮
        box = ttk.Frame(frm)
        box.grid(row=11, column=0, pady=4)
        self.btn_start = ttk.Button(box, text="开始合成", command=self.start)
        self.btn_start.pack(side="left", padx=6)
        self.btn_stop = ttk.Button(box, text="取消", command=self.stop,
                                   state="disabled")
        self.btn_stop.pack(side="left", padx=6)

        # 行11：进度条
        self.progress = ttk.Progressbar(frm, maximum=100)
        self.progress.grid(row=12, column=0, sticky="ew", **pad)

        # 行12：日志窗口 + 右侧滚动条（同一 grid 行，不再用 place）
        self.txt_log = tk.Text(frm, height=12, state="disabled",
                               font=("Consolas", 9))
        self.txt_log.grid(row=13, column=0, sticky="nsew", **pad)
        sb = ttk.Scrollbar(frm, orient="vertical",
                           command=self.txt_log.yview)
        sb.grid(row=13, column=1, sticky="ns")
        self.txt_log.config(yscrollcommand=sb.set)
        frm.rowconfigure(13, weight=1)

        # 行13：日志文件提示
        ttk.Label(frm, text="以上日志同时写入同目录“时光成影.log”，"
                            "程序异常也会记录，出问题先翻它",
                  foreground="#666666").grid(row=14, column=0, sticky="w",
                                             **pad)

    # ---------- 目录/文件选择 ----------
    def _auto_output(self, photo_dir):
        # 按照片目录智能生成输出文件名：<目录旁>/<目录名>_延时.mp4；
        # 同名文件已存在时追加当前时间后缀，避免覆盖
        d = Path(photo_dir)
        out = d.parent / "{}_延时.mp4".format(d.name)
        if out.exists():
            out = d.parent / "{}_延时_{}.mp4".format(
                d.name, datetime.now().strftime("%H%M%S"))
        return str(out)

    def _scan_time_range(self, photo_dir):
        # 后台扫描照片文件名里的时间戳，取最早/最晚展示给用户参考
        try:
            files = sorted((p for p in Path(photo_dir).iterdir()
                            if p.is_file() and p.suffix.lower() in IMAGE_EXTS),
                           key=natural_key)
            stamps = [t for p in files for t in [file_timestamp(p)] if t]
        except OSError:
            stamps = []
        if stamps:
            self.info_q.put(("range", stamps[0], stamps[-1]))
        else:
            self.info_q.put(("range", None, None))

    def _update_status(self):
        # 把两段信息拼成一行状态文字
        parts = [p for p in (self.s_count, self.s_range) if p]
        self.lbl_status.config(text="  |  ".join(parts) if parts
                               else "（选好照片目录后显示统计信息）")

    def pick_dir(self):
        d = filedialog.askdirectory(title="选择照片目录")
        if not d:
            return
        self.var_dir.set(d)
        self.var_out.set(self._auto_output(d))      # 输出名跟着输入走
        n = count_photos(d)
        if n:
            # 按当前帧率参数粗算时长，让用户开跑前心里有数
            try:
                fpp = max(1, int(self.var_frames.get()))
            except ValueError:
                fpp = 1
            try:
                fps = int(self.var_fps.get())
            except ValueError:
                fps = 30
            secs = n * fpp / float(fps) if fps > 0 else 0
            self.s_count = "找到 {} 张照片，预估时长约 {:.1f} 秒".format(n, secs)
        else:
            self.s_count = "该目录下没有可识别的照片文件"
            self.s_range = ""
            self._update_status()
            return
        self._update_status()
        # 时间范围扫描放后台，目录很大或在网络盘上也不卡界面
        threading.Thread(target=self._scan_time_range, args=(d,),
                         daemon=True).start()

    def pick_out(self):
        f = filedialog.asksaveasfilename(
            title="选择输出视频", defaultextension=".mp4",
            filetypes=[("MP4 视频", "*.mp4")])
        if f:
            self.var_out.set(f)

    def pick_wm(self):
        f = filedialog.askopenfilename(
            title="选择透明底水印图片",
            filetypes=[("PNG 图片（透明底）", "*.png")])
        if f:
            self.var_wm.set(f)

    # ---------- 参数校验与启动 ----------
    def _int(self, var, name, minimum=None, maximum=None):
        try:
            v = int(var.get().strip())
        except ValueError:
            raise ValueError("{} 必须是整数，当前为：{}".format(
                name, var.get()))
        if minimum is not None and v < minimum:
            raise ValueError("{} 不能小于 {}，当前为：{}".format(
                name, minimum, v))
        if maximum is not None and v > maximum:
            raise ValueError("{} 不能大于 {}，当前为：{}".format(
                name, maximum, v))
        return v

    def start(self):
        try:
            params = {
                "image_dir": self.var_dir.get().strip(),
                "output": self.var_out.get().strip() or "timelapse_pure.mp4",
                "width": self._int(self.var_width, "输出宽度", minimum=16),
                "frames_per_photo": self._int(self.var_frames,
                                              "每张照片帧数", minimum=1),
                "fps": self._int(self.var_fps, "帧率", minimum=1),
                "rotate": int(self.var_rotate.get().split()[0]),  # 取“90 顺时针”里的数字
                "crop": (self._int(self.var_crop_t, "裁剪上", minimum=0),
                         self._int(self.var_crop_b, "裁剪下", minimum=0),
                         self._int(self.var_crop_l, "裁剪左", minimum=0),
                         self._int(self.var_crop_r, "裁剪右", minimum=0)),
                "show_timestamp": self.var_stamp.get(),
                "stamp_corner": self.var_stamp_corner.get(),
                "wm_path": self.var_wm.get().strip(),
                "wm_corner": self.var_wm_corner.get(),
                "wm_size": self._int(self.var_wm_size, "水印宽%", minimum=1,
                                     maximum=100),
                "wm_outline": self.var_wm_outline.get(),
                "start": self.var_start.get().strip(),
                "end": self.var_end.get().strip(),
                "crf": self._int(self.var_crf, "CRF", minimum=0),
                "preset": self.var_preset.get(),
                "threads": self._int(self.var_threads, "编码线程数", minimum=0),
                "tune": ("" if self.var_tune.get() == X264_TUNES[0]
                         else self.var_tune.get()),
                "ffmpeg": self.var_ffmpeg.get().strip() or "ffmpeg",
            }
        except ValueError as e:
            messagebox.showerror("参数错误", str(e))
            return
        if not params["image_dir"] or not Path(params["image_dir"]).is_dir():
            messagebox.showerror("参数错误", "请选择存在的照片目录。")
            return

        # 定位 ffmpeg；实在没有就询问是否自动下载到程序目录
        ff = find_ffmpeg(params["ffmpeg"])
        if ff is None:
            if not messagebox.askyesno(
                    "缺少 ffmpeg",
                    "没有检测到 ffmpeg（合成视频必需）。\n\n"
                    "是否自动下载官方版（约 90MB）到程序目录，\n"
                    "完成后自动继续合成？"):
                messagebox.showinfo(
                    "提示", "可自行下载 ffmpeg，\n"
                    "再把完整路径填进界面右下角的 ffmpeg 输入框。")
                return
            self._download_ffmpeg_then_start(params)
            return
        params["ffmpeg"] = ff
        if self.var_ffmpeg.get().strip() in ("", "ffmpeg"):
            self.var_ffmpeg.set(ff)          # 界面同步显示实际用到的路径

        self.log_clear()
        self.stop_event.clear()
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.progress.config(value=0)
        self._append_log("开始合成（后台运行，可随时点“取消”）...")
        self.worker = threading.Thread(target=self._run, args=(params,),
                                       daemon=True)
        self.worker.start()

    def _run(self, params):
        # 后台线程入口：跑合成，把结果回传给界面线程
        def log(s):
            self.log_q.put(str(s))

        def progress(done, total, frames):
            self.ui_q.put((done, total, frames))

        try:
            ok, msg = compose(params, log, progress, self.stop_event)
        except Exception:                      # 兜底：任何异常都要回到界面
            ok, msg = False, "发生异常：\n{}".format(traceback.format_exc())
        self.ui_q.put(("done", ok, msg))       # 用 done 标记通知结束

    def _download_ffmpeg_then_start(self, params):
        # 后台下载 ffmpeg，完成后自动回到 start() 继续合成
        self.log_clear()
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")     # 下载阶段“取消”= 中止下载
        self.stop_event.clear()
        self.progress.config(mode="indeterminate", maximum=100, value=0)
        self.progress.start(30)                  # 不确定总长时先转圈
        self._append_log("未检测到 ffmpeg，开始自动下载...")

        def worker():
            def dlog(s):
                self.log_q.put(str(s))

            def dprog(done, total):
                self.ui_q.put(("dl", done, total))

            try:
                ff, err = download_ffmpeg(dlog, dprog, self.stop_event)
            except Exception:                    # 网络层异常也要回到界面
                ff, err = None, traceback.format_exc()
            self.ui_q.put(("ffdone", ff, err))

        threading.Thread(target=worker, daemon=True).start()

    def stop(self):
        # 只设置标记，真正的收尾在合成循环里完成，保证 mp4 完整
        self.stop_event.set()
        self.btn_stop.config(state="disabled")

    # ---------- 队列轮询：把后台消息搬到界面 ----------
    def _poll_queues(self):
        while True:
            try:
                item = self.log_q.get_nowait()
                self._append_log(item)
            except queue.Empty:
                break
        # 后台扫描回来的素材时间范围
        while True:
            try:
                kind, t0, t1 = self.info_q.get_nowait()
            except queue.Empty:
                break
            if kind == "range":
                if t0 is None:
                    self.s_range = "文件名里没找到时间戳，时间段筛选不可用"
                    self.time_hint = (
                        "照片文件名里没有时间戳，示例仅供参考：{}\n"
                        "时间段筛选不可用，可留空合成全部照片".format(
                            datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                else:
                    self.s_range = "素材时间 {} ~ {}".format(
                        t0.strftime("%H:%M:%S"), t1.strftime("%H:%M:%S"))
                    # 示例直接用素材的真实起止时间，怎么填一目了然
                    # 顺手把素材真实起止时间默认填进开始/结束框，
                    # 用户可直接改小范围或清空筛选
                    self.var_start.set(t0.strftime("%Y-%m-%d %H:%M:%S"))
                    self.var_end.set(t1.strftime("%Y-%m-%d %H:%M:%S"))
                    self.time_hint = (
                        "已默认填入素材的真实起止时间，可直接改或清空\n"
                        "示例：开始填 {}，结束填 {}\n"
                        "跨天请带日期，如 {}".format(
                            t0.strftime("%H:%M:%S"),
                            t1.strftime("%H:%M:%S"),
                            t1.strftime("%Y-%m-%d %H:%M:%S")))
                self._update_status()
        # 进度与结束标记；done 必须先初始化，循环里只在收到时覆盖
        done = None
        while True:
            try:
                item = self.ui_q.get_nowait()
            except queue.Empty:
                break
            kind = item[0] if isinstance(item, tuple) and item else ""
            if kind == "done":
                done = item
                break
            if kind == "dl":                     # ffmpeg 下载进度
                _, d, t = item
                if t:
                    self.progress.stop()         # 停掉转圈，改为确定进度
                    self.progress.config(mode="determinate",
                                         maximum=t, value=d)
                    self.lbl_status.config(
                        text="正在下载 ffmpeg：{:.1f} / {:.1f} MB".format(
                            d / 1048576, t / 1048576))
                else:
                    self.lbl_status.config(
                        text="正在下载 ffmpeg：已接收 {:.1f} MB".format(
                            d / 1048576))
                continue
            if kind == "ffdone":                 # ffmpeg 下载结束
                self.progress.stop()
                self.progress.config(mode="determinate", maximum=100, value=0)
                _, ff, err = item
                if ff:
                    self.var_ffmpeg.set(ff)
                    self._append_log("ffmpeg 已就绪：{}".format(ff))
                    self.root.after(200, self.start)  # 自动继续合成
                elif "取消" in (err or ""):
                    self._append_log("ffmpeg 下载已取消。")
                    self.btn_start.config(state="normal")
                    self.btn_stop.config(state="disabled")
                else:
                    self._append_log("ffmpeg 自动下载失败：{}".format(err))
                    messagebox.showerror(
                        "下载失败",
                        "ffmpeg 自动下载失败：\n{}\n\n"
                        "也可以自行下载后把路径填进 ffmpeg 输入框。".format(err))
                    self.btn_start.config(state="normal")
                    self.btn_stop.config(state="disabled")
                continue
            done_n, total, frames = item
            self.progress.config(maximum=total, value=done_n)
            self.lbl_status.config(
                text="进度 {}/{} 张，累计 {} 帧".format(done_n, total, frames))
        if done:
            _, ok, msg = done
            self._append_log(msg)
            self.btn_start.config(state="normal")
            self.btn_stop.config(state="disabled")
            if ok:
                messagebox.showinfo("完成", msg)
            else:
                messagebox.showerror("失败", msg)
        self.root.after(100, self._poll_queues)

    # ---------- 日志 ----------
    def _append_log(self, text):
        _log_file(text)                        # 同步落盘，随时可查
        self.txt_log.config(state="normal")
        self.txt_log.insert("end", text + "\n")
        self.txt_log.see("end")
        self.txt_log.config(state="disabled")

    def log_clear(self):
        self.txt_log.config(state="normal")
        self.txt_log.delete("1.0", "end")
        self.txt_log.config(state="disabled")

    def _on_close(self):
        # 窗口关闭时若还在合成，先收尾再退
        if self.worker and self.worker.is_alive():
            self.stop_event.set()
        _log_file("---- 会话结束 ----")
        self.root.destroy()


def main():
    # 隐藏 cmd 运行时没人看到报错，所有未捕获异常都写进日志文件
    try:
        root = tk.Tk()
        TimelapseGUI(root)
        root.mainloop()
    except Exception:
        _log_file("界面崩溃：\n" + traceback.format_exc())
        raise


# 后台线程里漏网的异常也落到日志文件
def _thread_excepthook(args):
    _log_file("后台线程异常：\n" + "".join(traceback.format_exception(
        args.exc_type, args.exc_value, args.exc_traceback)))


threading.excepthook = _thread_excepthook


if __name__ == "__main__":
    main()
