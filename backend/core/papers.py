"""Turn uploaded question papers and answer photos into clean JPEG images."""
import io

import pypdfium2 as pdfium
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_PAGES = 20
MAX_PAPER_BYTES = 15 * 1024 * 1024


class BadFile(Exception):
    pass


def to_jpeg(image, longest_side=1800, quality=80):
    image = ImageOps.exif_transpose(image).convert('RGB')  # phone photos may be sideways
    image.thumbnail((longest_side, longest_side))
    out = io.BytesIO()
    image.save(out, 'JPEG', quality=quality, optimize=True)
    return out.getvalue()


def image_to_jpeg(data):
    try:
        with Image.open(io.BytesIO(data)) as image:
            return to_jpeg(image)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise BadFile('That file is not a picture we can read. Use JPG or PNG.')


def paper_pages(files):
    """PDFs and images, in the order given, become a list of page images."""
    if sum(f.size for f in files) > MAX_PAPER_BYTES:
        raise BadFile('The paper is too large. Keep it under 15 MB.')
    pages = []
    for file in files:
        data = file.read()
        if data.startswith(b'%PDF'):
            try:
                pdf = pdfium.PdfDocument(data)
                if len(pages) + len(pdf) > MAX_PAGES:
                    raise BadFile(f'A paper can have at most {MAX_PAGES} pages.')
                for page in pdf:
                    width, height = page.get_size()
                    scale = min(2.5, 1800 / max(width, height))
                    pages.append(to_jpeg(page.render(scale=scale).to_pil()))
                pdf.close()
            except pdfium.PdfiumError:
                raise BadFile(f'{file.name}: this PDF could not be opened. Remove its password if it has one.')
        else:
            pages.append(image_to_jpeg(data))
        if len(pages) > MAX_PAGES:
            raise BadFile(f'A paper can have at most {MAX_PAGES} pages.')
    return pages
