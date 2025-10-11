# WatermarkApp.py
import sys
import os
import json
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QListWidget, QPushButton, QSlider, 
                             QLabel, QFileDialog, QLineEdit, QComboBox, 
                             QListWidgetItem, QGroupBox, QSpinBox, QMessageBox,
                             QGridLayout)
from PyQt6.QtGui import QPixmap, QImage, QColor, QDragEnterEvent, QDropEvent, QMouseEvent
from PyQt6.QtCore import Qt, QSize, QByteArray, QSettings

# 导入核心处理模块
from WatermarkerCore import WatermarkerCore

# --- 常量 ---
PREVIEW_SIZE = (500, 500)
SETTINGS_FILE = 'watermark_template.json'

class ImageLabel(QLabel):
    """
    自定义 QLabel，用于显示预览图，并支持水印的拖拽定位
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMouseTracking(True)
        self.dragging = False
        self.watermark_size = (100, 30) # 模拟水印的尺寸

    def mousePressEvent(self, event: QMouseEvent):
        """鼠标按下时，开始拖拽"""
        if event.button() == Qt.MouseButton.LeftButton:
            # 简单判断是否在模拟水印范围内
            if self.watermark_rect.contains(event.pos()):
                self.dragging = True
                self.drag_start_pos = event.pos() - self.watermark_rect.topLeft()
                self.parent().parent().update_preview(event.pos().x(), event.pos().y())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        """鼠标移动时，更新水印位置并实时预览"""
        if self.dragging:
            new_x = event.pos().x() - self.drag_start_pos.x()
            new_y = event.pos().y() - self.drag_start_pos.y()
            # 限制在图片范围内 (此处简化处理，实际应考虑水印尺寸)
            new_x = max(0, min(new_x, self.width() - self.watermark_size[0]))
            new_y = max(0, min(new_y, self.height() - self.watermark_size[1]))
            
            # 通知主窗口更新设置并刷新预览
            self.parent().parent().update_preview(new_x, new_y)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        """鼠标释放时，结束拖拽"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.dragging = False
        super().mouseReleaseEvent(event)

    @property
    def watermark_rect(self):
        """计算当前水印的模拟矩形区域"""
        # 假设水印的中心点是 (position_x, position_y)
        settings = self.parent().parent().watermark_settings
        x = settings.get('position_x', 50)
        y = settings.get('position_y', 50)
        
        # 简单矩形用于拖拽判断
        return QRect(x, y, self.watermark_size[0], self.watermark_size[1])


class WatermarkApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Python 水印处理应用")
        self.core = WatermarkerCore()
        self.imported_files = []
        self.current_file = None
        
        # 默认水印设置
        self.watermark_settings = {
            'text_content': 'Sample Watermark',
            'opacity': 0.6,
            'font_size': 48,
            'text_color_rgb': (0, 0, 0), # 黑色
            'position_x': 50,
            'position_y': 50,
            'output_format': 'PNG',
            'jpeg_quality': 95,
            'naming_rule': 'suffix', # 'retain', 'prefix', 'suffix'
            'name_modifier': '_watermarked',
            'scale_percent': 1.0 # 缩放百分比
        }
        
        self.template_manager = {}
        
        self.load_templates()
        self.load_last_settings()

        self.init_ui()
        self.setAcceptDrops(True) # 启用主窗口的拖放

    def init_ui(self):
        """初始化主界面布局"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # 1. 左侧：文件列表和导入
        left_panel = QVBoxLayout()
        self.file_list = QListWidget()
        self.file_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.file_list.setIconSize(QSize(60, 60))
        self.file_list.itemClicked.connect(self.select_file)
        
        btn_import_files = QPushButton("导入图片/文件夹")
        btn_import_files.clicked.connect(self.import_files_dialog)
        
        left_panel.addWidget(QLabel("已导入文件:"))
        left_panel.addWidget(self.file_list)
        left_panel.addWidget(btn_import_files)

        # 2. 中间：预览区
        center_panel = QVBoxLayout()
        self.preview_label = ImageLabel(self)
        self.preview_label.setFixedSize(QSize(*PREVIEW_SIZE))
        center_panel.addWidget(QLabel("实时预览:"))
        center_panel.addWidget(self.preview_label)
        
        # 3. 右侧：设置区
        right_panel = QVBoxLayout()
        
        # 水印设置 (GroupBox)
        self.setup_watermark_settings(right_panel)
        # 布局设置
        self.setup_layout_settings(right_panel)
        # 导出设置
        self.setup_export_settings(right_panel)
        # 模板管理
        self.setup_template_management(right_panel)

        right_panel.addStretch(1) # 填充剩余空间

        main_layout.addLayout(left_panel, 1)
        main_layout.addLayout(center_panel, 3)
        main_layout.addLayout(right_panel, 2)
        
        self.resize(1200, 800)

    def setup_watermark_settings(self, layout):
        """配置文本水印设置控件"""
        group = QGroupBox("水印内容与样式")
        g_layout = QGridLayout()

        # 文本内容
        g_layout.addWidget(QLabel("文本:"), 0, 0)
        self.txt_content = QLineEdit(self.watermark_settings['text_content'])
        self.txt_content.textChanged.connect(lambda t: self.update_setting('text_content', t))
        g_layout.addWidget(self.txt_content, 0, 1)

        # 透明度
        g_layout.addWidget(QLabel("透明度:"), 1, 0)
        self.slider_opacity = QSlider(Qt.Orientation.Horizontal)
        self.slider_opacity.setRange(0, 100)
        self.slider_opacity.setValue(int(self.watermark_settings['opacity'] * 100))
        self.slider_opacity.valueChanged.connect(lambda v: self.update_setting('opacity', v / 100))
        g_layout.addWidget(self.slider_opacity, 1, 1)
        
        # 字体大小
        g_layout.addWidget(QLabel("字号:"), 2, 0)
        self.spin_font_size = QSpinBox()
        self.spin_font_size.setRange(10, 200)
        self.spin_font_size.setValue(self.watermark_settings['font_size'])
        self.spin_font_size.valueChanged.connect(lambda v: self.update_setting('font_size', v))
        g_layout.addWidget(self.spin_font_size, 2, 1)

        group.setLayout(g_layout)
        layout.addWidget(group)

    def setup_layout_settings(self, layout):
        """配置水印位置设置控件"""
        group = QGroupBox("水印布局")
        g_layout = QGridLayout()
        
        # 九宫格预设位置
        positions = [
            ('上左', 0, 0), ('上中', 0, 1), ('上右', 0, 2),
            ('中左', 1, 0), ('居中', 1, 1), ('中右', 1, 2),
            ('下左', 2, 0), ('下中', 2, 1), ('下右', 2, 2)
        ]
        
        for i, (name, row, col) in enumerate(positions):
            btn = QPushButton(name)
            # 简化：点击预设按钮，将水印移动到指定像素点（假设 50 边距）
            btn.clicked.connect(lambda _, r=row, c=col: self.set_preset_position(r, c))
            g_layout.addWidget(btn, row, col)
            
        group.setLayout(g_layout)
        layout.addWidget(group)

    def set_preset_position(self, row, col):
        """根据九宫格设置水印的绝对像素位置 (简化)"""
        # 这是一个简化的映射，实际应根据图片尺寸计算
        w, h = PREVIEW_SIZE
        margin = 50
        
        x = 0
        if col == 0: x = margin # 左
        elif col == 1: x = (w - 100) // 2 # 中
        elif col == 2: x = w - 100 - margin # 右
        
        y = 0
        if row == 0: y = margin # 上
        elif row == 1: y = (h - 30) // 2 # 中
        elif row == 2: y = h - 30 - margin # 下
        
        self.update_setting('position_x', x)
        self.update_setting('position_y', y)
        
    def setup_export_settings(self, layout):
        """配置导出设置控件"""
        group = QGroupBox("导出设置")
        g_layout = QGridLayout()

        # 导出格式
        g_layout.addWidget(QLabel("格式:"), 0, 0)
        self.combo_format = QComboBox()
        self.combo_format.addItems(["PNG", "JPEG"])
        self.combo_format.currentTextChanged.connect(lambda t: self.update_setting('output_format', t))
        g_layout.addWidget(self.combo_format, 0, 1)

        # JPEG 质量
        g_layout.addWidget(QLabel("JPEG 质量:"), 1, 0)
        self.slider_quality = QSlider(Qt.Orientation.Horizontal)
        self.slider_quality.setRange(0, 100)
        self.slider_quality.setValue(self.watermark_settings['jpeg_quality'])
        self.slider_quality.valueChanged.connect(lambda v: self.update_setting('jpeg_quality', v))
        g_layout.addWidget(self.slider_quality, 1, 1)
        
        # 命名规则
        g_layout.addWidget(QLabel("命名规则:"), 2, 0)
        self.combo_naming = QComboBox()
        self.combo_naming.addItems(["保留原文件名", "添加前缀", "添加后缀"])
        self.combo_naming.currentIndexChanged.connect(self.set_naming_rule)
        g_layout.addWidget(self.combo_naming, 2, 1)

        g_layout.addWidget(QLabel("前缀/后缀:"), 3, 0)
        self.txt_modifier = QLineEdit(self.watermark_settings['name_modifier'])
        self.txt_modifier.textChanged.connect(lambda t: self.update_setting('name_modifier', t))
        g_layout.addWidget(self.txt_modifier, 3, 1)
        
        # 导出按钮
        btn_export = QPushButton("批量导出文件")
        btn_export.clicked.connect(self.export_all_files)
        g_layout.addWidget(btn_export, 4, 0, 1, 2)
        
        group.setLayout(g_layout)
        layout.addWidget(group)
        
    def setup_template_management(self, layout):
        """配置模板管理控件"""
        group = QGroupBox("水印模板")
        g_layout = QGridLayout()
        
        g_layout.addWidget(QLabel("模板名:"), 0, 0)
        self.txt_template_name = QLineEdit()
        g_layout.addWidget(self.txt_template_name, 0, 1)

        btn_save_template = QPushButton("保存模板")
        btn_save_template.clicked.connect(self.save_template)
        g_layout.addWidget(btn_save_template, 1, 0)

        self.combo_template = QComboBox()
        self.combo_template.addItems(self.template_manager.keys())
        self.combo_template.currentTextChanged.connect(self.load_template)
        g_layout.addWidget(self.combo_template, 1, 1)
        
        group.setLayout(g_layout)
        layout.addWidget(group)

    # --- 文件处理与导入 ---

    def dragEnterEvent(self, event: QDragEnterEvent):
        """拖拽进入事件：检查是否包含文件或目录"""
        if event.mimeData().hasUrls():
            # 确保拖入的是图片文件
            if any(url.toLocalFile().lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.tiff')) 
                   or os.path.isdir(url.toLocalFile()) 
                   for url in event.mimeData().urls()):
                event.acceptProposedAction()
    
    def dropEvent(self, event: QDropEvent):
        """拖放释放事件：处理文件导入"""
        for url in event.mimeData().urls():
            filepath = url.toLocalFile()
            if os.path.isdir(filepath):
                self.import_folder(filepath)
            else:
                self.add_file_to_list(filepath)

    def import_files_dialog(self):
        """通过对话框导入文件或文件夹"""
        # 允许选择多个文件
        file_paths, _ = QFileDialog.getOpenFileNames(self, "选择图片", "", 
                                                    "图片文件 (*.png *.jpg *.jpeg *.bmp *.tiff);;所有文件 (*)")
        for path in file_paths:
            self.add_file_to_list(path)

        # 允许选择文件夹
        folder_path = QFileDialog.getExistingDirectory(self, "选择包含图片的文件夹")
        if folder_path:
            self.import_folder(folder_path)

    def import_folder(self, folder_path):
        """导入整个文件夹中的图片"""
        supported_formats = ('.png', '.jpg', '.jpeg', '.bmp', '.tiff')
        for filename in os.listdir(folder_path):
            if filename.lower().endswith(supported_formats):
                filepath = os.path.join(folder_path, filename)
                self.add_file_to_list(filepath)
    
    def add_file_to_list(self, filepath):
        """将单个文件添加到列表和核心模块"""
        if filepath in self.imported_files:
            return
            
        normalized_path = self.core.load_image(filepath)
        if normalized_path:
            self.imported_files.append(normalized_path)
            
            # 获取缩略图数据
            byte_arr = self.core.get_preview_image(normalized_path, max_size=(60, 60))
            pixmap = QPixmap()
            pixmap.loadFromData(QByteArray(byte_arr))

            # 添加到 QListWidget
            item = QListWidgetItem(os.path.basename(normalized_path))
            item.setIcon(QIcon(pixmap))
            item.setData(Qt.ItemDataRole.UserRole, normalized_path) # 存储完整路径
            self.file_list.addItem(item)
            
            # 如果是第一个文件，自动选中并预览
            if not self.current_file:
                self.file_list.setCurrentItem(item)
                self.select_file(item)

    def select_file(self, item):
        """选中列表中的文件进行预览"""
        self.current_file = item.data(Qt.ItemDataRole.UserRole)
        self.update_preview()

    # --- 预览与设置同步 ---

    def update_setting(self, key, value):
        """更新水印设置并触发预览刷新"""
        self.watermark_settings[key] = value
        self.update_preview()
        
    def update_preview(self, x=None, y=None):
        """刷新预览图"""
        if self.current_file is None:
            return

        if x is not None:
            self.watermark_settings['position_x'] = x
        if y is not None:
            self.watermark_settings['position_y'] = y
        
        # 1. 应用水印 (获取 PIL Image)
        watermarked_pil_img = self.core.apply_watermark(self.current_file, self.watermark_settings)
        if not watermarked_pil_img:
            return

        # 2. 缩放用于预览
        preview_img = watermarked_pil_img.copy()
        preview_img.thumbnail(PREVIEW_SIZE)
        
        # 3. PIL Image -> QPixmap
        byte_arr = self.core._pil_to_qbytearray(preview_img)
        pixmap = QPixmap()
        pixmap.loadFromData(QByteArray(byte_arr))
        
        self.preview_label.setPixmap(pixmap)
        # 更新 ImageLabel 的水印模拟尺寸
        # (需要根据实际文本计算，此处简化处理)
        # self.preview_label.watermark_size = (calculated_w, calculated_h) 

    # --- 导出逻辑 ---

    def set_naming_rule(self, index):
        """设置导出命名规则"""
        rules = ['retain', 'prefix', 'suffix']
        self.update_setting('naming_rule', rules[index])

    def export_all_files(self):
        """批量导出所有文件"""
        if not self.imported_files:
            QMessageBox.warning(self, "警告", "请先导入图片。")
            return

        # 选择输出文件夹
        output_folder = QFileDialog.getExistingDirectory(self, "选择输出文件夹")
        if not output_folder:
            return

        # 检查是否导出到原文件夹 (默认禁止)
        for filepath in self.imported_files:
            original_dir = os.path.dirname(filepath)
            if os.path.normpath(output_folder) == os.path.normpath(original_dir):
                QMessageBox.critical(self, "错误", "为防止覆盖，禁止导出到原图片文件夹。请选择其他目录。")
                return
        
        success_count = 0
        total_count = len(self.imported_files)
        
        for filepath in self.imported_files:
            # 1. 重新应用水印，确保使用最新设置
            pil_image = self.core.apply_watermark(filepath, self.watermark_settings)
            if not pil_image: continue

            # 2. 计算新文件名
            original_name = os.path.splitext(os.path.basename(filepath))[0]
            modifier = self.watermark_settings['name_modifier']
            rule = self.watermark_settings['naming_rule']
            
            new_filename = original_name
            if rule == 'prefix':
                new_filename = modifier + original_name
            elif rule == 'suffix':
                new_filename = original_name + modifier
            
            # 3. 导出
            success, result = self.core.export_image(
                pil_image=pil_image,
                output_folder=output_folder,
                filename=new_filename,
                output_format=self.watermark_settings['output_format'],
                jpeg_quality=self.watermark_settings['jpeg_quality'],
                scale_percent=self.watermark_settings['scale_percent']
            )
            if success:
                success_count += 1

        QMessageBox.information(self, "完成", f"成功导出 {success_count}/{total_count} 个文件到:\n{output_folder}")

    # --- 配置管理 ---
    
    def save_template(self):
        """保存当前设置为模板"""
        template_name = self.txt_template_name.text().strip()
        if not template_name:
            QMessageBox.warning(self, "警告", "请输入模板名称。")
            return
            
        self.template_manager[template_name] = self.watermark_settings.copy()
        
        # 刷新 ComboBox
        if template_name not in [self.combo_template.itemText(i) for i in range(self.combo_template.count())]:
            self.combo_template.addItem(template_name)
        
        self.save_templates_to_file()
        QMessageBox.information(self, "成功", f"模板 '{template_name}' 已保存。")

    def load_template(self, template_name):
        """加载已保存的模板"""
        if template_name not in self.template_manager:
            return
            
        settings = self.template_manager[template_name]
        
        # 1. 更新内部字典
        self.watermark_settings.update(settings)
        
        # 2. 更新所有 GUI 控件的值
        self.txt_content.setText(self.watermark_settings['text_content'])
        self.slider_opacity.setValue(int(self.watermark_settings['opacity'] * 100))
        self.spin_font_size.setValue(self.watermark_settings['font_size'])
        self.slider_quality.setValue(self.watermark_settings['jpeg_quality'])
        self.txt_modifier.setText(self.watermark_settings['name_modifier'])
        self.combo_format.setCurrentText(self.watermark_settings['output_format'])
        
        # 3. 触发预览刷新
        self.update_preview()
        
    def save_templates_to_file(self):
        """保存模板管理器到本地文件"""
        try:
            with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.template_manager, f, indent=4)
        except Exception as e:
            print(f"Error saving templates: {e}")

    def load_templates(self):
        """从本地文件加载模板管理器"""
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                    self.template_manager = json.load(f)
            except Exception as e:
                print(f"Error loading templates: {e}")

    def load_last_settings(self):
        """程序启动时加载上次关闭时的设置或默认模板"""
        if 'Last_Session' in self.template_manager:
            self.load_template('Last_Session')
        elif self.template_manager:
            # 加载第一个模板作为默认
            self.load_template(next(iter(self.template_manager)))


    def closeEvent(self, event):
        """程序关闭时，保存当前设置为 'Last_Session' 模板"""
        self.template_manager['Last_Session'] = self.watermark_settings.copy()
        self.save_templates_to_file()
        super().closeEvent(event)

# --- 运行主应用 ---
if __name__ == '__main__':
    # 确保 QRect 在 ImageLabel 中可用
    from PyQt6.QtCore import QRect 
    # 确保 QIcon 在 add_file_to_list 中可用
    from PyQt6.QtGui import QIcon 

    app = QApplication(sys.argv)
    window = WatermarkApp()
    window.show()
    sys.exit(app.exec())