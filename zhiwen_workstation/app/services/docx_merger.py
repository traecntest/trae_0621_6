from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from typing import List, Dict, Any, Tuple, Optional
from bs4 import BeautifulSoup, NavigableString
import re
from io import BytesIO
from app.core.config import config


class DocxMerger:
    def __init__(self):
        self.std = config.GOV_STANDARD

    def import_docx(self, file_bytes: bytes) -> Dict[str, Any]:
        doc = Document(BytesIO(file_bytes))
        paragraphs_data = []
        headings = []

        for i, para in enumerate(doc.paragraphs):
            text = para.text.strip()
            if not text:
                paragraphs_data.append({"type": "empty", "text": "", "index": i})
                continue

            style_name = para.style.name if para.style else "Normal"
            heading_level = self._detect_heading_level(style_name, text)

            para_data = {
                "type": "heading" if heading_level else "paragraph",
                "text": text,
                "level": heading_level,
                "style": style_name,
                "index": i,
                "runs": [r.text for r in para.runs],
            }
            paragraphs_data.append(para_data)

            if heading_level:
                headings.append({
                    "level": heading_level,
                    "text": text,
                    "index": i,
                })

        tables_data = []
        for t_idx, table in enumerate(doc.tables):
            table_rows = []
            for row in table.rows:
                table_rows.append([cell.text for cell in row.cells])
            tables_data.append(table_rows)

        html = self._to_html(paragraphs_data, tables_data)
        text = "\n".join(p["text"] for p in paragraphs_data if p["text"])
        title = headings[0]["text"] if headings else (text[:50] if text else "未命名文档")

        return {
            "paragraphs": paragraphs_data,
            "headings": headings,
            "tables": tables_data,
            "html": html,
            "text": text,
            "title": title,
        }

    def _detect_heading_level(self, style_name: str, text: str) -> Optional[int]:
        style_name_lower = (style_name or "").lower()
        if "heading" in style_name_lower:
            m = re.search(r"heading\s*(\d+)", style_name_lower)
            if m:
                return min(int(m.group(1)), 6)
        if "标题" in style_name:
            m = re.search(r"标题\s*(\d+)", style_name)
            if m:
                return min(int(m.group(1)), 6)
            return 1
        if re.match(r"^[一二三四五六七八九十]+、", text):
            return 1
        if re.match(r"^（[一二三四五六七八九十]+）", text):
            return 2
        if re.match(r"^\d+[.．、]", text):
            return 3
        if re.match(r"^[（(]\d+[)）]", text):
            return 4
        return None

    def _to_html(self, paragraphs: List[Dict], tables: List[List]) -> str:
        soup = BeautifulSoup("", "lxml")
        container = soup.new_tag("div")
        container["class"] = "doc-container"
        soup.append(container)

        for p in paragraphs:
            if p["type"] == "empty":
                continue
            if p["type"] == "heading":
                tag = soup.new_tag(f"h{min(p['level'], 6)}")
                tag.append(p["text"])
                container.append(tag)
            else:
                tag = soup.new_tag("p")
                tag.append(p["text"])
                container.append(tag)

        for t in tables:
            table_tag = soup.new_tag("table")
            for row in t:
                tr = soup.new_tag("tr")
                for cell in row:
                    td = soup.new_tag("td")
                    td.append(cell)
                    tr.append(td)
                table_tag.append(tr)
            container.append(table_tag)

        html = str(container)
        html = re.sub(r">\s+<", "><", html)
        return html

    def merge_documents(self, docs_data: List[Dict], generate_toc: bool = True, unified_style: bool = True) -> Dict[str, Any]:
        merged_paragraphs = []
        all_headings = []
        offset = 0

        for doc_idx, doc in enumerate(docs_data):
            if generate_toc and doc_idx > 0:
                sep = {
                    "type": "heading",
                    "level": 1,
                    "text": f"第{self._num_to_chinese(doc_idx + 1)}部分：{doc.get('title', f'文档{doc_idx + 1}')}",
                    "style": "Heading 1",
                    "index": offset,
                    "runs": [],
                }
                merged_paragraphs.append(sep)
                all_headings.append({"level": 1, "text": sep["text"], "index": offset, "doc_idx": doc_idx})
                offset += 1

            for p in doc.get("paragraphs", []):
                new_p = dict(p)
                new_p["index"] = offset
                new_p["doc_idx"] = doc_idx
                merged_paragraphs.append(new_p)
                if new_p["type"] == "heading":
                    all_headings.append({
                        "level": new_p["level"],
                        "text": new_p["text"],
                        "index": offset,
                        "doc_idx": doc_idx,
                    })
                offset += 1

        final_paragraphs = list(merged_paragraphs)
        if generate_toc and all_headings:
            toc_paragraphs = self._generate_toc_paragraphs(all_headings)
            final_paragraphs = toc_paragraphs + final_paragraphs

        html = self._to_html(final_paragraphs, [])
        text = "\n".join(p.get("text", "") for p in final_paragraphs if p.get("text"))
        title = all_headings[0]["text"] if all_headings else (docs_data[0].get("title", "合并文档") if docs_data else "合并文档")

        return {
            "paragraphs": final_paragraphs,
            "headings": all_headings,
            "tables": [],
            "html": html,
            "text": text,
            "title": title,
            "toc": all_headings if generate_toc else [],
        }

    def _generate_toc_paragraphs(self, headings: List[Dict]) -> List[Dict]:
        paragraphs = [
            {"type": "heading", "level": 1, "text": "目  录", "style": "Heading 1", "index": 0, "runs": []},
            {"type": "paragraph", "text": "", "style": "Normal", "index": 1, "runs": []},
        ]
        idx = 2
        for h in headings:
            indent = "    " * (h["level"] - 1)
            prefix_map = {1: "一、", 2: "（一）", 3: "1. ", 4: "（1）", 5: "① ", 6: "A. "}
            prefix = prefix_map.get(h["level"], "")
            paragraphs.append({
                "type": "paragraph",
                "text": f"{indent}{prefix}{h['text']}",
                "style": "TOC",
                "index": idx,
                "runs": [],
            })
            idx += 1
        paragraphs.append({"type": "paragraph", "text": "", "style": "Normal", "index": idx, "runs": []})
        return paragraphs

    def _num_to_chinese(self, n: int) -> str:
        digits = ["零", "一", "二", "三", "四", "五", "六", "七", "八", "九"]
        if n < 10:
            return digits[n]
        if n < 20:
            return "十" + (digits[n - 10] if n > 10 else "")
        if n < 100:
            tens, ones = divmod(n, 10)
            return digits[tens] + "十" + (digits[ones] if ones else "")
        return str(n)

    def export_docx(self, html_content: str, output_path: str, apply_gov_standard: bool = True) -> str:
        doc = Document()
        self._setup_page(doc)
        if apply_gov_standard:
            self._setup_styles(doc)

        soup = BeautifulSoup(html_content, "lxml")
        container = soup.body if soup.body else soup

        if container:
            self._render_element(doc, container, apply_gov_standard)

        doc.save(output_path)
        return output_path

    def _setup_page(self, doc: Document):
        section = doc.sections[0]
        std = self.std
        section.top_margin = Cm(std["page_margin_top"] / 28.35)
        section.bottom_margin = Cm(std["page_margin_bottom"] / 28.35)
        section.left_margin = Cm(std["page_margin_left"] / 28.35)
        section.right_margin = Cm(std["page_margin_right"] / 28.35)

    def _setup_styles(self, doc: Document):
        std = self.std
        style_map = {
            "Title": (std["title_font"], std["title_font_size"], True, WD_ALIGN_PARAGRAPH.CENTER, std["title_line_spacing"]),
            "Heading 1": (std["h1_font"], std["h1_font_size"], True, WD_ALIGN_PARAGRAPH.LEFT, std["body_line_spacing"]),
            "Heading 2": (std["h2_font"], std["h2_font_size"], True, WD_ALIGN_PARAGRAPH.LEFT, std["body_line_spacing"]),
            "Heading 3": (std["body_font"], std["body_font_size"], True, WD_ALIGN_PARAGRAPH.LEFT, std["body_line_spacing"]),
            "Normal": (std["body_font"], std["body_font_size"], False, WD_ALIGN_PARAGRAPH.JUSTIFY, std["body_line_spacing"]),
        }
        for style_name, (font_name, font_size, bold, align, line_spacing) in style_map.items():
            try:
                style = doc.styles[style_name]
            except KeyError:
                style = doc.styles.add_style(style_name, WD_STYLE_TYPE.PARAGRAPH)
            font = style.font
            font.name = font_name
            font.size = Pt(font_size)
            font.bold = bold
            rPr = style.element.get_or_add_rPr()
            rFonts = rPr.find(qn("w:rFonts"))
            if rFonts is None:
                rFonts = OxmlElement("w:rFonts")
                rPr.append(rFonts)
            rFonts.set(qn("w:eastAsia"), font_name)
            pf = style.paragraph_format
            pf.alignment = align
            pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            pf.line_spacing = Pt(line_spacing)
            if style_name == "Normal":
                pf.first_line_indent = Pt(font_size * std["body_first_line_indent"])

    def _render_element(self, doc: Document, element, apply_gov: bool):
        for child in element.children:
            if isinstance(child, NavigableString):
                text = str(child).strip()
                if text:
                    para = doc.add_paragraph()
                    if apply_gov:
                        para.style = doc.styles.get("Normal", para.style)
                    para.add_run(text)
                continue
            if not hasattr(child, "name"):
                continue
            name = child.name.lower()
            if name in (f"h{i}" for i in range(1, 7)):
                level = int(name[1])
                para = doc.add_paragraph()
                style_name = f"Heading {level}" if level > 1 else "Title"
                if apply_gov and style_name in doc.styles:
                    para.style = doc.styles[style_name]
                text = child.get_text(strip=True)
                if text:
                    run = para.add_run(text)
                    if apply_gov:
                        std = self.std
                        if level == 1:
                            run.font.name = std["h1_font"]
                            run.font.size = Pt(std["h1_font_size"])
                        elif level == 2:
                            run.font.name = std["h2_font"]
                            run.font.size = Pt(std["h2_font_size"])
                        else:
                            run.font.name = std["body_font"]
                            run.font.size = Pt(std["body_font_size"])
                        run.font.bold = True
            elif name == "p":
                para = doc.add_paragraph()
                if apply_gov and "Normal" in doc.styles:
                    para.style = doc.styles["Normal"]
                text = child.get_text(strip=True)
                if text:
                    run = para.add_run(text)
                    if apply_gov:
                        run.font.name = self.std["body_font"]
                        run.font.size = Pt(self.std["body_font_size"])
            elif name in ("strong", "b"):
                para = doc.add_paragraph()
                run = para.add_run(child.get_text(strip=True))
                run.bold = True
            elif name in ("em", "i"):
                para = doc.add_paragraph()
                run = para.add_run(child.get_text(strip=True))
                run.italic = True
            elif name in ("ul", "ol"):
                for li in child.find_all("li", recursive=False):
                    para = doc.add_paragraph(style="List Bullet" if name == "ul" else "List Number")
                    para.add_run(li.get_text(strip=True))
            elif name == "table":
                rows = child.find_all("tr")
                if rows:
                    cols = max(len(r.find_all(["td", "th"])) for r in rows)
                    table = doc.add_table(rows=len(rows), cols=cols)
                    table.style = "Table Grid"
                    for r_idx, tr in enumerate(rows):
                        cells = tr.find_all(["td", "th"])
                        for c_idx, tc in enumerate(cells):
                            if r_idx < len(table.rows) and c_idx < len(table.rows[r_idx].cells):
                                table.rows[r_idx].cells[c_idx].text = tc.get_text(strip=True)
            elif name == "br":
                continue
            elif name in ("div", "article", "section"):
                self._render_element(doc, child, apply_gov)


_docx_merger: DocxMerger | None = None


def get_docx_merger() -> DocxMerger:
    global _docx_merger
    if _docx_merger is None:
        _docx_merger = DocxMerger()
    return _docx_merger
