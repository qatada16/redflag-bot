"""Turn the ESI handbook PDF and the hand-transcribed guideline files into clean, sectioned text."""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pymupdf

ESI_SOURCE = "ESI Implementation Handbook v4, 2012 edition (AHRQ Pub. No. 12-0014)"
FIRST_CONTENT_PAGE = 10
HEADER_BOTTOM = 36
FOOTER_TOP = 740
COLUMN_SPLIT = 300
FIGURE_FONTS = ("HelveticaNeue", "Futura", "Symbol", "ZapfDingbats", "Univers-BoldOblique")
TABLE_FONT_SIZES = (9, 10)
SKIPPED_CHAPTERS = {"Appendix B"}
MIN_TAIL_WORDS = 60
SENTENCE_END =(".", "?", "!", ":", ")", '"')

CHAPTER_KINDS = {
    "Chapter 1": "background",
    "Chapter 2": "criteria",
    "Chapter 3": "criteria",
    "Chapter 4": "criteria",
    "Chapter 5": "criteria",
    "Chapter 6": "criteria",
    "Chapter 7": "implementation",
    "Chapter 8": "quality_improvement",
    "Chapter 9": "worked_case",
    "Chapter 10": "worked_case",
    "Appendix A": "faq",
    "Appendix C": "glossary",
}

CHARACTER_FIXES = {
    "‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": " - ",
    "ﬁ": "fi", "ﬂ": "fl", " ": " ", "•": "-",
}


@dataclass
class Block:
    page: int
    column: int
    top: float
    level: str
    lines: list[str]


@dataclass
class Paragraph:
    page: int
    level: str
    text: str


@dataclass
class Section:
    chapter: str
    section: str
    subsection: str
    page_start: int
    page_end: int
    paragraphs: list[str] = field(default_factory=list)


@dataclass
class Chunk:
    id: str
    source: str
    document: str
    chapter: str
    section: str
    subsection: str
    page_start: int
    page_end: int
    age_group: str
    kind: str
    text: str
    n_words: int


def heading_level(font: str, size: float) -> str:
    if font.startswith("Univers-Bold") and size >= 20:
        return "chapter"
    if font == "Univers-Bold" and size >= 15:
        return "section"
    if font == "StoneSerif-Bold" and 11.5 <= size <= 12.5:
        return "subsection"
    return "body"


def is_dropped_text(font: str, size: float) -> bool:
    if font.startswith(FIGURE_FONTS):
        return True
    return font in ("Univers", "Univers-Bold") and round(size) in (8, *TABLE_FONT_SIZES)


def read_blocks(pdf_path: Path) -> tuple[list[Block], Counter]:
    blocks, dropped = [], Counter()
    with pymupdf.open(pdf_path) as document:
        for index, page in enumerate(document):
            page_number = index + 1
            if page_number < FIRST_CONTENT_PAGE:
                continue
            for raw in page.get_text("dict")["blocks"]:
                lines, level = [], None
                for line in raw.get("lines", []):
                    spans = [span for span in line["spans"] if span["text"].strip()]
                    if not spans:
                        continue
                    top = line["bbox"][1]
                    font, size = spans[0]["font"], spans[0]["size"]
                    text = "".join(span["text"] for span in spans)
                    if top < HEADER_BOTTOM or top > FOOTER_TOP:
                        dropped["header, footer or page number"] += len(text)
                        continue
                    if is_dropped_text(font, size):
                        dropped["figure or table"] += len(text)
                        continue
                    level = level or heading_level(font, size)
                    lines.append(text)
                if lines:
                    x0, y0 = raw["bbox"][0], raw["bbox"][1]
                    column = 0 if x0 < COLUMN_SPLIT or level == "chapter" else 1
                    blocks.append(Block(page_number, column, y0, level, lines))
    blocks.sort(key=lambda block: (block.page, block.level != "chapter", block.column, block.top))
    return blocks, dropped


def vocabulary(blocks: list[Block]) -> set[str]:
    words = Counter()
    for block in blocks:
        for line in block.lines:
            words.update(word.lower() for word in re.findall(r"[A-Za-z]+", line))
    return set(words)


def join_hyphenated(left: str, right: str, known_words: set[str]) -> str:
    left_word = re.search(r"([A-Za-z]+)-$", left)
    right_word = re.match(r"([A-Za-z]+)", right)
    if left_word and right_word and (left_word.group(1) + right_word.group(1)).lower() in known_words:
        return left[:-1] + right
    return left + right


def join_lines(lines: list[str], known_words: set[str]) -> str:
    text = ""
    for line in (line.strip() for line in lines):
        if not text:
            text = line
        elif text.endswith("-") and not text.endswith(" -"):
            text = join_hyphenated(text, line, known_words)
        else:
            text = f"{text} {line}"
    return normalize(text)


def normalize(text: str) -> str:
    for old, new in CHARACTER_FIXES.items():
        text = text.replace(old, new)
    text = re.sub(r"level -(\d)", r"level-\1", text)
    return re.sub(r"\s+", " ", text).strip()


def is_bullet(text: str) -> bool:
    return text.startswith("- ")


def continues(previous: Paragraph, current: Paragraph) -> bool:
    return (
        previous.level == current.level == "body"
        and not is_bullet(current.text)
        and not previous.text.endswith(SENTENCE_END)
        and current.text[:1].islower()
    )


def to_paragraphs(blocks: list[Block]) -> list[Paragraph]:
    known_words = vocabulary(blocks)
    paragraphs: list[Paragraph] = []
    for block in blocks:
        paragraph = Paragraph(block.page, block.level, join_lines(block.lines, known_words))
        if paragraphs and paragraphs[-1].level == paragraph.level != "body" and paragraphs[-1].page == paragraph.page:
            paragraphs[-1].text = f"{paragraphs[-1].text} {paragraph.text}"
        elif paragraphs and continues(paragraphs[-1], paragraph):
            previous = paragraphs[-1]
            if previous.text.endswith("-"):
                previous.text = join_hyphenated(previous.text, paragraph.text, known_words)
            else:
                previous.text = f"{previous.text} {paragraph.text}"
        else:
            paragraphs.append(paragraph)
    return paragraphs


def chapter_key(title: str) -> str:
    match = re.match(r"(Chapter \d+|Appendix [A-Z])", title)
    return match.group(1) if match else title


def to_sections(paragraphs: list[Paragraph]) -> list[Section]:
    sections: list[Section] = []
    chapter = section = subsection = ""
    current: Section | None = None

    def start(page: int) -> Section:
        new = Section(chapter, section or "Overview", subsection, page, page)
        sections.append(new)
        return new

    for paragraph in paragraphs:
        if paragraph.level == "chapter":
            chapter, section, subsection = paragraph.text, "", ""
            current = None
        elif paragraph.level == "section":
            section, subsection = paragraph.text, ""
            current = None
        elif paragraph.level == "subsection":
            subsection = paragraph.text
            current = None
        else:
            current = current or start(paragraph.page)
            current.paragraphs.append(paragraph.text)
            current.page_end = paragraph.page
    return [s for s in sections if s.paragraphs]


def is_reference_list(section: Section) -> bool:
    return section.section.lower().startswith("reference")


def esi_age_group(section: Section) -> str:
    headings = " ".join([section.chapter, section.section, section.subsection]).lower()
    return "child" if "pediatric" in headings else "all"


def join_paragraphs(paragraphs: list[str]) -> str:
    text = paragraphs[0]
    for previous, current in zip(paragraphs, paragraphs[1:]):
        separator = "\n" if is_bullet(current) and (is_bullet(previous) or previous.endswith(":")) else "\n\n"
        text = f"{text}{separator}{current}"
    return text


def pack(paragraphs: list[str], max_words: int) -> list[list[str]]:
    groups, group, words = [], [], 0
    for paragraph in paragraphs:
        size = len(paragraph.split())
        if group and words + size > max_words:
            groups.append(group)
            group, words = [], 0
        group.append(paragraph)
        words += size
    if group:
        groups.append(group)
    if len(groups) > 1 and sum(len(paragraph.split()) for paragraph in groups[-1]) < MIN_TAIL_WORDS:
        groups[-2].extend(groups.pop())
    return groups


def chunk_sections(sections: list[Section], document: str, source: str, kind_of, age_group_of, max_words: int) -> list[Chunk]:
    chunks = []
    for section_index, section in enumerate(sections, start=1):
        for part_index, group in enumerate(pack(section.paragraphs, max_words), start=1):
            text = join_paragraphs(group)
            chunks.append(Chunk(
                id=f"{document}-{section_index:03d}-{part_index}",
                source=source,
                document=document,
                chapter=section.chapter,
                section=section.section,
                subsection=section.subsection,
                page_start=section.page_start,
                page_end=section.page_end,
                age_group=age_group_of(section),
                kind=kind_of(section),
                text=text,
                n_words=len(text.split()),
            ))
    return chunks


def esi_handbook_chunks(pdf_path: Path, max_words: int = 350) -> tuple[list[Chunk], Counter]:
    blocks, dropped = read_blocks(pdf_path)
    sections = to_sections(to_paragraphs(blocks))
    kept = []
    for section in sections:
        if chapter_key(section.chapter) in SKIPPED_CHAPTERS:
            dropped["algorithm figure, transcribed by hand instead"] += sum(map(len, section.paragraphs))
        elif is_reference_list(section):
            dropped["reference lists"] += sum(map(len, section.paragraphs))
        else:
            kept.append(section)
    chunks = chunk_sections(
        kept, "esi_handbook", ESI_SOURCE,
        kind_of=lambda section: CHAPTER_KINDS[chapter_key(section.chapter)],
        age_group_of=esi_age_group,
        max_words=max_words,
    )
    return chunks, dropped


def read_front_matter(text: str) -> tuple[dict, str]:
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, flags=re.S)
    meta = dict(line.split(": ", 1) for line in match.group(1).splitlines())
    return meta, match.group(2)


def transcription_sections(path: Path) -> tuple[dict, list[tuple[str, dict, str]]]:
    meta, body = read_front_matter(path.read_text(encoding="utf-8"))
    sections = []
    for part in re.split(r"^## ", body, flags=re.M)[1:]:
        heading, _, text = part.partition("\n")
        overrides = dict(re.findall(r"\{(\w+)=([\w+<-]+)\}", heading))
        title = re.sub(r"\s*\{.*?\}", "", heading).strip()
        sections.append((title, overrides, text.strip()))
    return meta, sections


def transcription_chunks(path: Path) -> list[Chunk]:
    meta, sections = transcription_sections(path)
    chunks = []
    for index, (title, overrides, text) in enumerate(sections, start=1):
        chunks.append(Chunk(
            id=f"{meta['document']}-{index:03d}-1",
            source=meta["source"],
            document=meta["document"],
            chapter=meta["title"],
            section=title,
            subsection="",
            page_start=int(overrides.get("page", meta["page"])),
            page_end=int(overrides.get("page", meta["page"])),
            age_group=overrides.get("age_group", meta["age_group"]),
            kind=overrides.get("kind", meta["kind"]),
            text=text,
            n_words=len(text.split()),
        ))
    return chunks


def write_jsonl(chunks: list[Chunk], path: Path) -> None:
    with path.open("w", encoding="utf-8") as file:
        for chunk in chunks:
            file.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")
