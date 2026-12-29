# Petit Français · 法语生活闯关

一个面向法语初学者的生活场景闯关小游戏。项目以单文件 HTML 交付，下载后用浏览器打开即可离线游玩，支持手机和电脑。

在线体验：<https://surecc.github.io/petit-francais-game/>

## 功能

- 6 个生活场景：咖啡馆、面包店与市场、街头问路、餐厅点餐、看房与租房、健康与紧急求助
- 30 道四选一闯关题，每关 5 题；答对 3 / 4 / 5 题分别获得 1 / 2 / 3 星
- 每关 3 步预习课：词汇、句式、语法，包含小互动和场景插画
- 每关 32 条场景词汇：8 个核心词 + 24 个延伸词/短语，延伸词按每批 8 条加载
- 本场景收藏夹，收藏的词汇会保存在浏览器本地
- 遮住中文自测：可逐词揭示、重新遮住或一次显示全部释义
- 内嵌法语神经原声，支持女声 / 男声切换，无需联网或系统语音包
- 学习进度、星星和收藏通过 `localStorage` 持久化

## 直接游玩

下载 [`index.html`](index.html) 后双击打开即可。页面内的插画、样式、脚本、音频均已内联，不需要安装依赖或启动服务器。

## 项目结构

```text
.
├── index.html              # 可直接游玩的单文件成品
├── tools/
│   └── build_audio.py      # 提取法语文本并生成、回写内嵌音频
├── .gitignore
└── README.md
```

## 更新法语发音

`index.html` 已经包含全部音频。只有新增或修改需要朗读的法语文本时，才需要重新生成：

```bash
pip install edge-tts
python3 tools/build_audio.py --concurrency 8
```

脚本依赖本机的 Node.js 提取课程文本，并使用 `edge-tts` 生成女声 `fr-FR-YvetteNeural` 与男声 `fr-FR-YvesNeural`。音频缓存默认位于 `/tmp/petit-francais-audio-cache`。

## 技术说明

- 原生 HTML / CSS / JavaScript，无运行时依赖
- 场景插画使用内联 SVG
- 音频采用预生成 MP3 并以内联 Base64 数据嵌入，保证单文件离线可用
- 适配桌面、平板和手机窄屏
