#!/usr/bin/env python3
"""
Merge multiple markdown files into a single PDF.

Usage:
    python merge_to_pdf.py file1.md file2.md file3.md output.pdf
    python merge_to_pdf.py --toc toc.md output.pdf  # Use TOC file to define order
    python merge_to_pdf.py --folder ./docs output.pdf  # Merge all .md files in folder

Requirements:
    pip install weasyprint markdown pyyaml
"""

import argparse
import re
import sys
from pathlib import Path
from typing import List

import markdown
import yaml
from weasyprint import CSS, HTML

from md_to_pdf import parse_frontmatter, extract_metadata, build_css_styles


def extract_links_from_toc(toc_content: str, base_dir: Path) -> List[Path]:
    """Extract markdown file paths from TOC file with [[links]]."""
    files = []
    
    # Pattern to match [[filename]] or [[filename|display]]
    pattern = r'\[\[([^\|\]]+)(?:\|[^\]]+)?\]\]'
    matches = re.findall(pattern, toc_content)
    
    for match in matches:
        # Try different extensions
        for ext in ['.md', '.markdown']:
            file_path = base_dir / f"{match}{ext}"
            if file_path.exists():
                files.append(file_path)
                break
        else:
            # Try as-is (might already have extension)
            file_path = base_dir / match
            if file_path.exists() and file_path.suffix in ['.md', '.markdown']:
                files.append(file_path)
    
    return files


def merge_markdown_to_pdf(
    md_files: List[str],
    pdf_file: str,
    page_size: str = 'A4',
    margins: str = '2.5cm 2cm',
    page_numbers: bool = True,
    add_toc: bool = True
) -> str:
    """
    Merge multiple markdown files into a single PDF.

    Args:
        md_files: List of markdown file paths
        pdf_file: Output PDF file path
        page_size: Page size
        margins: Page margins
        page_numbers: Whether to add page numbers
        add_toc: Whether to add a table of contents at the beginning

    Returns:
        Path to generated PDF file
    """
    html_parts = []
    all_metadata = {}
    
    # Process each file
    for md_file in md_files:
        md_path = Path(md_file)
        if not md_path.exists():
            print(f"Warning: File not found, skipping: {md_file}")
            continue
        
        # Read and parse
        md_content = md_path.read_text(encoding='utf-8')
        frontmatter, body = parse_frontmatter(md_content)
        
        # Extract metadata (use first file's metadata as primary)
        if not all_metadata:
            all_metadata = extract_metadata(frontmatter, md_path)
        
        # Convert to HTML
        html_content = markdown.markdown(
            body,
            extensions=['tables', 'fenced_code', 'codehilite', 'toc']
        )
        
        # Add file separator
        html_parts.append(f'<div class="file-separator"><h1>{md_path.stem}</h1></div>')
        html_parts.append(html_content)
    
    # Build table of contents if requested
    toc_html = ""
    if add_toc:
        toc_items = []
        for i, md_file in enumerate(md_files, 1):
            md_path = Path(md_file)
            if md_path.exists():
                toc_items.append(f'<li><a href="#file-{i}">{md_path.stem}</a></li>')
        
        if toc_items:
            toc_html = f"""
<div class="table-of-contents">
<h1>目录</h1>
<ol>
{''.join(toc_items)}
</ol>
</div>
<div class="page-break"></div>
"""
    
    # Combine all HTML
    full_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>{all_metadata.get('title', 'Merged Document')}</title>
</head>
<body>
{toc_html}
{''.join(html_parts)}
</body>
</html>"""
    
    # Build CSS
    css_styles = build_css_styles(page_size, margins, page_numbers)
    css_styles += """
.file-separator {
    page-break-before: always;
    margin-top: 2em;
}

.page-break {
    page-break-after: always;
}

.table-of-contents {
    margin-bottom: 2em;
}

.table-of-contents ol {
    list-style-type: decimal;
    padding-left: 2em;
}

.table-of-contents a {
    color: #0066cc;
    text-decoration: none;
}

.table-of-contents a:hover {
    text-decoration: underline;
}
"""
    
    # Generate PDF
    pdf_metadata = {}
    if 'title' in all_metadata:
        pdf_metadata['title'] = all_metadata['title']
    if 'author' in all_metadata:
        pdf_metadata['author'] = all_metadata['author']
    
    html_doc = HTML(string=full_html)
    html_doc.write_pdf(
        pdf_file,
        stylesheets=[CSS(string=css_styles)],
        metadata=pdf_metadata if pdf_metadata else None
    )
    
    return pdf_file


def main():
    parser = argparse.ArgumentParser(
        description='Merge multiple markdown files into a single PDF'
    )
    parser.add_argument('output', help='Output PDF file')
    parser.add_argument(
        'files',
        nargs='*',
        help='Input markdown files (or use --toc or --folder)'
    )
    parser.add_argument(
        '--toc',
        help='Table of contents file (markdown with [[links]])'
    )
    parser.add_argument(
        '--folder',
        help='Folder containing markdown files to merge'
    )
    parser.add_argument(
        '--page-size',
        default='A4',
        help='Page size (default: A4)'
    )
    parser.add_argument(
        '--margins',
        default='2.5cm 2cm',
        help='Page margins (default: "2.5cm 2cm")'
    )
    parser.add_argument(
        '--no-page-numbers',
        action='store_true',
        help='Do not add page numbers'
    )
    parser.add_argument(
        '--no-toc',
        action='store_true',
        help='Do not add table of contents'
    )
    
    args = parser.parse_args()
    
    md_files = []
    
    # Handle TOC file
    if args.toc:
        toc_path = Path(args.toc)
        if not toc_path.exists():
            print(f"Error: TOC file not found: {args.toc}")
            sys.exit(1)
        
        toc_content = toc_path.read_text(encoding='utf-8')
        base_dir = toc_path.parent
        md_files = extract_links_from_toc(toc_content, base_dir)
        
        if not md_files:
            print("Warning: No files found in TOC")
            sys.exit(1)
    
    # Handle folder
    elif args.folder:
        folder_path = Path(args.folder)
        if not folder_path.is_dir():
            print(f"Error: Folder not found: {args.folder}")
            sys.exit(1)
        
        md_files = sorted(folder_path.glob('*.md')) + sorted(folder_path.glob('*.markdown'))
        
        if not md_files:
            print(f"Warning: No markdown files found in {args.folder}")
            sys.exit(1)
    
    # Handle direct file list
    elif args.files:
        md_files = [Path(f) for f in args.files]
    
    else:
        print("Error: Must provide files, --toc, or --folder")
        parser.print_help()
        sys.exit(1)
    
    # Verify files exist
    existing_files = [str(f) for f in md_files if f.exists()]
    if not existing_files:
        print("Error: No valid markdown files found")
        sys.exit(1)
    
    print(f"Merging {len(existing_files)} files into {args.output}...")
    
    output = merge_markdown_to_pdf(
        existing_files,
        args.output,
        page_size=args.page_size,
        margins=args.margins,
        page_numbers=not args.no_page_numbers,
        add_toc=not args.no_toc
    )
    
    print(f"Generated: {output}")

if __name__ == "__main__":
    main()
