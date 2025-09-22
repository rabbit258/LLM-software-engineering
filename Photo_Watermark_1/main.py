import os
import argparse
from PIL import Image, ImageDraw, ImageFont, ExifTags

# 定义 EXIF 日期标签的 ID
DATETIME_ORIGINAL_TAG = 36867

# 定义颜色名称到 RGB 值的映射
COLOR_MAP = {
    "white": (255, 255, 255),
    "black": (0, 0, 0),
    "red": (255, 0, 0),
    "green": (0, 255, 0),
    "blue": (0, 0, 255),
    "yellow": (255, 255, 0),
    "gray": (128, 128, 128)
}

def get_shooting_date(image_path):
    """
    从图片文件中提取 EXIF 信息中的拍摄日期。

    :param image_path: 图片文件的路径。
    :return: 'YYYY-MM-DD' 格式的日期字符串，如果找不到则返回 None。
    """
    try:
        with Image.open(image_path) as img:
            exif_data = img._getexif()
            if exif_data and DATETIME_ORIGINAL_TAG in exif_data:
                # EXIF 日期格式通常是 'YYYY:MM:DD HH:MM:SS'
                full_datetime_str = exif_data[DATETIME_ORIGINAL_TAG]
                # 提取年月日部分并替换分隔符
                date_str = full_datetime_str.split(' ')[0]
                return date_str.replace(':', '-')
    except Exception as e:
        print(f"  - 无法读取 EXIF 信息: {os.path.basename(image_path)} ({e})")
    return None

def add_watermark(image_path, output_path, watermark_text, font_size, color, position):
    """
    在图片上添加文本水印并保存。

    :param image_path: 输入图片路径。
    :param output_path: 输出图片路径。
    :param watermark_text: 水印文本。
    :param font_size: 字体大小。
    :param color: 字体颜色 (RGB 元组)。
    :param position: 水印位置 ('top-left', 'top-right', 'bottom-left', 'bottom-right', 'center')。
    """
    try:
        with Image.open(image_path).convert("RGBA") as base_image:
            # 创建一个透明的图层用于绘制文本
            txt_layer = Image.new("RGBA", base_image.size, (255, 255, 255, 0))
            
            # 尝试加载字体，如果失败则使用 Pillow 的默认字体
            try:
                font = ImageFont.truetype("arial.ttf", font_size)
            except IOError:
                print("  - 警告: 未找到 Arial 字体，将使用默认字体。")
                font = ImageFont.load_default()

            draw = ImageDraw.Draw(txt_layer)
            
            # 获取图片和文本的尺寸
            img_width, img_height = base_image.size
            # 使用 textbbox 获取更精确的文本边界框
            text_box = draw.textbbox((0, 0), watermark_text, font=font)
            text_width = text_box[2] - text_box[0]
            text_height = text_box[3] - text_box[1]

            # 根据设定的位置计算坐标
            margin = 15
            if position == 'bottom-right':
                x = img_width - text_width - margin
                y = img_height - text_height - margin
            elif position == 'bottom-left':
                x = margin
                y = img_height - text_height - margin
            elif position == 'top-left':
                x = margin
                y = margin
            elif position == 'top-right':
                x = img_width - text_width - margin
                y = margin
            elif position == 'center':
                x = (img_width - text_width) / 2
                y = (img_height - text_height) / 2
            else: # 默认右下角
                x = img_width - text_width - margin
                y = img_height - text_height - margin

            # 在透明图层上绘制文本
            draw.text((x, y), watermark_text, font=font, fill=color)

            # 将文本图层与原始图片合并
            watermarked_image = Image.alpha_composite(base_image, txt_layer)
            
            # 转换为 RGB 格式保存 (对于 JPG 格式是必要的)
            watermarked_image = watermarked_image.convert("RGB")
            watermarked_image.save(output_path)
            print(f"  -> 已保存: {os.path.basename(output_path)}")

    except Exception as e:
        print(f"  - 处理失败: {os.path.basename(image_path)} ({e})")


def main():
    """主函数，负责解析命令行参数和处理文件。"""
    parser = argparse.ArgumentParser(
        description="给图片批量添加拍摄日期水印。",
        formatter_class=argparse.RawTextHelpFormatter # 保持帮助文本格式
    )
    parser.add_argument("input_dir", type=str, help="包含图片的源文件夹路径。")
    parser.add_argument(
        "--font_size", 
        type=int, 
        default=50, 
        help="水印的字体大小 (默认: 50)。"
    )
    parser.add_argument(
        "--color", 
        type=str, 
        default="white", 
        choices=COLOR_MAP.keys(),
        help=f"水印的字体颜色 (可选: {', '.join(COLOR_MAP.keys())}; 默认: white)。"
    )
    parser.add_argument(
        "--position", 
        type=str, 
        default="bottom-right", 
        choices=["top-left", "top-right", "bottom-left", "bottom-right", "center"],
        help="水印在图片上的位置 (默认: bottom-right)。"
    )

    args = parser.parse_args()

    # 检查输入目录是否存在
    if not os.path.isdir(args.input_dir):
        print(f"错误: 目录 '{args.input_dir}' 不存在。")
        return

    # 创建输出目录
    dir_name = os.path.basename(os.path.normpath(args.input_dir))
    output_dir = os.path.join(args.input_dir, f"{dir_name}_watermark")
    os.makedirs(output_dir, exist_ok=True)
    print(f"水印图片将保存在: {output_dir}\n")

    # 支持的图片文件扩展名
    supported_extensions = ('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp')

    # 遍历目录中的所有文件
    for filename in os.listdir(args.input_dir):
        if filename.lower().endswith(supported_extensions):
            input_path = os.path.join(args.input_dir, filename)
            
            print(f"正在处理: {filename}")
            
            # 1. 获取拍摄日期
            date_text = get_shooting_date(input_path)
            
            if date_text:
                # 2. 准备输出路径
                output_path = os.path.join(output_dir, filename)
                
                # 3. 添加水印
                add_watermark(
                    input_path, 
                    output_path, 
                    date_text, 
                    args.font_size, 
                    COLOR_MAP[args.color], 
                    args.position
                )
            else:
                print(f"  - 跳过: 未找到有效的拍摄日期信息。")
    
    print("\n所有操作完成！")


if __name__ == "__main__":
    main()