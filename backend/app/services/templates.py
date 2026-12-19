"""内置任务模板：新用户不用看文档，选一个模板、填好输入就能完成第一个任务。"""

from __future__ import annotations

from typing import Any

TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "data-report",
        "title": "数据分析报告",
        "category": "数据分析",
        "description": "上传 CSV/Excel，自动算指标、画图表、写中文分析报告。",
        "needs_upload": True,
        "sample_file": "sales.csv",
        "prompt": (
            "inputs/sales.csv 是某公司 2026 年 7–10 月的销售明细（列：date, product, region, units, unit_price）。"
            "请用 Python 分析这份数据：计算每月总销售额、各产品/各区域的变化，找出 10 月销售额下滑的主要原因，"
            "并产出一份中文 Markdown 报告保存到 outputs/report.md，至少包含一张图表保存为 outputs/chart.png"
            "（用 matplotlib 绘制，注意中文字体正常显示；如果没有中文字体就用英文标签）。"
            "报告里要写清关键数字（各月总额、下滑的产品/区域及幅度）、原因分析和 2–3 条建议，并引用图表文件名。"
        ),
    },
    {
        "id": "research-report",
        "title": "调研报告",
        "category": "调研",
        "description": "联网检索资料，输出带来源链接、对比表格和结论的中文报告。",
        "needs_upload": False,
        "sample_file": None,
        "prompt": (
            "请联网调研 2026 年主流开源 AI Agent 开发框架的现状，重点对比 Pydantic AI、LangGraph、"
            "OpenAI Agents SDK、CrewAI 四个框架。产出一份中文 Markdown 报告保存到 outputs/research.md，"
            "内容包含：每个框架的定位与特点、一个横向对比表（语言、核心抽象、工具/审批支持、适用场景）、"
            "选型建议，并为关键事实附上来源链接（Markdown 链接格式）。"
        ),
    },
    {
        "id": "data-cleaning",
        "title": "表格清洗",
        "category": "数据处理",
        "description": "日期/金额/空格/重复/缺失一次性规整，并说明每一步怎么处理。",
        "needs_upload": True,
        "sample_file": "messy_orders.csv",
        "prompt": (
            "inputs/messy_orders.csv 是一份杂乱的订单表（列：order_id, order_date, customer, region, amount, status），"
            "里面可能有重复行、日期格式不统一、金额带货币符号/千分位、地区或状态有多余空格、缺失值。"
            "请用 Python 清洗成规整的表格保存为 outputs/clean_orders.csv（UTF-8，日期统一为 YYYY-MM-DD，"
            "金额统一为数字，地区/状态去掉首尾空格，订单号去重），并写一份 outputs/cleaning_notes.md，"
            "说明发现了哪些问题、每类问题如何处理、清洗前后的行数。"
        ),
    },
    {
        "id": "small-tool",
        "title": "写个小工具",
        "category": "编程",
        "description": "生成可直接运行的脚本和自测用例，并真的跑通测试。",
        "needs_upload": False,
        "sample_file": None,
        "prompt": (
            "请帮我写一个 Python 命令行小工具 wordcount.py：用法 `python wordcount.py <文本文件>`，输出 JSON，"
            "包含 lines（行数）、words（词数，按空白切分）、chars（字符数）、top_words（出现频率最高的 5 个词及其次数，"
            "忽略大小写，按次数降序）。要求把工具代码保存为 outputs/wordcount.py，把自测脚本保存为 "
            "outputs/test_wordcount.py，自测脚本要真的运行验证并全部通过，最后告诉我测试结果。"
        ),
    },
    {
        "id": "file-organize",
        "title": "文件整理",
        "category": "文件整理",
        "description": "上传多份文件，按类型/日期归档、重命名并输出整理清单。",
        "needs_upload": True,
        "sample_file": None,
        "prompt": (
            "请整理 inputs/ 里的文件：按文件类型或主题分到 outputs/organized/ 下的子目录，文件名保持可读，"
            "并生成 outputs/organization_report.md 列出每个文件原来的位置、新位置和整理依据；"
            "如果发现重复文件，单独放到 outputs/organized/duplicates/ 并在报告里说明。"
        ),
    },
]


def list_templates() -> list[dict[str, Any]]:
    return TEMPLATES
