from PIL import Image, ImageDraw, ImageFont, ImageChops
import os
from io import BytesIO

class Watermarker:
    """Core logic for adding watermarks to images using Pillow."""

    def __init__(self):
        # A simple, commonly available font. Replace with user-selected or system fonts in the GUI.
        try:
            # Attempt to use a common system font
            self.default_font = ImageFont.truetype("arial.ttf", 30)
        except IOError:
            # Fallback to default PIL font if arial.ttf is not found
            self.default_font = ImageFont.load_default()

    def add_text_watermark(self, image_path: str, text: str, opacity: float = 0.5, 
                           position: tuple = ('bottom', 'right'), 
                           font_color: tuple = (0, 0, 0)):
        """
        Adds a text watermark to an image.
        
        :param image_path: Path to the input image file.
        :param text: The watermark text.
        :param opacity: Transparency level (0.0 to 1.0).
        :param position: Placement of the watermark (e.g., ('center', 'center')).
        :param font_color: RGB tuple for font color (e.g., (255, 255, 255) for white).
        :return: A PIL Image object with the watermark applied.
        """
        try:
            # Open the image. Auto-handle different modes (e.g., convert to RGBA for transparency)
            original_img = Image.open(image_path).convert("RGBA")
        except Exception as e:
            print(f"Error opening image {image_path}: {e}")
            return None

        img_w, img_h = original_img.size
        
        # 1. Create a transparent layer for the watermark
        watermark_layer = Image.new('RGBA', (img_w, img_h), (255, 255, 255, 0))
        draw = ImageDraw.Draw(watermark_layer)

        # 2. Get text size and position
        # Use getbbox for better text size estimation in modern Pillow versions
        bbox = draw.textbbox((0, 0), text, font=self.default_font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]

        # Simple position calculation (Nine-grid layout approximation)
        margin = 10
        if position[0] == 'center':
            x = (img_w - text_w) // 2
        elif position[0] == 'right':
            x = img_w - text_w - margin
        else: # 'left'
            x = margin

        if position[1] == 'center':
            y = (img_h - text_h) // 2
        elif position[1] == 'bottom':
            y = img_h - text_h - margin
        else: # 'top'
            y = margin
        
        # 3. Apply text to the layer with full opacity
        # Convert RGB font color to RGBA, setting A to 255 (full opacity for the layer)
        full_color = font_color + (255,)
        draw.text((x, y), text, font=self.default_font, fill=full_color)
        
        # 4. Apply desired opacity to the watermark layer
        # Split the layer into R, G, B, A channels
        r, g, b, a = watermark_layer.split()
        # Scale the alpha channel (A) by the opacity factor
        a = a.point(lambda i: i * opacity)
        # Recombine the channels
        watermark_layer = Image.merge('RGBA', (r, g, b, a))

        # 5. Combine the original image and the watermark layer
        # The 'blend' or 'alpha_composite' method is used for combining RGBA images
        final_img = Image.alpha_composite(original_img, watermark_layer)

        # Convert back to RGB for JPEG export (if needed later)
        return final_img.convert("RGB")

    def export_image(self, pil_image: Image.Image, output_folder: str, filename: str, 
                     output_format: str, jpeg_quality: int = 95):
        """Exports the processed PIL Image to the specified format and location."""
        
        # 1. Determine output file path and extension
        ext = '.png' if output_format.upper() == 'PNG' else '.jpg'
        output_filepath = os.path.join(output_folder, filename + ext)

        # Ensure the output directory exists
        os.makedirs(output_folder, exist_ok=True)
        
        # 2. Save the image with format-specific options
        save_params = {}
        if output_format.upper() == 'JPEG':
            # For JPEG, use the quality setting
            save_params['quality'] = jpeg_quality
            save_params['optimize'] = True
            # Convert to RGB before saving JPEG if it's still RGBA
            if pil_image.mode == 'RGBA':
                pil_image = pil_image.convert('RGB')
        
        # PNG (default compression, maintains transparency)
        elif output_format.upper() == 'PNG':
            # Ensure it is RGBA for transparency if the original was transparent
            if pil_image.mode != 'RGBA':
                pil_image = pil_image.convert('RGBA')

        try:
            pil_image.save(output_filepath, format=output_format, **save_params)
            print(f"Successfully exported: {output_filepath}")
            return True
        except Exception as e:
            print(f"Error saving file {output_filepath}: {e}")
            return False

# --- Example Usage (How the GUI would call the backend) ---

# Define the paths
current_dir = os.path.dirname(os.path.abspath(__file__))
# Note: You should have a test.jpg/png file in the same directory for this example to run
input_file = os.path.join(current_dir, "test_input.png") 
output_dir = os.path.join(current_dir, "watermarked_output")

# Check if input file exists (for testing purposes)
if not os.path.exists(input_file):
    print(f"Please create a dummy image named 'test_input.png' at: {input_file}")
else:
    # 1. Initialize the watermarker
    wm = Watermarker()

    # 2. Apply watermark (e.g., 60% opacity, white text, bottom-right)
    watermarked_img = wm.add_text_watermark(
        image_path=input_file,
        text="© My Custom Watermark",
        opacity=0.6,
        position=('right', 'bottom'),
        font_color=(255, 255, 255) # White color
    )

    if watermarked_img:
        # 3. Export the processed image
        wm.export_image(
            pil_image=watermarked_img,
            output_folder=output_dir,
            filename="wm_test_output", # Adding custom prefix 'wm_'
            output_format='PNG',        # User chose PNG
            jpeg_quality=80
        )