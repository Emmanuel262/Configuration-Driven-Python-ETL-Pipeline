"""Render and inspect the generated guide for visual QA."""

from pathlib import Path

from PIL import Image, ImageDraw
from pypdf import PdfReader
import pypdfium2 as pdfium


ROOT = Path(__file__).resolve().parents[1]
PDF_PATH = ROOT / "output" / "pdf" / "etl_pipeline_implementation_guide.pdf"
RENDER_DIR = ROOT / "tmp" / "pdfs"


def main():
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    reader = PdfReader(str(PDF_PATH))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    required = [
        "Data engineering and ETL basics",
        "Extraction implementation",
        "Quarantine and data quality",
        "Testing strategy",
        "Glossary and learning checklist",
    ]
    missing = [heading for heading in required if heading not in text]
    if missing:
        raise RuntimeError(f"Missing expected sections: {missing}")

    document = pdfium.PdfDocument(str(PDF_PATH))
    page_paths = []
    for index in range(len(document)):
        image = document[index].render(scale=1.35).to_pil().convert("RGB")
        path = RENDER_DIR / f"page-{index + 1:02d}.png"
        image.save(path)
        page_paths.append(path)

    thumb_width, thumb_height = 420, 594
    per_sheet = 6
    for sheet_index in range(0, len(page_paths), per_sheet):
        subset = page_paths[sheet_index:sheet_index + per_sheet]
        sheet = Image.new("RGB", (thumb_width * 2 + 60, thumb_height * 3 + 100), "#DCE4E8")
        draw = ImageDraw.Draw(sheet)
        for offset, path in enumerate(subset):
            image = Image.open(path)
            image.thumbnail((thumb_width, thumb_height))
            x = 20 + (offset % 2) * (thumb_width + 20)
            y = 35 + (offset // 2) * (thumb_height + 20)
            sheet.paste(image, (x, y))
            draw.text((x, y - 18), f"Page {sheet_index + offset + 1}", fill="#17324D")
        sheet.save(RENDER_DIR / f"contact-{sheet_index // per_sheet + 1}.png")

    print(f"pages={len(reader.pages)}")
    print(f"characters={len(text)}")
    print(f"rendered={len(page_paths)}")


if __name__ == "__main__":
    main()
