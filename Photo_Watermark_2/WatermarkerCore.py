# WatermarkerCore.py
from PIL import Image, ImageDraw, ImageFont, ImageChops
import os
import io
import math
from typing import Tuple, Dict, Any, Optional

class WatermarkerCore:
    def __init__(self):
        self.current_images: Dict[str, Image.Image] = {} # {filepath: PIL_Image}
        self.watermark_logo: Optional[Image.Image] = None

    def load_image(self, filepath: str) -> Optional[str]:
        """加载图片并转换为 RGBA 模式以支持透明度处理"""
        try:
            normalized_path = os.path.normpath(filepath)
            img = Image.open(normalized_path)
            # 转换为 RGBA 确保兼容水印层的透明度，即使原始是 RGB/L
            self.current_images[normalized_path] = img.convert("RGBA")
            return normalized_path
        except Exception as e:
            print(f"Error loading image {filepath}: {e}")
            return None

    def load_logo_watermark(self, filepath: str) -> bool:
        """加载图片水印 (Logo)，必须支持透明 PNG"""
        try:
            logo = Image.open(filepath).convert("RGBA")
            self.watermark_logo = logo
            return True
        except Exception as e:
            print(f"Error loading logo {filepath}: {e} - Logo must be a valid image file.")
            self.watermark_logo = None
            return False

    def _pil_to_qbytearray(self, pil_img: Image.Image) -> bytes:
        """将 PIL Image 转换为 QByteArray，供 PyQt6 的 QPixmap 使用"""
        byte_arr = io.BytesIO()
        pil_img.save(byte_arr, format='PNG') # 使用 PNG 格式确保保留透明度
        return byte_arr.getvalue()

    def get_preview_data(self, filepath: str, max_size: Tuple[int, int], settings: Dict[str, Any]) -> Optional[bytes]:
        """应用水印并返回用于 GUI 预览的 QByteArray 数据"""
        watermarked_pil_img = self.apply_watermark(filepath, settings)
        if not watermarked_pil_img:
            return None
        
        preview_img = watermarked_pil_img.copy()
        preview_img.thumbnail(max_size)
        
        return self._pil_to_qbytearray(preview_img)

    def _get_rotated_text(self, text: str, font: ImageFont.ImageFont, color: Tuple[int, int, int, int], 
                          stroke_width: int, stroke_color: Tuple[int, int, int, int], 
                          angle: float) -> Image.Image:
        """创建带有阴影/描边/旋转的文本图层"""
        
        # 1. 创建基础文本层 (足够大以容纳旋转后的内容)
        bbox = ImageDraw.Draw(Image.new('RGBA', (1, 1))).textbbox((0, 0), text, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
        
        # 旋转后尺寸会增加，为安全起见，尺寸至少为对角线长度
        diag = int(math.sqrt(text_w**2 + text_h**2) * 1.5)
        text_layer = Image.new('RGBA', (diag, diag), (0, 0, 0, 0))
        draw = ImageDraw.Draw(text_layer)
        
        # 计算绘制起点，使其居中
        start_x = (diag - text_w) // 2
        start_y = (diag - text_h) // 2

        # 2. 绘制描边/阴影 (简化为描边)
        if stroke_width > 0:
            for dx, dy in [(-stroke_width, 0), (stroke_width, 0), (0, -stroke_width), (0, stroke_width)]:
                draw.text((start_x + dx, start_y + dy), text, font=font, fill=stroke_color, 
                          stroke_width=0) # 内部描边不再重复
        
        # 3. 绘制主文本
        draw.text((start_x, start_y), text, font=font, fill=color, 
                  stroke_width=0)
        
        # 4. 旋转
        if angle != 0:
            # 扩展边界以避免剪裁，并围绕中心旋转
            rotated_text_layer = text_layer.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
            return rotated_text_layer
        
        # 5. 裁剪回实际内容大小
        return text_layer.crop(text_layer.getbbox())


    def get_watermark_size(self, settings: Dict[str, Any]) -> Tuple[int, int]:
        """根据当前设置，估算或精确计算水印的像素尺寸 (未旋转时)"""
        wm_type = settings.get('wm_type', 'text')
        
        if wm_type == 'text':
            text = settings.get('text_content', 'Watermark')
            
            # 字体配置
            try:
                font_path = settings.get('font_path', 'arial.ttf')
                font_size = settings.get('font_size', 48)
                font = ImageFont.truetype(font_path, font_size)
            except IOError:
                font = ImageFont.load_default()
            
            # 简化：使用 PIL 的 getbbox 计算文本边界
            bbox = ImageDraw.Draw(Image.new('RGBA', (1, 1))).textbbox((0, 0), text, font=font)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]
            stroke_width = settings.get('stroke_width', 0)
            
            # 考虑描边
            return (text_w + 2 * stroke_width, text_h + 2 * stroke_width)

        elif wm_type == 'image' and self.watermark_logo:
            # 返回原始 Logo 尺寸
            return self.watermark_logo.size
            
        return (100, 30) # 默认估算值

    def apply_watermark(self, filepath: str, settings: Dict[str, Any]) -> Optional[Image.Image]:
        """应用水印的核心函数，返回带有水印的 PIL Image"""
        if filepath not in self.current_images:
            return None

        # 1. 复制原始图像
        original_img = self.current_images[filepath].copy()
        img_w, img_h = original_img.size
        
        # 2. 创建一个透明层用于水印
        watermark_layer = Image.new('RGBA', (img_w, img_h), (0, 0, 0, 0))
        
        wm_type = settings.get('wm_type', 'text')
        opacity = settings.get('opacity', 0.5)

        if wm_type == 'text':
            # --- 文本水印逻辑 (包含高级功能) ---
            text = settings.get('text_content', 'Watermark')
            angle = settings.get('rotation_angle', 0)
            
            # 字体配置
            try:
                font = ImageFont.truetype(settings.get('font_path', 'arial.ttf'), settings.get('font_size', 48))
            except IOError:
                font = ImageFont.load_default() # Fallback

            # 颜色配置 (RGBA for text/stroke)
            rgb = settings.get('text_color_rgb', (0, 0, 0))
            text_color = tuple(rgb) + (255,) # Full alpha for drawing
            stroke_rgb = settings.get('stroke_color_rgb', (255, 255, 255))
            stroke_color = tuple(stroke_rgb) + (255,)
            stroke_width = settings.get('stroke_width', 0)
            
            # 生成带旋转的文本图层
            text_img = self._get_rotated_text(text, font, text_color, stroke_width, stroke_color, angle)
            tw, th = text_img.size

            # 获取水印尺寸
            wm_w_orig, wm_h_orig = self.get_watermark_size(settings)

            # 布局位置 (使用百分比坐标 0.0-1.0)
            # position_x/y 现在存储的是百分比
            pos_perc_x = settings.get('position_x', 0.05) 
            pos_perc_y = settings.get('position_y', 0.05)
            
            # 将百分比位置转换为实际像素位置 (注意：位置应相对于水印的左上角)
            pos_x = int(img_w * pos_perc_x)
            pos_y = int(img_h * pos_perc_y)
            
            # 将旋转后的文本粘贴到水印层
            # 使用 Image.alpha_composite 保持透明度
            watermark_layer.paste(text_img, (pos_x, pos_y), mask=text_img)
            
        elif wm_type == 'image' and self.watermark_logo:
            # --- 图片水印逻辑 (包含高级功能) ---
            logo = self.watermark_logo.copy()
            angle = settings.get('rotation_angle', 0)
            
            # 缩放
            scale = settings.get('image_scale', 0.1) # 缩放比例 (基于原图)
            logo_w = int(img_w * scale)
            logo_h = int(img_h * scale)
            logo.thumbnail((logo_w, logo_h))
            
            # 旋转
            if angle != 0:
                logo = logo.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)

            lw, lh = logo.size
            pos_x = settings.get('position_x', 50)
            pos_y = settings.get('position_y', 50)
            
            # 粘贴到水印层
            watermark_layer.paste(logo, (pos_x, pos_y), mask=logo)

        # 3. 应用整体透明度 (无论文本或图片)
        r, g, b, a = watermark_layer.split()
        a = a.point(lambda i: i * opacity) # 缩放 Alpha 通道
        watermark_layer = Image.merge('RGBA', (r, g, b, a))

        # 4. 合并图层
        final_img = Image.alpha_composite(original_img, watermark_layer)
        return final_img

    def export_image(self, pil_image: Image.Image, output_folder: str, filename: str, 
                     output_format: str, jpeg_quality: int = 95, 
                     scale_width: Optional[int] = None, scale_height: Optional[int] = None, scale_percent: float = 1.0):
        """导出处理后的 PIL Image，包含缩放高级功能"""
        
        # 1. 尺寸调整 (按百分比、宽度或高度)
        new_w, new_h = pil_image.size
        
        if scale_width is not None or scale_height is not None:
            # 按宽度或高度缩放
            if scale_width is not None and scale_width > 0:
                ratio = scale_width / pil_image.width
                new_w = scale_width
                new_h = int(pil_image.height * ratio)
            elif scale_height is not None and scale_height > 0:
                ratio = scale_height / pil_image.height
                new_h = scale_height
                new_w = int(pil_image.width * ratio)
        elif scale_percent != 1.0:
            # 按百分比缩放
            new_w = int(pil_image.width * scale_percent)
            new_h = int(pil_image.height * scale_percent)

        if (new_w, new_h) != pil_image.size:
            pil_image = pil_image.resize((new_w, new_h), Image.Resampling.LANCZOS)


        # 2. 文件路径和格式处理
        ext = '.png' if output_format.upper() == 'PNG' else '.jpg'
        output_filepath = os.path.join(output_folder, filename + ext)

        os.makedirs(output_folder, exist_ok=True)
        
        save_params = {}
        if output_format.upper() == 'JPEG':
            pil_image = pil_image.convert('RGB')
            save_params['quality'] = int(jpeg_quality)
            save_params['optimize'] = True
        
        elif output_format.upper() == 'PNG':
            if pil_image.mode != 'RGBA':
                pil_image = pil_image.convert('RGBA')
            save_params['compress_level'] = 9

        try:
            pil_image.save(output_filepath, format=output_format, **save_params)
            return True, output_filepath
        except Exception as e:
            return False, str(e)