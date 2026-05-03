import subprocess
import os
import time
from PIL import Image

def convert_to_pdf(input_path, output_path):
    """Generic conversion using LibreOffice for Word, Excel, PPT, etc."""
    try:
        start_time = time.time()
        cmd = ['libreoffice', '--headless', '--convert-to', 'pdf', '--outdir', '.', input_path]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        
        generated_pdf = os.path.splitext(os.path.basename(input_path))[0] + ".pdf"
        
        if os.path.exists(generated_pdf):
            if os.path.basename(output_path) != generated_pdf:
                os.rename(generated_pdf, output_path)
            duration = round(time.time() - start_time, 2)
            return output_path, duration
        return None, 0
    except Exception:
        return None, 0

def images_to_pdf(image_paths, output_path):
    """Merge images into a single PDF."""
    try:
        start_time = time.time()
        images = []
        for p in image_paths:
            if os.path.exists(p):
                img = Image.open(p).convert("RGB")
                images.append(img)
        
        if images:
            images[0].save(output_path, save_all=True, append_images=images[1:])
            duration = round(time.time() - start_time, 2)
            return output_path, duration
        return None, 0
    except Exception:
        return None, 0

def compress_pdf(input_path, output_path):
    """Compress PDF using Ghostscript if available, otherwise return original."""
    try:
        check_gs = subprocess.run(['gs', '--version'], capture_output=True)
        if check_gs.returncode != 0:
            return input_path
            
        cmd = [
            'gs', '-sDEVICE=pdfwrite', '-dCompatibilityLevel=1.4',
            '-dPDFSETTINGS=/printer', '-dNOPAUSE', '-dQUIET', '-dBATCH',
            f'-sOutputFile={output_path}', input_path
        ]
        subprocess.run(cmd, check=True)
        return output_path if os.path.exists(output_path) else input_path
    except Exception:
        return input_path
