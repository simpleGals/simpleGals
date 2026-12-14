"""Jinja2 rendering of gallery pages, item pages, and image records."""

from __future__ import annotations

import shutil
from math import ceil
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from .. import PROJECT_URL, __version__
from .config import ProjectConfig

_BUILTIN_TEMPLATE_DIR = Path(__file__).parent.parent / "template"


def _get_env(config: ProjectConfig) -> tuple[Environment, Path]:
    template_dir = Path(config.template) if config.template else _BUILTIN_TEMPLATE_DIR
    env = Environment(loader=FileSystemLoader(str(template_dir)), autoescape=True)
    return env, template_dir


def resolve_cover(cover_name: str, records: list[dict]) -> dict | None:
    """Pick the cover record from a list of (included) image records.

    cover_name is a source filename (e.g. "milkyway.jpg"). When it is empty or
    not present among records, the first record is used. Returns None only when
    records is empty. Callers are responsible for warning on a missing name.
    """
    if not records:
        return None
    if cover_name:
        for r in records:
            if r.get("filename") == cover_name:
                return r
    return records[0]


def build_image_records(raw_records: list[dict]) -> list[dict]:
    """Enrich raw image records with item_page path. Filters excluded images."""
    records = []
    for r in raw_records:
        if not r.get("include", True):
            continue
        stem = Path(r["filename"]).stem
        records.append({**r, "item_page": f"{stem}_item.html"})
    return records


def render_gallery(
    out_dir: Path,
    config: ProjectConfig,
    raw_records: list[dict],
    gallery_zip: str | None = None,
    gallery_zip_size: str | None = None,
) -> list[Path]:
    """Render all HTML output. Returns list of generated HTML paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    env, tpl_dir = _get_env(config)

    css_src = tpl_dir / "style.css"
    if css_src.exists():
        shutil.copy(css_src, out_dir / "style.css")

    assets_src = tpl_dir / "assets"
    if assets_src.is_dir():
        shutil.copytree(assets_src, out_dir / "assets", dirs_exist_ok=True)

    records = build_image_records(raw_records)
    cover_rec = resolve_cover(config.cover, records)
    per_page = config.layout.columns * config.layout.rows
    total_pages = max(1, ceil(len(records) / per_page))

    page_tpl = env.get_template("page.html.j2")
    item_tpl = env.get_template("item.html.j2")

    generated: list[Path] = []
    base_ctx = {
        "title": config.title,
        "description": config.description,
        "copyright": config.copyright,
        "author": config.author,
        "site_url": config.site_url.rstrip("/") if config.site_url else "",
        "columns": config.layout.columns,
        "css_path": "style.css",
        "total_pages": total_pages,
        "total_images": len(records),
        "gallery_zip": gallery_zip,
        "gallery_zip_size": gallery_zip_size,
        "social_previews": config.social_previews,
        "exif_display": config.exif_display,
        "simple_gals_promo": config.simple_gals_promo,
        "version": __version__,
        "project_url": PROJECT_URL,
        "cover_og_path": cover_rec.get("og_path") if cover_rec else None,
        "cover_image": cover_rec,
    }

    for page_num in range(1, total_pages + 1):
        start = (page_num - 1) * per_page
        page_images = records[start:start + per_page]
        ctx = {
            **base_ctx,
            "images": page_images,
            "current_page": page_num,
            "is_all_page": False,
        }
        filename = "index.html" if page_num == 1 else f"page-{page_num}.html"
        dest = out_dir / filename
        dest.write_text(page_tpl.render(**ctx), encoding="utf-8")
        generated.append(dest)

    all_dest = out_dir / "all.html"
    all_dest.write_text(
        page_tpl.render(**{**base_ctx, "images": records, "is_all_page": True, "current_page": 1}),
        encoding="utf-8",
    )
    generated.append(all_dest)

    for i, record in enumerate(records):
        stem = Path(record["filename"]).stem
        ctx = {
            **base_ctx,
            "image": record,
            "prev_image": records[i - 1] if i > 0 else None,
            "next_image": records[i + 1] if i < len(records) - 1 else None,
            "image_number": i + 1,
            "percent": (i + 1) * 100 // len(records),
        }
        dest = out_dir / f"{stem}_item.html"
        dest.write_text(item_tpl.render(**ctx), encoding="utf-8")
        generated.append(dest)

    return generated
