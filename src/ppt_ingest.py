from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from pathlib import Path

from pptx import Presentation

from src.db import get_conn
from src.embed_store import embed_texts, insert_slide_and_chunks
from src.models import PresentationIngestResult, PresentationStatus


def _first_existing_path(candidates: list[str | None]) -> str | None:
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return None


def _find_soffice_binary() -> str:
    candidates = [
        shutil.which("libreoffice"),
        shutil.which("soffice"),
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        str(Path(os.environ.get("ProgramFiles", "")) / "LibreOffice" / "program" / "soffice.exe"),
        str(Path(os.environ.get("ProgramFiles(x86)", "")) / "LibreOffice" / "program" / "soffice.exe"),
    ]
    found = _first_existing_path(candidates)
    if found:
        return found
    raise RuntimeError(
        "LibreOffice not found. Install LibreOffice and ensure 'soffice' is on PATH "
        "or available at 'C:/Program Files/LibreOffice/program/soffice.exe'."
    )


def _find_pdftoppm_binary() -> str:
    candidates = [
        shutil.which("pdftoppm"),
        "/opt/homebrew/bin/pdftoppm",
        "/usr/local/bin/pdftoppm",
        str(Path(os.environ.get("ProgramFiles", "")) / "poppler" / "Library" / "bin" / "pdftoppm.exe"),
        str(Path(os.environ.get("ProgramFiles", "")) / "poppler" / "bin" / "pdftoppm.exe"),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages" / "oschwartz10612.Poppler_Microsoft.Winget.Source_8wekyb3d8bbwe" / "poppler-25.07.0" / "Library" / "bin" / "pdftoppm.exe"),
        str(Path.home() / "tools" / "poppler" / "poppler-25.07.0" / "Library" / "bin" / "pdftoppm.exe"),
    ]
    found = _first_existing_path(candidates)
    if found:
        return found
    raise RuntimeError(
        "pdftoppm not found. Install Poppler and ensure 'pdftoppm' is on PATH."
    )


def _split_chunks(text: str, max_words: int = 90) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    chunks: list[str] = []
    for i in range(0, len(words), max_words):
        chunks.append(" ".join(words[i : i + max_words]))
    return chunks


def _extract_slide_text(prs: Presentation) -> list[tuple[str | None, str]]:
    out: list[tuple[str | None, str]] = []
    for slide in prs.slides:
        title = None
        texts: list[str] = []
        if slide.shapes.title is not None:
            title = (slide.shapes.title.text or "").strip() or None
            if title:
                texts.append(title)
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False) and shape.text:
                t = shape.text.strip()
                if t:
                    texts.append(t)
        body = "\n".join(dict.fromkeys(texts))
        out.append((title, body))
    return out


def _convert_to_pdf(ppt_path: Path, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    soffice = _find_soffice_binary()
    cmd = [
        soffice,
        "--headless",
        "--convert-to",
        "pdf",
        str(ppt_path),
        "--outdir",
        str(output_dir),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return output_dir / f"{ppt_path.stem}.pdf"


def _pdf_to_images(pdf_path: Path, slides_dir: Path) -> list[Path]:
    slides_dir.mkdir(parents=True, exist_ok=True)
    prefix = slides_dir / "slide"
    pdftoppm = _find_pdftoppm_binary()
    cmd = [
        pdftoppm,
        "-png",
        str(pdf_path),
        str(prefix),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    images = sorted(slides_dir.glob("slide-*.png"))
    renamed: list[Path] = []
    for i, img in enumerate(images, start=1):
        target = slides_dir / f"slide_{i:03d}.png"
        if target.exists():
            target.unlink()
        img.rename(target)
        renamed.append(target)
    return renamed


def ingest_presentation(
    file_path: str,
    *,
    database_url: str,
    api_key: str,
    base_url: str,
    embedding_model: str,
    uploads_dir: Path,
    slides_dir: Path,
) -> PresentationIngestResult:
    src_path = Path(file_path).resolve()
    uploads_dir.mkdir(parents=True, exist_ok=True)
    slides_dir.mkdir(parents=True, exist_ok=True)

    for old in uploads_dir.glob("*"):
        if old.is_file():
            old.unlink()
    for old in slides_dir.glob("*"):
        if old.is_file():
            old.unlink()

    saved_path = uploads_dir / src_path.name
    shutil.copy2(src_path, saved_path)

    presentation_id = str(uuid.uuid4())
    with get_conn(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM chunks")
            cur.execute("DELETE FROM slides")
            cur.execute("DELETE FROM presentations")
            cur.execute(
                "INSERT INTO presentations (id, filename, title, status) VALUES (%s, %s, %s, %s)",
                (presentation_id, saved_path.name, saved_path.stem, PresentationStatus.PROCESSING.value),
            )

    prs = Presentation(str(saved_path))
    slide_text = _extract_slide_text(prs)

    pdf_path = _convert_to_pdf(saved_path, uploads_dir)
    image_paths = _pdf_to_images(pdf_path, slides_dir)

    if len(image_paths) != len(slide_text):
        raise RuntimeError(
            f"Slide count mismatch: parsed={len(slide_text)} images={len(image_paths)}"
        )

    for idx, ((title, text), image_path) in enumerate(zip(slide_text, image_paths, strict=False), start=1):
        chunks = _split_chunks(text)
        slide_emb = embed_texts(api_key, base_url, embedding_model, [text or " "])[0]
        chunk_embs = embed_texts(api_key, base_url, embedding_model, [c or " " for c in chunks])
        insert_slide_and_chunks(
            database_url,
            presentation_id,
            idx,
            title,
            text,
            str(image_path),
            slide_emb,
            chunks,
            chunk_embs,
        )

    with get_conn(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE presentations SET status = %s WHERE id = %s",
                (PresentationStatus.READY.value, presentation_id),
            )

    return PresentationIngestResult(
        presentation_id=presentation_id,
        num_slides=len(slide_text),
        status=PresentationStatus.READY,
    )
