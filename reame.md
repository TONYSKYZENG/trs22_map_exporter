# TRS22 GroundBrush Generator & Map Exporter
# TRS22 地形/地图 16-Bit 置换刷切片导出工具

[English](#english) | [简体中文](#简体中文)

---

<a name="english"></a>
## English

A lightweight, single-script PyQt5 application designed to generate 16-bit displacement heightmaps and OpenStreetMap base texture assets (`kind "groundbrush"`) for **Trainz Railroad Simulator 2022 (TRS22)**.

### Features
* **Interactive Map Selection**: Uses Leaflet.js within `QWebEngineView` to select geographic bounding boxes.
* **TRS22 Grid Alignment**: Automatically calculates and rounds bounds to 720m × 720m standard Trainz Baseboard sizes.
* **Batch Downloader**: Downloads full DEM raster grids from OpenTopography (SRTMGL1) and color map tiles from OpenStreetMap in a single batch to maximize speed and bypass rate limits.
* **High Precision 16-bit Heightmaps**: Generates pure 16-bit grayscale PNG heightmaps (`displacement.png`) and matching preview map images (`map_color_preview.png`).
* **Standard Asset Bundler**: Automatically creates Trainz-compliant Asset folders with valid `config.txt` and unique KUIDs.
* **Internationalization**: Native Qt multi-language support (English / Simplified Chinese) with live UI language switching.

### Requirements & Dependencies
* Python 3.8+
* `PyQt5`
* `PyQtWebEngine`
* `requests`
* `Pillow`
* `numpy`

```bash
pip install PyQt5 PyQtWebEngine requests pillow numpy
```

### Usage
1. Obtain a free API Key from [OpenTopography](https://portal.opentopography.org/).
2. Run the application:
   ```bash
   python trs22_map_exporter.py
   ```
3. Enter your OpenTopography API Key in the left panel.
4. Draw a rectangle area on the interactive map on the right.
5. Set your preferred Asset side length (in baseboard counts) and power-of-two image resolution (e.g., 1024x1024).
6. Select a root output directory and click **Start Downloading & Generate TRS22 Assets**.
7. Import the exported asset folders directly into Trainz Content Manager.

---

<a name="简体中文"></a>
## 简体中文

基于 PyQt5 开发的轻量化单文件图形工具，专为 **Trainz Railroad Simulator 2022 (TRS22)** 自动化抓取地图高程，生成 16-bit 高精度的置换刷地形资源 (`kind "groundbrush"`) 及配套彩色底图。

### 功能特性
* **地图交互框选**：通过 `QWebEngineView` 内嵌入 Leaflet.js 地图，支持鼠标在 OpenStreetMap 上自由框选矩形区域。
* **720m Base 板网格对齐**：自动对齐并向上舍入到 TRS22 标准的 720m × 720m Baseboard 规格。
* **大块批量并行抓取**：单次从 OpenTopography API 批量请求完整高程 DEM 矩阵及 OpenStreetMap 地图瓦片，最大化利用网络吞吐并防止触发 API 频率限制。
* **16 位纯灰度高程图**：自动生成 16 位深度的 `displacement.png` 高程置换图与相对应的彩色路线参照预览图 `map_color_preview.png`。
* **标准 Asset 打包**：自动按 `name_rXcY` 规整切片，并生成包含唯一 KUID 的合规 `config.txt` 资源目录。
* **Qt 多语言轮子**：内置 Qt 原生多语言机制（简体中文 / English），支持在界面实时无缝切换语言。

### 环境依赖
* Python 3.8+
* `PyQt5`
* `PyQtWebEngine`
* `requests`
* `Pillow`
* `numpy`

```bash
pip install PyQt5 PyQtWebEngine requests pillow numpy
```

### 使用步骤
1. 前往 [OpenTopography](https://portal.opentopography.org/) 免费申请一个 API Key。
2. 启动脚本：
   ```bash
   python trs22_map_exporter.py
   ```
3. 在左侧面板填入 OpenTopography API Key。
4. 在右侧交互地图上使用矩形框选工具选定目标区域。
5. 配置 Asset 边长（含多少个 720m Base 板）与 $2^n$ 图像分辨率（如 1024x1024）。
6. 指定输出根文件夹，点击 **开始下载并生成 TRS22 Assets**。
7. 生成结束后，将导出的文件夹直接拖入 TRS22 Content Manager（内容管理器）进行导入即可使用。