# WatermarkApp.py
import sys
import os
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QListWidget, QPushButton, QSlider, 
                             QLabel, QFileDialog, QLineEdit, QComboBox, 
                             QListWidgetItem, QGroupBox, QSpinBox, QMessageBox,
                             QGridLayout, QColorDialog, QTabWidget, QCheckBox)
from PyQt6.QtGui import QPixmap, QImage, QColor, QDragEnterEvent, QDropEvent, QMouseEvent, QIcon
from PyQt6.QtCore import Qt, QSize, QByteArray, QRect, QPoint
from typing import Tuple, Dict, Any, Optional
from WatermarkerCore import WatermarkerCore
from utils import find_system_fonts, load_templates, save_templates

PREVIEW_SIZE = (600, 600)
THUMBNAIL_SIZE = (60, 60)

class PreviewLabel(QLabel):
    """
    自定义 QLabel，用于显示预览图，并支持水印的拖拽定位
    """
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMouseTracking(True)
        self.dragging = False
        self.drag_start_offset = QPoint(0, 0)
        
        self.main_app = parent
        self.watermark_width = 100 # 估算或计算的水印尺寸
        self.watermark_height = 30 
        self.update_cursor()

    def update_cursor(self, hovering: bool = False):
        """根据是否在水印上设置不同的光标"""
        if hovering:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            wm_rect = self.watermark_rect_preview()
            if wm_rect.contains(event.pos()):
                self.dragging = True
                self.drag_start_offset = event.pos() - wm_rect.topLeft()
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        wm_rect = self.watermark_rect_preview()
        
        if self.dragging:
            # 1. 计算新的预览像素坐标 (New_Px)
            new_px_x = event.pos().x() - self.drag_start_offset.x()
            new_px_y = event.pos().y() - self.drag_start_offset.y()
            
            # 2. 限制在预览边界内 (使用 self.pixmap().size() 得到实际图片在 label 上的显示尺寸)
            preview_w = self.pixmap().width() if self.pixmap() else self.width()
            preview_h = self.pixmap().height() if self.pixmap() else self.height()
            
            wm_w, wm_h = self.main_app.get_watermark_size_preview()
            
            new_px_x = max(0, min(new_px_x, preview_w - wm_w))
            new_px_y = max(0, min(new_px_y, preview_h - wm_h))
            
            # 3. 转换为百分比坐标 (New_Perc)
            new_perc_x = new_px_x / preview_w
            new_perc_y = new_px_y / preview_h
            
            # 4. 通知主窗口更新设置并刷新预览 (更新百分比坐标)
            self.main_app.update_preview(x_perc=new_perc_x, y_perc=new_perc_y)
            
        else:
            self.update_cursor(wm_rect.contains(event.pos()))
            
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        """鼠标释放时，结束拖拽"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.dragging = False
            self.update_cursor(self.watermark_rect_preview().contains(event.pos()))
        super().mouseReleaseEvent(event)

    # def watermark_rect(self) -> QRect:
    #     """计算当前水印的模拟矩形区域（用于拖拽判断）"""
    #     settings = self.main_app.watermark_settings
    #     x = settings.get('position_x', 50)
    #     y = settings.get('position_y', 50)
    #     # 注意：此处尺寸是估算的，精确计算需要知道字体大小和文本内容
    #     return QRect(x, y, self.watermark_width, self.watermark_height)
    
    # 重命名方法以表示它返回的是预览图上的像素矩形
    def watermark_rect_preview(self) -> QRect:
        """计算水印在预览图上的像素矩形区域（用于拖拽判断）"""
        settings = self.main_app.watermark_settings
        
        preview_w = self.pixmap().width() if self.pixmap() else self.width()
        preview_h = self.pixmap().height() if self.pixmap() else self.height()
        wm_w, wm_h = self.main_app.get_watermark_size_preview()
        
        # 从百分比 (0.0-1.0) 转换回像素
        perc_x = settings.get('position_x', 0.05)
        perc_y = settings.get('position_y', 0.05)
        
        x = int(preview_w * perc_x)
        y = int(preview_h * perc_y)
        
        # 实时更新 PreviewLabel 内部估算的尺寸
        self.watermark_width = wm_w
        self.watermark_height = wm_h
        
        return QRect(x, y, wm_w, wm_h)

class WatermarkApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Python 终极水印工具 (PyQt6 + Pillow)")
        self.core = WatermarkerCore()
        self.imported_files: List[str] = []
        self.current_file: Optional[str] = None
        self.system_fonts = find_system_fonts()
        
        # 默认水印设置 (包含所有高级功能参数)
        self.watermark_settings = {
            'wm_type': 'text',
            'text_content': 'Watermark Sample',
            'opacity': 0.6,
            'rotation_angle': 0,
            'position_x': 0.05,
            'position_y': 0.05,
            
            # Text Advanced
            'font_path': 'arial.ttf',
            'font_size': 48,
            'is_bold': False,
            'is_italic': False,
            'text_color_rgb': (0, 0, 0),
            'stroke_width': 0,
            'stroke_color_rgb': (255, 255, 255),
            
            # Image Advanced
            'logo_path': '',
            'image_scale': 0.1,
            
            # Export Settings
            'output_format': 'PNG',
            'jpeg_quality': 95,
            'naming_rule': 'suffix', 
            'name_modifier': '_wm',
            'scale_percent': 1.0,
            'scale_width': 0,
            'scale_height': 0
        }
        

        self.template_manager = load_templates()
        
        self.init_ui()
        self.setAcceptDrops(True)
        self.load_last_settings()

    # 新增方法：获取水印在预览图上的像素尺寸
    def get_watermark_size_preview(self) -> Tuple[int, int]:
        """
        估算水印在 '预览图' 上的像素尺寸。
        这需要使用核心逻辑估算原始水印尺寸，然后按预览比例缩放。
        """
        if self.current_file is None:
            return (100, 30)

        # 1. 获取原始图片的尺寸
        orig_img = self.core.current_images.get(self.current_file)
        if not orig_img: return (100, 30)
        orig_w, orig_h = orig_img.size

        # 2. 核心逻辑估算水印的原始像素尺寸
        wm_w_orig, wm_h_orig = self.core.get_watermark_size(self.watermark_settings)
        
        # 3. 计算预览图的缩放比例
        # 假设 PREVIEW_SIZE 是 (600, 600)，PreviewLabel 内部会进行缩放。
        # 此处简化为基于宽度缩放（更精确应考虑 Fit 模式下的实际缩放比例）
        preview_w = self.preview_label.width()
        
        # 估算预览图的缩放系数
        scale_factor = preview_w / orig_w
        
        wm_w_preview = int(wm_w_orig * scale_factor)
        wm_h_preview = int(wm_h_orig * scale_factor)

        return (wm_w_preview, wm_h_preview)

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # 1. 左侧：文件列表和导入
        left_panel = QVBoxLayout()
        self.file_list = QListWidget()
        self.file_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.file_list.setIconSize(QSize(*THUMBNAIL_SIZE))
        self.file_list.itemClicked.connect(self.select_file)
        
        btn_import_files = QPushButton("导入图片/文件夹")
        btn_import_files.clicked.connect(self.import_files_dialog)
        
        left_panel.addWidget(QLabel("已导入文件:"))
        left_panel.addWidget(self.file_list)
        left_panel.addWidget(btn_import_files)

        # 2. 中间：预览区
        center_panel = QVBoxLayout()
        self.preview_label = PreviewLabel(self)
        self.preview_label.setFixedSize(QSize(*PREVIEW_SIZE))
        center_panel.addWidget(QLabel("实时预览 (可拖拽水印):"))
        center_panel.addWidget(self.preview_label)
        
        # 3. 右侧：设置区
        right_panel = QVBoxLayout()
        self.tab_widget = QTabWidget()
        
        self.setup_watermark_tabs()
        self.setup_layout_settings(self.tab_layout)
        self.setup_export_settings(self.tab_export)
        self.setup_template_management(self.tab_template)

        right_panel.addWidget(self.tab_widget)
        right_panel.addStretch(1)

        main_layout.addLayout(left_panel, 1)
        main_layout.addLayout(center_panel, 3)
        main_layout.addLayout(right_panel, 3)
        
        self.resize(1300, 800)

    def setup_watermark_tabs(self):
        """配置水印类型切换"""
        self.tab_layout = QWidget()
        self.tab_export = QWidget()
        self.tab_template = QWidget()

        self.tab_widget.addTab(self.tab_layout, "布局与位置")
        self.tab_widget.addTab(self.tab_export, "导出设置")
        self.tab_widget.addTab(self.tab_template, "配置模板")

        # 水印类型 Tab
        tab_wm_type = QTabWidget()
        self.tab_widget.addTab(tab_wm_type, "水印样式")

        # 文本水印面板
        text_widget = QWidget()
        self.setup_text_watermark_settings(QVBoxLayout(text_widget))
        tab_wm_type.addTab(text_widget, "文本水印")
        tab_wm_type.currentChanged.connect(self.switch_watermark_type)

        # 图片水印面板
        image_widget = QWidget()
        self.setup_image_watermark_settings(QVBoxLayout(image_widget))
        tab_wm_type.addTab(image_widget, "图片水印")


    def setup_text_watermark_settings(self, layout: QVBoxLayout):
        """配置文本水印设置 (包含所有高级功能)"""
        
        # 内容
        g_content = QGroupBox("内容与透明度")
        g_layout_c = QGridLayout()
        g_layout_c.addWidget(QLabel("文本:"), 0, 0)
        self.txt_content = QLineEdit(self.watermark_settings['text_content'])
        self.txt_content.textChanged.connect(lambda t: self.update_setting('text_content', t, wm_type='text'))
        g_layout_c.addWidget(self.txt_content, 0, 1)

        g_layout_c.addWidget(QLabel("透明度(%):"), 1, 0)
        self.slider_opacity = QSlider(Qt.Orientation.Horizontal)
        self.slider_opacity.setRange(0, 100)
        self.slider_opacity.setValue(int(self.watermark_settings['opacity'] * 100))
        self.slider_opacity.valueChanged.connect(lambda v: self.update_setting('opacity', v / 100, wm_type='text'))
        g_layout_c.addWidget(self.slider_opacity, 1, 1)
        g_content.setLayout(g_layout_c)
        layout.addWidget(g_content)
        
        # 字体
        g_font = QGroupBox("字体与颜色 (高级)")
        g_layout_f = QGridLayout()
        
        # 字体选择
        g_layout_f.addWidget(QLabel("字体:"), 0, 0)
        self.combo_font = QComboBox()
        self.combo_font.addItems(self.system_fonts)
        if self.watermark_settings['font_path'] in self.system_fonts:
            self.combo_font.setCurrentText(self.watermark_settings['font_path'])
        self.combo_font.currentTextChanged.connect(lambda t: self.update_setting('font_path', t, wm_type='text'))
        g_layout_f.addWidget(self.combo_font, 0, 1)

        # 字号
        g_layout_f.addWidget(QLabel("字号:"), 1, 0)
        self.spin_font_size = QSpinBox()
        self.spin_font_size.setRange(10, 200)
        self.spin_font_size.setValue(self.watermark_settings['font_size'])
        self.spin_font_size.valueChanged.connect(lambda v: self.update_setting('font_size', v, wm_type='text'))
        g_layout_f.addWidget(self.spin_font_size, 1, 1)
        
        # 颜色
        g_layout_f.addWidget(QLabel("主颜色:"), 2, 0)
        self.btn_color = QPushButton("选择颜色")
        self.btn_color.clicked.connect(lambda: self.select_color('text_color_rgb', self.btn_color))
        self.update_color_button(self.btn_color, self.watermark_settings['text_color_rgb'])
        g_layout_f.addWidget(self.btn_color, 2, 1)
        
        g_font.setLayout(g_layout_f)
        layout.addWidget(g_font)
        
        # 样式 (阴影/描边)
        g_style = QGroupBox("描边样式 (高级)")
        g_layout_s = QGridLayout()
        
        g_layout_s.addWidget(QLabel("描边宽度:"), 0, 0)
        self.spin_stroke_width = QSpinBox()
        self.spin_stroke_width.setRange(0, 10)
        self.spin_stroke_width.setValue(self.watermark_settings['stroke_width'])
        self.spin_stroke_width.valueChanged.connect(lambda v: self.update_setting('stroke_width', v, wm_type='text'))
        g_layout_s.addWidget(self.spin_stroke_width, 0, 1)
        
        g_layout_s.addWidget(QLabel("描边颜色:"), 1, 0)
        self.btn_stroke_color = QPushButton("选择颜色")
        self.btn_stroke_color.clicked.connect(lambda: self.select_color('stroke_color_rgb', self.btn_stroke_color))
        self.update_color_button(self.btn_stroke_color, self.watermark_settings['stroke_color_rgb'])
        g_layout_s.addWidget(self.btn_stroke_color, 1, 1)
        
        g_style.setLayout(g_layout_s)
        layout.addWidget(g_style)
        
        layout.addStretch(1)

    def setup_image_watermark_settings(self, layout: QVBoxLayout):
        """配置图片水印设置 (高级功能)"""
        
        g_logo = QGroupBox("图片水印配置")
        g_layout_l = QGridLayout()

        g_layout_l.addWidget(QLabel("Logo 文件:"), 0, 0)
        self.txt_logo_path = QLineEdit(self.watermark_settings.get('logo_path', ''))
        self.txt_logo_path.setReadOnly(True)
        g_layout_l.addWidget(self.txt_logo_path, 0, 1)
        
        btn_select_logo = QPushButton("选择 Logo (PNG)")
        btn_select_logo.clicked.connect(self.select_logo_file)
        g_layout_l.addWidget(btn_select_logo, 1, 0, 1, 2)
        
        g_layout_l.addWidget(QLabel("相对缩放(%):"), 2, 0)
        self.slider_img_scale = QSlider(Qt.Orientation.Horizontal)
        self.slider_img_scale.setRange(1, 100) # 1% to 100% of image width/height
        self.slider_img_scale.setValue(int(self.watermark_settings['image_scale'] * 100))
        self.slider_img_scale.valueChanged.connect(lambda v: self.update_setting('image_scale', v / 100, wm_type='image'))
        g_layout_l.addWidget(self.slider_img_scale, 2, 1)
        
        # 透明度 slider_opacity 已在文本水印中，此处共用
        g_layout_l.addWidget(QLabel("整体透明度(%):"), 3, 0)
        g_layout_l.addWidget(self.slider_opacity, 3, 1) # 共用控件
        
        g_logo.setLayout(g_layout_l)
        layout.addWidget(g_logo)
        layout.addStretch(1)

    def setup_layout_settings(self, widget: QWidget):
        """配置水印布局、位置和旋转"""
        main_layout = QVBoxLayout(widget)

        # 旋转 (高级)
        g_rotate = QGroupBox("旋转 (高级)")
        g_layout_r = QGridLayout()
        g_layout_r.addWidget(QLabel("角度:"), 0, 0)
        self.spin_rotation = QSpinBox()
        self.spin_rotation.setRange(0, 360)
        self.spin_rotation.setValue(self.watermark_settings['rotation_angle'])
        self.spin_rotation.valueChanged.connect(lambda v: self.update_setting('rotation_angle', v))
        g_layout_r.addWidget(self.spin_rotation, 0, 1)
        g_rotate.setLayout(g_layout_r)
        main_layout.addWidget(g_rotate)

        # 预设位置
        g_position = QGroupBox("预设位置")
        g_layout_p = QGridLayout()
        positions = [
            ('TL', 0, 0), ('TC', 0, 1), ('TR', 0, 2),
            ('ML', 1, 0), ('CC', 1, 1), ('MR', 1, 2),
            ('BL', 2, 0), ('BC', 2, 1), ('BR', 2, 2)
        ]
        for i, (name, row, col) in enumerate(positions):
            btn = QPushButton(name)
            btn.setFixedSize(QSize(40, 30))
            btn.clicked.connect(lambda _, r=row, c=col: self.set_preset_position(r, c))
            g_layout_p.addWidget(btn, row, col)
        g_position.setLayout(g_layout_p)
        main_layout.addWidget(g_position)

        main_layout.addStretch(1)

    def setup_export_settings(self, widget: QWidget):
        """配置导出设置 (包含所有高级功能)"""
        g_layout = QGridLayout(widget)

        # 格式与质量
        g_layout.addWidget(QLabel("输出格式:"), 0, 0)
        self.combo_format = QComboBox()
        self.combo_format.addItems(["PNG", "JPEG"])
        self.combo_format.currentTextChanged.connect(lambda t: self.update_setting('output_format', t))
        g_layout.addWidget(self.combo_format, 0, 1)

        g_layout.addWidget(QLabel("JPEG 质量:"), 1, 0)
        self.slider_quality = QSlider(Qt.Orientation.Horizontal)
        self.slider_quality.setRange(0, 100)
        self.slider_quality.setValue(self.watermark_settings['jpeg_quality'])
        self.slider_quality.valueChanged.connect(lambda v: self.update_setting('jpeg_quality', v))
        g_layout.addWidget(self.slider_quality, 1, 1)

        # 尺寸调整 (高级)
        g_scale = QGroupBox("图片尺寸调整 (高级)")
        g_layout_s = QGridLayout()
        
        g_layout_s.addWidget(QLabel("百分比缩放:"), 0, 0)
        self.spin_scale_percent = QSpinBox()
        self.spin_scale_percent.setRange(1, 300)
        self.spin_scale_percent.setValue(int(self.watermark_settings['scale_percent'] * 100))
        self.spin_scale_percent.valueChanged.connect(self.set_export_scale_percent)
        g_layout_s.addWidget(self.spin_scale_percent, 0, 1)
        g_layout_s.addWidget(QLabel("%"), 0, 2)
        
        g_layout_s.addWidget(QLabel("按宽度缩放:"), 1, 0)
        self.spin_scale_width = QSpinBox()
        self.spin_scale_width.setRange(0, 8000)
        self.spin_scale_width.setSpecialValueText("0 (保持原尺寸)")
        self.spin_scale_width.valueChanged.connect(self.set_export_scale_width)
        g_layout_s.addWidget(self.spin_scale_width, 1, 1)

        g_layout_s.addWidget(QLabel("按高度缩放:"), 2, 0)
        self.spin_scale_height = QSpinBox()
        self.spin_scale_height.setRange(0, 8000)
        self.spin_scale_height.setSpecialValueText("0 (保持原尺寸)")
        self.spin_scale_height.valueChanged.connect(self.set_export_scale_height)
        g_layout_s.addWidget(self.spin_scale_height, 2, 1)
        
        g_scale.setLayout(g_layout_s)
        g_layout.addWidget(g_scale, 2, 0, 1, 2)


        # 命名规则
        g_naming = QGroupBox("文件命名")
        g_layout_n = QGridLayout()
        g_layout_n.addWidget(QLabel("规则:"), 0, 0)
        self.combo_naming = QComboBox()
        self.combo_naming.addItems(["保留原名", "添加前缀", "添加后缀"])
        self.combo_naming.currentIndexChanged.connect(self.set_naming_rule)
        g_layout_n.addWidget(self.combo_naming, 0, 1)

        g_layout_n.addWidget(QLabel("前/后缀:"), 1, 0)
        self.txt_modifier = QLineEdit(self.watermark_settings['name_modifier'])
        self.txt_modifier.textChanged.connect(lambda t: self.update_setting('name_modifier', t))
        g_layout_n.addWidget(self.txt_modifier, 1, 1)
        g_naming.setLayout(g_layout_n)
        g_layout.addWidget(g_naming, 3, 0, 1, 2)

        # 导出按钮
        btn_export = QPushButton("批量导出文件")
        btn_export.clicked.connect(self.export_all_files)
        g_layout.addWidget(btn_export, 4, 0, 1, 2)

    def setup_template_management(self, widget: QWidget):
        """配置模板管理"""
        g_layout = QGridLayout(widget)
        
        g_layout.addWidget(QLabel("模板名:"), 0, 0)
        self.txt_template_name = QLineEdit()
        g_layout.addWidget(self.txt_template_name, 0, 1)

        btn_save_template = QPushButton("保存当前模板")
        btn_save_template.clicked.connect(self.save_template)
        g_layout.addWidget(btn_save_template, 1, 0)

        self.combo_template = QComboBox()
        self.combo_template.addItems(self.template_manager.keys())
        self.combo_template.currentTextChanged.connect(self.load_template)
        g_layout.addWidget(self.combo_template, 1, 1)

        btn_delete_template = QPushButton("删除选中模板")
        btn_delete_template.clicked.connect(self.delete_template)
        g_layout.addWidget(btn_delete_template, 2, 0, 1, 2)
        
        g_layout.setRowStretch(3, 1)

    # --- 交互事件处理 ---
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
    
    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            filepath = url.toLocalFile()
            if os.path.isdir(filepath):
                self.import_folder(filepath)
            else:
                self.add_file_to_list(filepath)

    def import_files_dialog(self):
        file_paths, _ = QFileDialog.getOpenFileNames(self, "选择图片", "", 
                                                    "图片文件 (*.png *.jpg *.jpeg *.bmp *.tiff);;所有文件 (*)")
        for path in file_paths:
            self.add_file_to_list(path)

        folder_path = QFileDialog.getExistingDirectory(self, "选择包含图片的文件夹")
        if folder_path:
            self.import_folder(folder_path)

    def import_folder(self, folder_path):
        supported_formats = ('.png', '.jpg', '.jpeg', '.bmp', '.tiff')
        for filename in os.listdir(folder_path):
            if filename.lower().endswith(supported_formats):
                filepath = os.path.join(folder_path, filename)
                self.add_file_to_list(filepath)
    
    def add_file_to_list(self, filepath):
        if os.path.normpath(filepath) in self.imported_files:
            return
            
        normalized_path = self.core.load_image(filepath)
        if normalized_path:
            self.imported_files.append(normalized_path)
            
            # 获取缩略图数据并转换为 QPixmap
            byte_arr = self.core.get_preview_data(normalized_path, THUMBNAIL_SIZE, self.watermark_settings)
            pixmap = QPixmap()
            pixmap.loadFromData(QByteArray(byte_arr))

            item = QListWidgetItem(os.path.basename(normalized_path))
            item.setIcon(QIcon(pixmap))
            item.setData(Qt.ItemDataRole.UserRole, normalized_path) 
            self.file_list.addItem(item)
            
            if not self.current_file:
                self.file_list.setCurrentItem(item)
                self.select_file(item)

    def select_file(self, item):
        self.current_file = item.data(Qt.ItemDataRole.UserRole)
        self.update_preview()

    def select_color(self, setting_key: str, button: QPushButton):
        """打开颜色选择器并更新设置"""
        initial_rgb = self.watermark_settings[setting_key]
        initial_color = QColor(*initial_rgb)
        
        color = QColorDialog.getColor(initial_color, self, "选择颜色")
        if color.isValid():
            r, g, b, _ = color.getRgb()
            new_rgb = (r, g, b)
            self.update_setting(setting_key, new_rgb)
            self.update_color_button(button, new_rgb)
            
    def update_color_button(self, button: QPushButton, rgb: Tuple[int, int, int]):
        """根据 RGB 值更新按钮背景色"""
        style = f"background-color: rgb({rgb[0]}, {rgb[1]}, {rgb[2]});"
        button.setStyleSheet(style)
        
    def switch_watermark_type(self, index: int):
        """切换文本水印或图片水印"""
        wm_type = 'text' if index == 0 else 'image'
        self.update_setting('wm_type', wm_type)
        
    def select_logo_file(self):
        """选择图片水印文件"""
        logo_path, _ = QFileDialog.getOpenFileName(self, "选择 Logo 图片", "", 
                                                   "PNG 图片 (*.png);;所有文件 (*)")
        if logo_path:
            if self.core.load_logo_watermark(logo_path):
                self.update_setting('logo_path', logo_path, wm_type='image')
                self.txt_logo_path.setText(os.path.basename(logo_path))
            else:
                QMessageBox.critical(self, "错误", "无法加载 Logo 文件，请确保它是有效的 PNG 格式。")

    def set_export_scale_percent(self, value: int):
        """设置导出百分比缩放，并清除其他缩放模式"""
        self.update_setting('scale_percent', value / 100)
        self.spin_scale_width.setValue(0)
        self.spin_scale_height.setValue(0)

    def set_export_scale_width(self, value: int):
        """设置按宽度缩放，并清除其他缩放模式"""
        if value > 0:
            self.update_setting('scale_width', value)
            self.spin_scale_percent.setValue(100)
            self.spin_scale_height.setValue(0)
        else:
            self.update_setting('scale_width', 0)

    def set_export_scale_height(self, value: int):
        """设置按高度缩放，并清除其他缩放模式"""
        if value > 0:
            self.update_setting('scale_height', value)
            self.spin_scale_percent.setValue(100)
            self.spin_scale_width.setValue(0)
        else:
            self.update_setting('scale_height', 0)
        
    # --- 预览与设置同步 ---

    def update_setting(self, key: str, value: Any, wm_type: Optional[str] = None):
        """更新水印设置并触发预览刷新"""
        self.watermark_settings[key] = value
        if wm_type:
             self.watermark_settings['wm_type'] = wm_type
        self.update_preview()
        
    def update_preview(self, x_perc: Optional[float] = None, y_perc: Optional[float] = None):
        """刷新预览图 (现在接收百分比坐标)"""
        if self.current_file is None:
            self.preview_label.clear()
            return

        if x_perc is not None:
            self.watermark_settings['position_x'] = x_perc
        if y_perc is not None:
            self.watermark_settings['position_y'] = y_perc
        
        # 获取预览图数据
        byte_arr = self.core.get_preview_data(self.current_file, PREVIEW_SIZE, self.watermark_settings)
        if not byte_arr:
            return

        pixmap = QPixmap()
        pixmap.loadFromData(QByteArray(byte_arr))
        self.preview_label.setPixmap(pixmap)

    def set_preset_position(self, row: int, col: int):
        """
        修正九宫格逻辑：直接设置百分比坐标 (相对于图片左上角)
        """
        margin = 0.03 # 3% 的边距
        center = 0.50 # 50%
        
        # 1. X 轴百分比
        if col == 0: x_perc = margin # 左
        elif col == 1: x_perc = center # 中
        elif col == 2: x_perc = 1.0 - margin # 右
        
        # 2. Y 轴百分比
        if row == 0: y_perc = margin # 上
        elif row == 1: y_perc = center # 中
        elif row == 2: y_perc = 1.0 - margin # 下

        # 修正：将百分比调整到水印的 '左上角'
        # 我们希望水印 '中心' 在 0.5 处，或 '右边缘' 在 0.97 处。
        
        # 如果是中心或右侧对齐，需要减去水印自身宽度的一半或全部
        if self.current_file:
            orig_img = self.core.current_images.get(self.current_file)
            orig_w, orig_h = orig_img.size
            wm_w, wm_h = self.core.get_watermark_size(self.watermark_settings)
            
            # 考虑水印尺寸占原始图片的比例
            wm_w_perc = wm_w / orig_w
            wm_h_perc = wm_h / orig_h
            
            if col == 1: # 居中
                x_perc -= wm_w_perc / 2
            elif col == 2: # 居右
                x_perc -= wm_w_perc
                
            if row == 1: # 居中
                y_perc -= wm_h_perc / 2
            elif row == 2: # 居底
                y_perc -= wm_h_perc
        
        # 确保位置在 0 到 1 之间 (虽然理论上不会超出)
        x_perc = max(0.0, min(x_perc, 1.0))
        y_perc = max(0.0, min(y_perc, 1.0))

        self.update_setting('position_x', x_perc)
        self.update_setting('position_y', y_perc)

    # --- 导出逻辑 ---

    def set_naming_rule(self, index: int):
        rules = ['retain', 'prefix', 'suffix']
        self.update_setting('naming_rule', rules[index])

    def export_all_files(self):
        if not self.imported_files:
            QMessageBox.warning(self, "警告", "请先导入图片。")
            return

        output_folder = QFileDialog.getExistingDirectory(self, "选择输出文件夹")
        if not output_folder:
            return

        # 检查是否导出到原文件夹 (禁止)
        for filepath in self.imported_files:
            original_dir = os.path.dirname(filepath)
            if os.path.normpath(output_folder) == os.path.normpath(original_dir):
                QMessageBox.critical(self, "错误", "为防止覆盖，禁止导出到原图片文件夹。请选择其他目录。")
                return
        
        success_count = 0
        total_count = len(self.imported_files)
        
        for filepath in self.imported_files:
            pil_image = self.core.apply_watermark(filepath, self.watermark_settings)
            if not pil_image: continue

            # 计算新文件名
            original_name = os.path.splitext(os.path.basename(filepath))[0]
            modifier = self.watermark_settings['name_modifier']
            rule = self.watermark_settings['naming_rule']
            
            new_filename = original_name
            if rule == 'prefix':
                new_filename = modifier + original_name
            elif rule == 'suffix':
                new_filename = original_name + modifier
            
            # 导出
            success, result = self.core.export_image(
                pil_image=pil_image,
                output_folder=output_folder,
                filename=new_filename,
                output_format=self.watermark_settings['output_format'],
                jpeg_quality=self.watermark_settings['jpeg_quality'],
                scale_percent=self.watermark_settings['scale_percent'],
                scale_width=self.watermark_settings['scale_width'],
                scale_height=self.watermark_settings['scale_height']
            )
            if success:
                success_count += 1
            else:
                 print(f"Export Error for {filepath}: {result}")


        QMessageBox.information(self, "完成", f"成功导出 {success_count}/{total_count} 个文件到:\n{output_folder}")

    # --- 模板管理 ---
    
    def save_template(self):
        template_name = self.txt_template_name.text().strip()
        if not template_name:
            QMessageBox.warning(self, "警告", "请输入模板名称。")
            return
            
        self.template_manager[template_name] = self.watermark_settings.copy()
        
        if template_name not in [self.combo_template.itemText(i) for i in range(self.combo_template.count())]:
            self.combo_template.addItem(template_name)
        
        save_templates(self.template_manager)
        QMessageBox.information(self, "成功", f"模板 '{template_name}' 已保存。")

    def load_template(self, template_name: str):
        if not template_name or template_name not in self.template_manager:
            return
            
        settings = self.template_manager[template_name]
        
        # 1. 更新内部字典
        self.watermark_settings.update(settings)
        
        # 2. 更新所有 GUI 控件的值
        self.txt_content.setText(self.watermark_settings.get('text_content', ''))
        self.slider_opacity.setValue(int(self.watermark_settings.get('opacity', 0.6) * 100))
        self.spin_rotation.setValue(self.watermark_settings.get('rotation_angle', 0))
        self.spin_font_size.setValue(self.watermark_settings.get('font_size', 48))
        self.spin_stroke_width.setValue(self.watermark_settings.get('stroke_width', 0))
        self.update_color_button(self.btn_color, self.watermark_settings.get('text_color_rgb', (0,0,0)))
        self.update_color_button(self.btn_stroke_color, self.watermark_settings.get('stroke_color_rgb', (255,255,255)))

        self.txt_logo_path.setText(os.path.basename(self.watermark_settings.get('logo_path', '')))
        self.slider_img_scale.setValue(int(self.watermark_settings.get('image_scale', 0.1) * 100))
        
        self.slider_quality.setValue(self.watermark_settings.get('jpeg_quality', 95))
        self.txt_modifier.setText(self.watermark_settings.get('name_modifier', '_wm'))
        self.combo_format.setCurrentText(self.watermark_settings.get('output_format', 'PNG'))
        
        self.spin_scale_percent.setValue(int(self.watermark_settings.get('scale_percent', 1.0) * 100))
        self.spin_scale_width.setValue(self.watermark_settings.get('scale_width', 0))
        self.spin_scale_height.setValue(self.watermark_settings.get('scale_height', 0))
        
        # 3. 字体和水印类型 ComboBox
        self.combo_font.setCurrentText(self.watermark_settings.get('font_path', 'arial.ttf'))
        self.tab_widget.widget(3).setCurrentIndex(0 if self.watermark_settings.get('wm_type', 'text') == 'text' else 1)
        
        # 4. 重新加载 Logo 到 Core
        if self.watermark_settings.get('logo_path'):
            self.core.load_logo_watermark(self.watermark_settings['logo_path'])
            
        # 5. 触发预览刷新
        self.update_preview()

    def delete_template(self):
        template_name = self.combo_template.currentText()
        if not template_name or template_name == 'Last_Session':
            QMessageBox.warning(self, "警告", "请选择一个有效的模板，且不能删除 Last_Session。")
            return

        if QMessageBox.question(self, "确认删除", f"确定删除模板 '{template_name}' 吗？") == QMessageBox.StandardButton.Yes:
            del self.template_manager[template_name]
            self.combo_template.removeItem(self.combo_template.currentIndex())
            save_templates(self.template_manager)
            QMessageBox.information(self, "成功", "模板已删除。")

    def load_last_settings(self):
        """程序启动时加载 'Last_Session' 设置"""
        if 'Last_Session' in self.template_manager:
            self.load_template('Last_Session')
        elif self.template_manager:
            self.load_template(next(iter(self.template_manager)))


    def closeEvent(self, event):
        """程序关闭时，保存当前设置为 'Last_Session' 模板"""
        self.template_manager['Last_Session'] = self.watermark_settings.copy()
        save_templates(self.template_manager)
        super().closeEvent(event)

# --- 运行主应用 ---
if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = WatermarkApp()
    window.show()
    sys.exit(app.exec())