from bs4 import BeautifulSoup, NavigableString, Tag
from urllib.parse import urlparse
import re
from typing import Tuple, Dict, Any


class DOMCleaner:
    REMOVE_TAGS = {
        "script", "style", "noscript", "iframe", "embed", "object", "param",
        "source", "track", "canvas", "svg", "map", "area", "audio", "video",
        "form", "input", "textarea", "button", "select", "option", "fieldset",
        "legend", "label", "datalist", "output", "progress", "meter",
    }

    REMOVE_ATTRS_PREFIX = ("on", "data-")

    PRESERVE_TAGS = {
        "h1", "h2", "h3", "h4", "h5", "h6",
        "p", "br", "hr",
        "strong", "b", "em", "i", "u", "s", "strike", "del", "ins",
        "sub", "sup",
        "ol", "ul", "li",
        "table", "thead", "tbody", "tfoot", "tr", "th", "td", "caption",
        "colgroup", "col",
        "blockquote", "pre", "code", "kbd", "samp", "var",
        "div", "span", "article", "section", "header", "footer", "aside", "nav",
        "figure", "figcaption",
    }

    def __init__(self):
        pass

    def clean(self, html_content: str, source_url: str = "") -> Dict[str, Any]:
        if not html_content:
            return {
                "html": "",
                "text": "",
                "title": "",
                "source_domain": "",
            }

        soup = BeautifulSoup(html_content, "lxml")

        title = self._extract_title(soup)
        source_domain = self._extract_domain(source_url)

        self._remove_scripts_styles(soup)
        self._remove_useless_tags(soup)
        self._strip_attributes(soup)
        self._remove_empty_tags(soup)
        self._normalize_structure(soup)

        clean_html = self._pretty_output(soup)
        clean_text = soup.get_text(separator="\n", strip=True)
        clean_text = re.sub(r"\n{3,}", "\n\n", clean_text).strip()

        return {
            "html": clean_html,
            "text": clean_text,
            "title": title,
            "source_domain": source_domain,
        }

    def _extract_title(self, soup: BeautifulSoup) -> str:
        title_tag = soup.find("title")
        if title_tag and title_tag.get_text(strip=True):
            return title_tag.get_text(strip=True)

        for h in ["h1", "h2"]:
            h_tag = soup.find(h)
            if h_tag and h_tag.get_text(strip=True):
                return h_tag.get_text(strip=True)

        first_p = soup.find("p")
        if first_p:
            text = first_p.get_text(strip=True)
            if len(text) > 50:
                return text[:50] + "..."
            return text

        return "未命名素材"

    def _extract_domain(self, url: str) -> str:
        if not url:
            return ""
        try:
            parsed = urlparse(url)
            return parsed.netloc
        except Exception:
            return ""

    def _remove_scripts_styles(self, soup: BeautifulSoup):
        for tag in soup(self.REMOVE_TAGS):
            tag.decompose()

        for tag in soup.find_all(True):
            if tag.name == "a":
                if tag.has_attr("href"):
                    href = tag["href"]
                    if href.startswith("javascript:"):
                        tag.decompose()
                        continue

    def _remove_useless_tags(self, soup: BeautifulSoup):
        for tag in soup.find_all(True):
            if tag.name not in self.PRESERVE_TAGS:
                tag.unwrap()

    def _strip_attributes(self, soup: BeautifulSoup):
        for tag in soup.find_all(True):
            if not tag.attrs:
                continue

            preserve_map = {
                "a": ["href", "title"],
                "img": ["alt"],
                "table": ["border", "cellpadding", "cellspacing"],
                "td": ["colspan", "rowspan"],
                "th": ["colspan", "rowspan"],
                "ol": ["start", "type"],
                "ul": ["type"],
                "li": ["value"],
            }

            if tag.name == "a":
                allowed = preserve_map["a"]
                attrs_to_keep = {}
                for k, v in tag.attrs.items():
                    if k in allowed:
                        if k == "href" and (v.startswith("http://") or v.startswith("https://") or v.startswith("#")):
                            attrs_to_keep[k] = v
                        elif k == "title":
                            attrs_to_keep[k] = v
                tag.attrs = attrs_to_keep
            elif tag.name in preserve_map:
                allowed = preserve_map[tag.name]
                tag.attrs = {k: v for k, v in tag.attrs.items() if k in allowed}
            else:
                tag.attrs = {}

    def _remove_empty_tags(self, soup: BeautifulSoup):
        empty_tags = True
        while empty_tags:
            empty_tags = False
            for tag in list(soup.find_all(True)):
                if tag.name in {"br", "hr", "img", "col", "input", "meta", "link"}:
                    continue
                text = tag.get_text(strip=True)
                has_children = any(isinstance(c, Tag) for c in tag.children)
                if not text and not has_children:
                    tag.decompose()
                    empty_tags = True

    def _normalize_structure(self, soup: BeautifulSoup):
        body = soup.body if soup.body else soup
        if body is None:
            return

        if body.find("div") is not None and len(body.find_all("div", recursive=False)) > 0:
            container = soup.new_tag("div")
            container["class"] = "doc-container"
            for child in list(body.children):
                if isinstance(child, Tag):
                    container.append(child.extract())
                elif isinstance(child, NavigableString) and child.strip():
                    p = soup.new_tag("p")
                    p.append(str(child).strip())
                    container.append(p)
            body.append(container)

    def _pretty_output(self, soup: BeautifulSoup) -> str:
        body = soup.body if soup.body else soup
        if body is None:
            return ""
        html = str(body)
        html = re.sub(r"\s+", " ", html)
        html = re.sub(r">\s+<", "><", html)
        return html


_dom_cleaner: DOMCleaner | None = None


def get_dom_cleaner() -> DOMCleaner:
    global _dom_cleaner
    if _dom_cleaner is None:
        _dom_cleaner = DOMCleaner()
    return _dom_cleaner
