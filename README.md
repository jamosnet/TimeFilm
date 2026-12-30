# 时光成影 TimeFilm

把成百上千张照片按时间轴压缩成一段延时视频的 Windows 桌面小工具。

## 功能

- 严格时间轴：照片按文件名顺序匀速出帧，时长 ≈ 张数 × 每张帧数 ÷ fps
- 帧级旋转：0/90/180/270°，时间戳在任何旋转角度下都正立
- 原图像素裁剪：上/下/左/右各裁多少，旋转前生效，无方向歧义
- 时间戳水印：可选四个角落
- 透明 PNG 水印：四角可选、宽度按画面百分比缩放、可选深色描边
- 时间段筛选：按文件名时间戳截取素材片段，真实起止时间自动默认填入
- ffmpeg 自动安装：检测不到就弹窗询问，自动下载官方版到程序目录
- 运行日志落盘：`时光成影.log`，界面异常、后台异常全部接管记录

## 使用

发布版：直接双击 `TimeFilm.exe`（整个文件夹拷走即可，无需 Python 环境）。

开发版：双击 `启动时光成影.bat`（自动创建 venv 并安装依赖），或：

```
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt
venv\Scripts\python TimeFilm.py
```

## 打包

使用 Nuitka 编译为独立程序（内存有限时保持 jobs=2 并禁用 LTO/onefile 压缩）：

```
venv\Scripts\python -m nuitka --standalone --enable-plugin=tk-inter ^
  --windows-console-mode=disable --jobs=2 --lto=no ^
  --windows-icon-from-ico=icon.ico --include-data-files=icon.ico=icon.ico ^
  --assume-yes-for-downloads --output-filename=TimeFilm.exe --output-dir=build ^
  TimeFilm.py
```

## 依赖

- Python 3.12+ / opencv-python / numpy
- ffmpeg（缺失时程序可自动下载安装）
