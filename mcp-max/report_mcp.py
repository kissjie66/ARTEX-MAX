#!/usr/bin/env python3
"""artex-report MCP: build a submission-ready Word report (one finding -> one docx) following src-acceptance's 13 items."""
import json
import os
import time

from mcp_core import MCPServer

try:
    from docx import Document
    from docx.shared import Pt
except Exception as exc:  # pragma: no cover
    Document = None
    _IMPORT_ERR = str(exc)

SECTIONS = [
    ("1. 漏洞标题", "title"),
    ("2. 目标", "target"),
    ("3. 身份与前置", "identity"),
    ("4. 复现步骤", "steps"),
    ("5. 响应证据", "response"),
    ("6. 危害证明", "impact"),
    ("7. 数据量", "data_count"),
    ("8. 数据是否未脱敏", "unmasked"),
    ("9. 复现命令", "repro_cmd"),
    ("10. 附件", "attachments"),
    ("11. 验证时间", "verified_at"),
    ("12. 修复建议", "fix"),
    ("13. 未验证范围", "unverified"),
]


def report_docx(finding: str, out_path: str = "") -> str:
    """Render one finding (JSON string or path to JSON file) into a Word .docx with src-acceptance's 13 items. Missing items are flagged 待补."""
    if Document is None:
        return "ERROR: python-docx not installed in this container: " + _IMPORT_ERR
    if os.path.isfile(finding):
        data = json.load(open(finding, encoding="utf-8"))
    else:
        data = json.loads(finding)
    title = data.get("title") or "未命名漏洞"
    if not out_path:
        safe = "".join(c for c in title if c.isalnum() or c in "-_ ").strip().replace(" ", "_")[:60] or "finding"
        out_path = os.path.join(os.path.expanduser("~"), safe + ".docx")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)

    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "微软雅黑"
    st.font.size = Pt(10.5)
    doc.add_heading(title, level=0)
    doc.add_paragraph(f"生成时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")

    missing = []
    for label, key in SECTIONS:
        doc.add_heading(label, level=1)
        val = data.get(key)
        if val in (None, "", [], {}):
            missing.append(label)
            doc.add_paragraph("【待补】")
            continue
        if isinstance(val, list):
            for i, item in enumerate(val, 1):
                doc.add_paragraph(f"{i}. {item}")
        elif isinstance(val, dict):
            for k, v in val.items():
                doc.add_paragraph(f"{k}: {v}")
        else:
            doc.add_paragraph(str(val))
    doc.save(out_path)
    return json.dumps({"saved": out_path, "missing_items": missing,
                       "complete": len(missing) == 0}, ensure_ascii=False, indent=1)


srv = MCPServer("artex-report")
srv.tool("report_docx", "Render one finding JSON into a Word .docx following src-acceptance 13 items; flags missing items as 待补.", {
    "type": "object",
    "properties": {"finding": {"type": "string", "description": "JSON string or path to JSON file"},
                   "out_path": {"type": "string", "default": ""}},
    "required": ["finding"]})(report_docx)

if __name__ == "__main__":
    srv.serve()
