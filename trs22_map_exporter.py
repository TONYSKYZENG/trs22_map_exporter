import sys
import os
import math
import json
import io
from PIL import Image
import numpy as np
import requests

from PyQt5.QtCore import Qt, QThread, pyqtSignal, QCoreApplication
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QSpinBox, QComboBox, QLineEdit, QPushButton, QProgressBar, QTextEdit,
    QFileDialog, QGroupBox, QSplitter, QMessageBox
)
from PyQt5.QtWebEngineWidgets import QWebEngineView


# ----------------------------------------------------------------------
# 1. 地图交互 HTML 模版
# ----------------------------------------------------------------------
MAP_HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8" />
    <title>OpenStreetMap Exporter</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet.draw/1.0.4/leaflet.draw.css" />
    <style>
        html, body, #map { width: 100%; height: 100%; margin: 0; padding: 0; }
    </style>
</head>
<body>
    <div id="map"></div>
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet.draw/1.0.4/leaflet.draw.js"></script>
    <script>
        var map = L.map('map').setView([39.9042, 116.4074], 12);
        
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            maxZoom: 19,
            attribution: '© OpenStreetMap contributors'
        }).addTo(map);

        var drawnItems = new L.FeatureGroup();
        map.addLayer(drawnItems);

        var drawControl = new L.Control.Draw({
            draw: {
                polyline: false, polygon: false, circle: false,
                marker: false, circlemarker: false,
                rectangle: { shapeOptions: { color: '#ff7800', weight: 2 } }
            },
            edit: { featureGroup: drawnItems, remove: true }
        });
        map.addControl(drawControl);

        var currentBounds = null;

        map.on(L.Draw.Event.CREATED, function (e) {
            drawnItems.clearLayers();
            var layer = e.layer;
            drawnItems.addLayer(layer);
            var bounds = layer.getBounds();
            currentBounds = {
                south: bounds.getSouth(),
                west: bounds.getWest(),
                north: bounds.getNorth(),
                east: bounds.getEast()
            };
        });

        map.on(L.Draw.Event.DELETED, function (e) {
            currentBounds = null;
        });

        function getBounds() {
            return JSON.stringify(currentBounds);
        }
    </script>
</body>
</html>
"""


# ----------------------------------------------------------------------
# 2. 多语言字典与 Qt 原生翻译 helper
# ----------------------------------------------------------------------
CURRENT_LANG = "zh_CN"

I18N = {
    "zh_CN": {
        "WINDOW_TITLE": "TRS22 地形/地图 16-Bit 切片生成工具",
        "LANG_LABEL": "界面语言 / Language:",
        "GROUP_API": "1. OpenTopography 凭证",
        "LABEL_API": "OpenTopography API Key:",
        "PLACEHOLDER_API": "在此粘贴输入你的 API Token",
        "GROUP_PARAM": "2. 切片与 Asset 参数",
        "LABEL_PREFIX": "资源命名前缀:",
        "LABEL_BASE_LEN": "单个 Asset 边长 (含 Base 块数):",
        "LABEL_RESOLUTION": "单个 Asset 图像分辨率 (2^n):",
        "GROUP_PATH": "3. 根文件夹选择",
        "BTN_BROWSE": "选择导出保存的根文件夹...",
        "BTN_EXPORT": "开始下载并生成 TRS22 Assets",
        "GROUP_LOG": "4. 状态日志",
        "MSG_WARN": "警告",
        "MSG_NO_KEY": "请输入 OpenTopography API Key！",
        "MSG_NO_DIR": "请指定导出的根文件夹！",
        "MSG_NO_BOUNDS": "请在右侧地图上框选目标区域！",
        "MSG_FINISH": "提示",
        "MSG_ERROR": "错误",
        "LOG_STAGE1": "=== 阶段 1: 计算对齐边界与物理网格 ===",
        "LOG_STAGE2": "\n=== 阶段 2: 一次性批量下载 DEM 高程数据 ===",
        "LOG_STAGE3": "\n=== 阶段 3: 一次性批量下载 OSM 彩色底图 ===",
        "LOG_STAGE4": "\n=== 阶段 4: 本地二次切片与资源导出 ===",
        "LOG_DONE": "处理完成！成功导出 {count} 个符合 TRS22 严谨规范的 Assets。"
    },
    "en_US": {
        "WINDOW_TITLE": "TRS22 Terrain/Map 16-Bit Tile Generator",
        "LANG_LABEL": "Language / 界面语言:",
        "GROUP_API": "1. OpenTopography Credentials",
        "LABEL_API": "OpenTopography API Key:",
        "PLACEHOLDER_API": "Paste your API Token here",
        "GROUP_PARAM": "2. Slicing & Asset Options",
        "LABEL_PREFIX": "Asset Name Prefix:",
        "LABEL_BASE_LEN": "Asset Side Length (Baseboard Count):",
        "LABEL_RESOLUTION": "Asset Image Resolution (2^n):",
        "GROUP_PATH": "3. Root Output Directory",
        "BTN_BROWSE": "Select Output Root Directory...",
        "BTN_EXPORT": "Start Downloading & Generate TRS22 Assets",
        "GROUP_LOG": "4. Execution Log",
        "MSG_WARN": "Warning",
        "MSG_NO_KEY": "Please enter your OpenTopography API Key!",
        "MSG_NO_DIR": "Please specify the root output directory!",
        "MSG_NO_BOUNDS": "Please draw a bounding box on the map!",
        "MSG_FINISH": "Information",
        "MSG_ERROR": "Error",
        "LOG_STAGE1": "=== Stage 1: Calculating Aligned Grid & Bounding Box ===",
        "LOG_STAGE2": "\n=== Stage 2: Batch Downloading DEM Data from OpenTopography ===",
        "LOG_STAGE3": "\n=== Stage 3: Batch Downloading OSM Base Color Map ===",
        "LOG_STAGE4": "\n=== Stage 4: Local Re-slicing & Asset Export ===",
        "LOG_DONE": "Done! Successfully exported {count} TRS22 compliant Assets."
    }
}

def tr(key):
    """借助 Qt 的 QCoreApplication.translate 轮子机制进行多语言转换"""
    lang_dict = I18N.get(CURRENT_LANG, I18N["zh_CN"])
    text = lang_dict.get(key, key)
    return QCoreApplication.translate("TRSExporter", text)


# ----------------------------------------------------------------------
# 3. 坐标转换工具函数
# ----------------------------------------------------------------------
def latlon_to_meters(lat, lon):
    """将经纬度转换为 WebMercator 墨卡托投影米数 (EPSG:3857)"""
    r_major = 6378137.0
    x = r_major * math.radians(lon)
    scale = x / lon if lon != 0 else 0
    y = 180.0 / math.pi * math.log(math.tan(math.pi / 4.0 + math.radians(lat) / 2.0)) * (scale if scale != 0 else r_major * math.pi / 180.0)
    return x, y

def meters_to_latlon(x, y):
    """墨卡托投影米数转经纬度 (EPSG:3857 -> WGS84)"""
    r_major = 6378137.0
    lon = math.degrees(x / r_major)
    lat = math.degrees(2.0 * math.atan(math.exp(y / r_major)) - math.pi / 2.0)
    return lat, lon

def latlon_to_tile(lat, lon, zoom):
    """经纬度转瓦片坐标"""
    lat_rad = math.radians(lat)
    n = 2.0 ** zoom
    xtile = int((lon + 180.0) / 360.0 * n)
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return xtile, ytile


# ----------------------------------------------------------------------
# 4. 后台线程：大块下载与切片逻辑
# ----------------------------------------------------------------------
class WorkerThread(QThread):
    progress_signal = pyqtSignal(int, int) # cur, max
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)

    def __init__(self, bounds, base_side_length, asset_resolution, asset_prefix, api_key, output_dir):
        super().__init__()
        self.bounds = bounds
        self.base_side_length = base_side_length
        self.asset_resolution = asset_resolution
        self.asset_prefix = asset_prefix
        self.api_key = api_key
        self.output_dir = output_dir

    def run(self):
        try:
            self.log_signal.emit(tr("LOG_STAGE1"))
            
            min_x, min_y = latlon_to_meters(self.bounds['south'], self.bounds['west'])
            max_x, max_y = latlon_to_meters(self.bounds['north'], self.bounds['east'])
            
            width_m = abs(max_x - min_x)
            height_m = abs(max_y - min_y)
            BASE_SIZE_M = 720.0
            
            cols_base = max(1, math.ceil(width_m / BASE_SIZE_M))
            rows_base = max(1, math.ceil(height_m / BASE_SIZE_M))
            
            max_x_adj = min_x + cols_base * BASE_SIZE_M
            min_y_adj = max_y - rows_base * BASE_SIZE_M
            
            total_width_m = abs(max_x_adj - min_x)
            total_height_m = abs(max_y - min_y_adj)

            s_lat_full, w_lon_full = meters_to_latlon(min_x, min_y_adj)
            n_lat_full, e_lon_full = meters_to_latlon(max_x_adj, max_y)

            self.log_signal.emit(f"Span: {total_width_m:.0f}m x {total_height_m:.0f}m ({cols_base}x{rows_base} Baseboard Grid)")
            
            # 2. 获取全区 DEM
            self.log_signal.emit(tr("LOG_STAGE2"))
            full_dem_grid = self.fetch_full_opentopography_dem(s_lat_full, w_lon_full, n_lat_full, e_lon_full)
            
            # 3. 获取全区 OSM 原图
            self.log_signal.emit(tr("LOG_STAGE3"))
            full_color_map = self.fetch_full_osm_color_map(s_lat_full, w_lon_full, n_lat_full, e_lon_full)

            # 4. 本地切片
            self.log_signal.emit(tr("LOG_STAGE4"))
            slice_cols = math.ceil(cols_base / self.base_side_length)
            slice_rows = math.ceil(rows_base / self.base_side_length)
            total_assets = slice_cols * slice_rows
            
            asset_physical_size_m = self.base_side_length * BASE_SIZE_M
            self.log_signal.emit(f"Target Assets: {slice_cols} Cols x {slice_rows} Rows = {total_assets} Assets")

            g_min, g_max = np.min(full_dem_grid), np.max(full_dem_grid)

            completed = 0
            self.progress_signal.emit(0, total_assets)

            dem_height_px, dem_width_px = full_dem_grid.shape
            osm_width_px, osm_height_px = full_color_map.size

            for r in range(slice_rows):
                for c in range(slice_cols):
                    chunk_name = f"{self.asset_prefix}_r{r}c{c}"
                    
                    x0_ratio = (c * asset_physical_size_m) / total_width_m
                    x1_ratio = min(1.0, ((c + 1) * asset_physical_size_m) / total_width_m)
                    y0_ratio = (r * asset_physical_size_m) / total_height_m
                    y1_ratio = min(1.0, ((r + 1) * asset_physical_size_m) / total_height_m)

                    # A. 切割 DEM 高程网格
                    r_start = int(y0_ratio * dem_height_px)
                    r_end = max(r_start + 1, int(y1_ratio * dem_height_px))
                    c_start = int(x0_ratio * dem_width_px)
                    c_end = max(c_start + 1, int(x1_ratio * dem_width_px))

                    sub_grid = full_dem_grid[r_start:r_end, c_start:c_end]
                    
                    if g_max > g_min:
                        norm_grid = ((sub_grid - g_min) / (g_max - g_min) * 65535.0).astype(np.uint16)
                    else:
                        norm_grid = np.zeros_like(sub_grid, dtype=np.uint16)

                    dem_sub_img = Image.fromarray(norm_grid, mode='I;16').resize(
                        (self.asset_resolution, self.asset_resolution), Image.Resampling.BILINEAR
                    )

                    # B. 切割 OSM 彩色底图
                    crop_box = (
                        int(x0_ratio * osm_width_px),
                        int(y0_ratio * osm_height_px),
                        int(x1_ratio * osm_width_px),
                        int(y1_ratio * osm_height_px)
                    )
                    color_sub_img = full_color_map.crop(crop_box).resize(
                        (self.asset_resolution, self.asset_resolution), Image.Resampling.BILINEAR
                    )

                    # C. 导出 TRS22 Asset
                    self.build_trs22_asset(chunk_name, dem_sub_img, color_sub_img)

                    completed += 1
                    self.progress_signal.emit(completed, total_assets)

            done_msg = tr("LOG_DONE").format(count=total_assets)
            self.finished_signal.emit(True, done_msg)

        except Exception as e:
            self.log_signal.emit(f"Error: {str(e)}")
            self.finished_signal.emit(False, str(e))

    def fetch_full_opentopography_dem(self, south, west, north, east):
        url = "https://portal.opentopography.org/API/globaldem"
        params = {
            'demtype': 'SRTMGL1',
            'south': south, 'west': west,
            'north': north, 'east': east,
            'outputFormat': 'AAIGrid',
            'API_Key': self.api_key
        }
        resp = requests.get(url, params=params, timeout=60)
        if resp.status_code == 200 and not resp.text.startswith("Error") and "Unauthorized" not in resp.text:
            lines = resp.text.strip().split('\n')
            data_lines = [l for l in lines if not l.startswith(('ncols', 'nrows', 'xllcorner', 'yllcorner', 'cellsize', 'NODATA_value'))]
            grid = np.loadtxt(io.StringIO('\n'.join(data_lines)))
            self.log_signal.emit(f" -> DEM Success! Grid Size: {grid.shape[1]}x{grid.shape[0]}")
            return grid
        else:
            raise Exception(f"OpenTopography Download Failed: {resp.text[:150]}")

    def fetch_full_osm_color_map(self, south, west, north, east):
        zoom = 15
        x0, y0 = latlon_to_tile(north, west, zoom)
        x1, y1 = latlon_to_tile(south, east, zoom)
        
        x_min, x_max = min(x0, x1), max(x0, x1)
        y_min, y_max = min(y0, y1), max(y0, y1)

        tile_w = (x_max - x_min + 1) * 256
        tile_h = (y_max - y_min + 1) * 256
        stitched = Image.new('RGB', (tile_w, tile_h), color=(240, 240, 240))

        headers = {'User-Agent': 'PyQt5-TRS22-Exporter/10.0'}
        for x in range(x_min, x_max + 1):
            for y in range(y_min, y_max + 1):
                url = f"https://tile.openstreetmap.org/{zoom}/{x}/{y}.png"
                try:
                    r = requests.get(url, headers=headers, timeout=5)
                    if r.status_code == 200:
                        tile_img = Image.open(io.BytesIO(r.content)).convert('RGB')
                        stitched.paste(tile_img, ((x - x_min) * 256, (y - y_min) * 256))
                except Exception:
                    pass

        return stitched

    def build_trs22_asset(self, chunk_name, dem_16bit_img, color_map_img):
        asset_dir = os.path.join(self.output_dir, chunk_name)
        os.makedirs(asset_dir, exist_ok=True)
        
        disp_filename = "displacement.png"
        disp_path = os.path.join(asset_dir, disp_filename)
        dem_16bit_img.save(disp_path, format="PNG")
        
        color_path = os.path.join(asset_dir, "map_color_preview.png")
        color_map_img.save(color_path, format="PNG")
        
        kuid_num = 100000 + (abs(hash(chunk_name)) % 800000)
        
        config_content = f"""kuid                                    <kuid:401543:{kuid_num}>
kind                                    "groundbrush"
username                                "{chunk_name}"
trainz-build                            2.9
displacement-bitmap                     "{disp_filename}"

kuid-table
{{
}}
"""
        with open(os.path.join(asset_dir, "config.txt"), "w", encoding="utf-8") as f:
            f.write(config_content)


# ----------------------------------------------------------------------
# 5. 主界面 UI 逻辑
# ----------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1200, 850)

        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)

        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter)

        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_panel.setMaximumWidth(420)

        # 0. 语言选择下拉框
        lang_layout = QHBoxLayout()
        self.lbl_lang = QLabel()
        self.combo_lang = QComboBox()
        self.combo_lang.addItems(["简体中文", "English"])
        self.combo_lang.currentIndexChanged.connect(self.change_language)
        lang_layout.addWidget(self.lbl_lang)
        lang_layout.addWidget(self.combo_lang)
        left_layout.addLayout(lang_layout)

        # 1. API Key
        self.api_group = QGroupBox()
        api_layout = QVBoxLayout(self.api_group)
        self.lbl_api = QLabel()
        self.txt_api_key = QLineEdit()
        api_layout.addWidget(self.lbl_api)
        api_layout.addWidget(self.txt_api_key)
        left_layout.addWidget(self.api_group)

        # 2. 参数设置
        self.param_group = QGroupBox()
        param_layout = QVBoxLayout(self.param_group)

        h_layout_name = QHBoxLayout()
        self.lbl_prefix = QLabel()
        self.txt_prefix = QLineEdit("map_tile")
        h_layout_name.addWidget(self.lbl_prefix)
        h_layout_name.addWidget(self.txt_prefix)
        param_layout.addLayout(h_layout_name)

        h_layout1 = QHBoxLayout()
        self.lbl_base_len = QLabel()
        self.spin_base_length = QSpinBox()
        self.spin_base_length.setRange(1, 10)
        self.spin_base_length.setValue(1)
        h_layout1.addWidget(self.lbl_base_len)
        h_layout1.addWidget(self.spin_base_length)
        param_layout.addLayout(h_layout1)

        h_layout2 = QHBoxLayout()
        self.lbl_resolution = QLabel()
        self.combo_resolution = QComboBox()
        self.combo_resolution.addItems(["256", "512", "1024", "2048", "4096"])
        self.combo_resolution.setCurrentText("1024")
        h_layout2.addWidget(self.lbl_resolution)
        h_layout2.addWidget(self.combo_resolution)
        param_layout.addLayout(h_layout2)

        left_layout.addWidget(self.param_group)

        # 3. 根目录选择
        self.path_group = QGroupBox()
        path_layout = QVBoxLayout(self.path_group)

        self.txt_output_dir = QLineEdit()
        self.txt_output_dir.setReadOnly(True)
        self.btn_browse = QPushButton()
        self.btn_browse.clicked.connect(self.select_output_dir)

        path_layout.addWidget(self.txt_output_dir)
        path_layout.addWidget(self.btn_browse)
        left_layout.addWidget(self.path_group)

        # 4. 执行按钮
        self.btn_export = QPushButton()
        self.btn_export.setStyleSheet("font-weight: bold; font-size: 14px; height: 38px; background-color: #007ACC; color: white;")
        self.btn_export.clicked.connect(self.start_export_process)
        left_layout.addWidget(self.btn_export)

        # 5. 进度条与日志
        self.log_group = QGroupBox()
        log_layout = QVBoxLayout(self.log_group)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        log_layout.addWidget(self.progress_bar)

        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        log_layout.addWidget(self.txt_log)

        left_layout.addWidget(self.log_group)

        # 右侧地图
        self.web_view = QWebEngineView()
        self.web_view.setHtml(MAP_HTML)

        splitter.addWidget(left_panel)
        splitter.addWidget(self.web_view)
        splitter.setSizes([400, 800])

        # 初始化应用界面文本
        self.retranslateUi()

    def change_language(self, index):
        global CURRENT_LANG
        CURRENT_LANG = "zh_CN" if index == 0 else "en_US"
        self.retranslateUi()

    def retranslateUi(self):
        """Qt 原生 retranslateUi 刷新界面中所有可翻译文本"""
        self.setWindowTitle(tr("WINDOW_TITLE"))
        self.lbl_lang.setText(tr("LANG_LABEL"))
        self.api_group.setTitle(tr("GROUP_API"))
        self.lbl_api.setText(tr("LABEL_API"))
        self.txt_api_key.setPlaceholderText(tr("PLACEHOLDER_API"))
        
        self.param_group.setTitle(tr("GROUP_PARAM"))
        self.lbl_prefix.setText(tr("LABEL_PREFIX"))
        self.lbl_base_len.setText(tr("LABEL_BASE_LEN"))
        self.lbl_resolution.setText(tr("LABEL_RESOLUTION"))
        
        self.path_group.setTitle(tr("GROUP_PATH"))
        self.btn_browse.setText(tr("BTN_BROWSE"))
        self.btn_export.setText(tr("BTN_EXPORT"))
        self.log_group.setTitle(tr("GROUP_LOG"))

    def select_output_dir(self):
        dir_path = QFileDialog.getExistingDirectory(self, tr("GROUP_PATH"))
        if dir_path:
            self.txt_output_dir.setText(dir_path)

    def append_log(self, text):
        self.txt_log.append(text)

    def update_progress(self, current, total):
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)

    def start_export_process(self):
        api_key = self.txt_api_key.text().strip()
        if not api_key:
            QMessageBox.warning(self, tr("MSG_WARN"), tr("MSG_NO_KEY"))
            return

        output_dir = self.txt_output_dir.text().strip()
        if not output_dir:
            QMessageBox.warning(self, tr("MSG_WARN"), tr("MSG_NO_DIR"))
            return

        self.web_view.page().runJavaScript("getBounds();", self.handle_bounds_callback)

    def handle_bounds_callback(self, bounds_json_str):
        if not bounds_json_str or bounds_json_str == "null":
            QMessageBox.warning(self, tr("MSG_WARN"), tr("MSG_NO_BOUNDS"))
            return

        bounds = json.loads(bounds_json_str)
        base_side_length = self.spin_base_length.value()
        asset_resolution = int(self.combo_resolution.currentText())
        asset_prefix = self.txt_prefix.text().strip() or "map_tile"
        api_key = self.txt_api_key.text().strip()
        output_dir = self.txt_output_dir.text().strip()

        self.btn_export.setEnabled(False)
        self.txt_log.clear()

        self.worker = WorkerThread(bounds, base_side_length, asset_resolution, asset_prefix, api_key, output_dir)
        self.worker.log_signal.connect(self.append_log)
        self.worker.progress_signal.connect(self.update_progress)
        self.worker.finished_signal.connect(self.on_export_finished)
        self.worker.start()

    def on_export_finished(self, success, message):
        self.btn_export.setEnabled(True)
        if success:
            QMessageBox.information(self, tr("MSG_FINISH"), message)
        else:
            QMessageBox.critical(self, tr("MSG_ERROR"), f"{tr('MSG_ERROR')}:\n{message}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())