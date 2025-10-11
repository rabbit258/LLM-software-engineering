# utils.py
import json
import os
from typing import Dict, Any, List

SETTINGS_FILE = 'watermark_templates.json'

def find_system_fonts() -> List[str]:
    """尝试查找系统字体，用于字体选择器"""
    font_paths = []
    # 简化的常见系统字体目录
    common_paths = [
        '/usr/share/fonts/truetype',  # Linux
        '/System/Library/Fonts',      # macOS
        'C:/Windows/Fonts'            # Windows
    ]
    
    for path in common_paths:
        if os.path.exists(path):
            for root, _, files in os.walk(path):
                for file in files:
                    if file.lower().endswith(('.ttf', '.otf')):
                        font_paths.append(os.path.join(root, file))
    
    # 返回文件名作为显示名称
    return [os.path.basename(p) for p in font_paths if 'arial' in p.lower() or 'heiti' in p.lower() or 'song' in p.lower() or 'simsun' in p.lower() or 'times' in p.lower()]

def load_templates() -> Dict[str, Any]:
    """从本地文件加载模板"""
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading templates: {e}")
    return {}

def save_templates(templates: Dict[str, Any]):
    """保存模板到本地文件"""
    try:
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(templates, f, indent=4)
    except Exception as e:
        print(f"Error saving templates: {e}")