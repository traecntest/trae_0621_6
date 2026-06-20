from bs4 import BeautifulSoup, Tag
import re
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
from app.core.config import config


@dataclass
class FormatIssue:
    location: str
    issue: str
    suggestion: str
    severity: str

    def to_dict(self) -> Dict[str, str]:
        return {
            "location": self.location,
            "issue": self.issue,
            "suggestion": self.suggestion,
            "severity": self.severity,
        }


class OfficialDocumentRules:
    def __init__(self):
        self.std = config.GOV_STANDARD

    def check_and_fix(self, html_content: str) -> Tuple[List[FormatIssue], str]:
        issues: List[FormatIssue] = []
        if not html_content:
            return issues, ""

        soup = BeautifulSoup(html_content, "lxml")

        self._check_heading_numbers(soup, issues)
        self._check_font_hints(soup, issues)
        self._check_paragraph_structure(soup, issues)
        self._check_punctuation(soup, issues)
        fixed_html = self._apply_fixes(soup)

        return issues, fixed_html

    def _check_heading_numbers(self, soup: BeautifulSoup, issues: List[FormatIssue]):
        headings = soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])
        seen_h1, seen_h2, seen_h3 = set(), set(), set()

        for h in headings:
            tag = h.name
            text = h.get_text(strip=True)
            if not text:
                continue

            if tag == "h1":
                patterns = [r"^[一二三四五六七八九十]+、", r"^第[一二三四五六七八九十]+[章节篇部分]"]
                if not any(re.match(p, text) for p in patterns):
                    issues.append(FormatIssue(
                        location=f"一级标题: {text[:20]}",
                        issue="一级标题未使用中文数字序号",
                        suggestion="建议使用'一、二、三...'或'第一章、第二章...'等格式",
                        severity="warning",
                    ))
                seen_h1.add(text)

            elif tag == "h2":
                patterns = [r"^（[一二三四五六七八九十]+）", r"^\([一二三四五六七八九十]+\)"]
                if not any(re.match(p, text) for p in patterns):
                    issues.append(FormatIssue(
                        location=f"二级标题: {text[:20]}",
                        issue="二级标题未使用括号中文数字序号",
                        suggestion="建议使用'（一）（二）（三）...'格式",
                        severity="warning",
                    ))
                seen_h2.add(text)

            elif tag == "h3":
                patterns = [r"^\d+[.．、]", r"^[（(]\d+[)）]"]
                if not any(re.match(p, text) for p in patterns):
                    issues.append(FormatIssue(
                        location=f"三级标题: {text[:20]}",
                        issue="三级标题未使用阿拉伯数字序号",
                        suggestion="建议使用'1. 2. 3....'或'（1）（2）（3）...'格式",
                        severity="info",
                    ))
                seen_h3.add(text)

    def _check_font_hints(self, soup: BeautifulSoup, issues: List[FormatIssue]):
        h1_count = len(soup.find_all("h1"))
        if h1_count > 0 and h1_count != 1:
            issues.append(FormatIssue(
                location="文档结构",
                issue=f"检测到 {h1_count} 个一级标题",
                suggestion="公文通常只包含1个主标题（一级标题用作章名）",
                severity="info",
            ))

    def _check_paragraph_structure(self, soup: BeautifulSoup, issues: List[FormatIssue]):
        paras = soup.find_all("p")
        for i, p in enumerate(paras[:10], 1):
            text = p.get_text(strip=True)
            if not text:
                continue
            if len(text) > 500:
                issues.append(FormatIssue(
                    location=f"第{i}段",
                    issue="段落过长，可能影响阅读体验",
                    suggestion="建议将长段落拆分为多个短段落，每段300字以内",
                    severity="info",
                ))

    def _check_punctuation(self, soup: BeautifulSoup, issues: List[FormatIssue]):
        full_text = soup.get_text()
        en_punct = []
        mapping = {",": "，", ".": "。", "?": "？", "!": "！", ";": "；", ":": "："}
        for ep in [",", ".", "?", "!", ";", ":"]:
            cnt = full_text.count(ep)
            if cnt > 3:
                en_punct.append(f"{ep}({cnt}处)")
        if en_punct:
            issues.append(FormatIssue(
                location="全文",
                issue="可能存在英文标点混用: " + ", ".join(en_punct),
                suggestion="公文应使用中文全角标点，建议将半角标点替换为对应全角标点",
                severity="warning",
            ))

    def _apply_fixes(self, soup: BeautifulSoup) -> str:
        for tag in soup.find_all(True):
            if tag.name not in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "span"):
                continue
            text_content = tag.get_text()
            if not text_content:
                continue
            mapping = {",": "，", "?": "？", "!": "！", ";": "；"}
            for ep, cp in mapping.items():
                text_content = text_content.replace(ep, cp)

            def replace_period(match):
                s, e = match.group(1), match.group(2)
                return f"{s}。{e}"

            text_content = re.sub(r"([\u4e00-\u9fa50-9])\.(\s|$|[\u4e00-\u9fa5])", replace_period, text_content)

            text_content = re.sub(r"(\s):(\s)", r"\1：\2", text_content)

            tag.clear()
            tag.append(text_content)

        body = soup.body if soup.body else soup
        if body is None:
            return ""
        html = str(body)
        html = re.sub(r">\s+<", "><", html)
        return html

    def get_standard_specs(self) -> Dict[str, Any]:
        return dict(self.std)


_rules_engine: OfficialDocumentRules | None = None


def get_rules_engine() -> OfficialDocumentRules:
    global _rules_engine
    if _rules_engine is None:
        _rules_engine = OfficialDocumentRules()
    return _rules_engine
