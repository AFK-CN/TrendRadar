#!/usr/bin/env python3
"""Build the Juewei brand-intelligence workbench from TrendRadar HTML reports."""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timedelta
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
REPORT_FILE = ROOT / "index.html"
HISTORY_DIR = ROOT / "output" / "html"
EDITOR_DIST = ROOT / "editor" / "dist"
SITE_DIR = ROOT / "site"
TIMEZONE = ZoneInfo("Asia/Shanghai")
RETENTION_DAYS = 90

CATEGORIES = {
    "brand": {
        "title": "品牌传播",
        "description": "绝味集团及旗下品牌声量、传播动作、产品与门店话题",
        "groups": {
            "绝味集团", "绝小鲜", "廖记棒棒鸡", "盛香亭", "邻家奈奈", "精武",
            "品牌营销与传播",
        },
    },
    "competitors": {
        "title": "竞品动态",
        "description": "卤味、休闲食品及量贩零食品牌的产品、门店、营销与经营变化",
        "groups": {
            "卤味核心竞品", "卤味行业", "量贩零食", "休闲食品品牌",
        },
    },
    "industry": {
        "title": "行业研究",
        "description": "食品安全、监管政策、冷链供应链、消费趋势与零售渠道变化",
        "groups": {
            "食品零售与连锁经营", "本地生活与即时零售", "食品安全与监管",
            "食品产业政策", "鲜食与冷链供应链", "预制菜与方便食品",
            "消费趋势", "食品企业资本与经营",
        },
    },
}


class ReportGroupParser(HTMLParser):
    """Extract keyword group names and news counts from the generated report."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.group_depth: int | None = None
        self.capture: tuple[str, int] | None = None
        self.current: dict | None = None
        self.groups: list[dict] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "div":
            return
        self.depth += 1
        attr = dict(attrs)
        classes = set((attr.get("class") or "").split())

        if "word-group" in classes and attr.get("data-tab-index") is not None:
            if self.current:
                self.groups.append(self.current)
            self.current = {"name": "", "count": 0, "news_count": 0}
            self.group_depth = self.depth
            self.capture = None
            return

        if not self.current:
            return
        if "news-item" in classes:
            self.current["news_count"] += 1
        if "word-name" in classes:
            self.capture = ("name", self.depth)
        elif "word-count" in classes:
            self.capture = ("count_text", self.depth)

    def handle_data(self, data: str) -> None:
        if not self.current or not self.capture:
            return
        key, _ = self.capture
        if key in {"name", "count_text"}:
            self.current[key] = self.current.get(key, "") + data

    def handle_endtag(self, tag: str) -> None:
        if tag != "div":
            return
        if self.capture and self.capture[1] == self.depth:
            self.capture = None
        if self.current and self.group_depth == self.depth:
            raw_count = self.current.pop("count_text", "")
            match = re.search(r"\d+", raw_count)
            self.current["count"] = int(match.group()) if match else self.current["news_count"]
            self.current["name"] = unescape(self.current["name"]).strip()
            self.groups.append(self.current)
            self.current = None
            self.group_depth = None
        self.depth = max(0, self.depth - 1)

    def close(self) -> None:
        super().close()
        if self.current:
            raw_count = self.current.pop("count_text", "")
            match = re.search(r"\d+", raw_count)
            self.current["count"] = int(match.group()) if match else self.current["news_count"]
            self.current["name"] = unescape(self.current["name"]).strip()
            self.groups.append(self.current)
            self.current = None


def parse_groups(report_html: str) -> list[dict]:
    parser = ReportGroupParser()
    parser.feed(report_html)
    parser.close()
    return [group for group in parser.groups if group.get("name")]


def category_metrics(groups: list[dict]) -> dict[str, dict]:
    by_name = {group["name"]: group for group in groups}
    result = {}
    for key, category in CATEGORIES.items():
        matched = [by_name[name] for name in category["groups"] if name in by_name]
        result[key] = {
            "title": category["title"],
            "description": category["description"],
            "group_count": len(matched),
            "news_count": sum(item["news_count"] for item in matched),
            "matched_groups": [item["name"] for item in matched],
        }
    return result


def inject_category_filter(source: str, group_names: set[str]) -> str:
    names_json = json.dumps(sorted(group_names), ensure_ascii=False)
    addon = f"""
<style>.tr-category-hidden{{display:none!important}}</style>
<script id="juewei-category-filter">
(() => {{
  const allowed = new Set({names_json});
  const apply = () => {{
    document.querySelectorAll('.word-group[data-tab-index]').forEach((group) => {{
      const name = group.querySelector('.word-name')?.textContent.trim() || '';
      group.classList.toggle('tr-category-hidden', !allowed.has(name));
    }});
    document.querySelectorAll('.tab-btn').forEach((button) => {{
      const label = button.textContent.trim();
      const show = [...allowed].some((name) => label.startsWith(name));
      button.classList.toggle('tr-category-hidden', !show);
    }});
  }};
  apply();
  document.addEventListener('DOMContentLoaded', apply, {{ once: true }});
  const target = document.querySelector('.tab-bar-wrapper') || document.body;
  if (target) new MutationObserver(apply).observe(target, {{
    childList: true, subtree: true, characterData: true
  }});
}})();
</script>
"""
    if re.search(r"</body\s*>", source, flags=re.IGNORECASE):
        return re.sub(r"</body\s*>", addon + "\n</body>", source, count=1, flags=re.IGNORECASE)
    return source + addon


def report_timestamp() -> str:
    if REPORT_FILE.exists():
        return datetime.fromtimestamp(REPORT_FILE.stat().st_mtime, TIMEZONE).strftime("%Y-%m-%d %H:%M")
    return datetime.now(TIMEZONE).strftime("%Y-%m-%d %H:%M")


def copy_history() -> list[dict]:
    archive_root = SITE_DIR / "reports" / "history"
    archive_root.mkdir(parents=True, exist_ok=True)
    items: list[dict] = []
    cutoff = datetime.now(TIMEZONE).date() - timedelta(days=RETENTION_DAYS)

    if not HISTORY_DIR.exists():
        return items

    for source in sorted(HISTORY_DIR.rglob("*.html"), reverse=True):
        relative = source.relative_to(HISTORY_DIR)
        if relative.parts and relative.parts[0] == "latest":
            continue
        date_match = re.match(r"^\d{4}-\d{2}-\d{2}$", relative.parts[0]) if relative.parts else None
        if date_match:
            try:
                report_date = datetime.strptime(relative.parts[0], "%Y-%m-%d").date()
                if report_date < cutoff:
                    continue
            except ValueError:
                pass
        destination = archive_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        items.append({
            "date": relative.parts[0] if relative.parts else "未分类",
            "name": source.stem,
            "path": "reports/history/" + relative.as_posix(),
        })
    return sorted(items, key=lambda item: (item["date"], item["name"]), reverse=True)


def write_archive_page(items: list[dict]) -> None:
    rows = []
    for item in items:
        label = f'{item["date"]} · {item["name"]}'
        relative = item["path"].removeprefix("reports/history/")
        rows.append(
            f'<a class="archive-row" href="{escape(relative)}">'
            f'<span>{escape(label)}</span><span>查看报告 ↗</span></a>'
        )
    body = "\n".join(rows) if rows else '<div class="empty">暂时没有历史报告。完成首次采集后，这里会自动建立归档。</div>'
    html = f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>历史报告 | 绝味集团品牌情报工作台</title>
<style>
body{{margin:0;background:#f5f7fa;color:#172033;font:15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
main{{max-width:900px;margin:40px auto;padding:24px}}h1{{font-size:26px}}.archive-row{{display:flex;justify-content:space-between;gap:20px;padding:16px 18px;margin:8px 0;background:#fff;border:1px solid #e5eaf0;border-radius:12px;color:#172033;text-decoration:none}}.archive-row:hover{{border-color:#8aa4c5}}.archive-row span:last-child{{color:#52749c;white-space:nowrap}}.empty{{padding:24px;background:#fff;border-radius:12px;color:#64748b}}a.back{{color:#52749c;text-decoration:none}}
</style><main><a class="back" href="../../index.html">← 返回工作台</a><h1>历史报告</h1><p>保留最近 {RETENTION_DAYS} 天的采集快照。</p>{body}</main></html>"""
    (SITE_DIR / "reports" / "history" / "index.html").write_text(html, encoding="utf-8")


def dashboard_html(metrics: dict, items: list[dict], timestamp: str, group_total: int) -> str:
    cards = []
    for key in ("brand", "competitors", "industry"):
        metric = metrics[key]
        cards.append(f"""
<a class="metric-card" href="reports/{key}.html">
  <div class="metric-title">{escape(metric["title"])}</div>
  <div class="metric-number">{metric["news_count"]}<small> 条</small></div>
  <div class="metric-desc">{escape(metric["description"])}</div>
  <div class="metric-foot">{metric["group_count"]} 个命中分组 <span>查看分类报告 ↗</span></div>
</a>""")
    recent = []
    for item in items[:8]:
        relative = item["path"].removeprefix("reports/")
        recent.append(f'<a class="recent-row" href="reports/{escape(relative)}"><span>{escape(item["date"])} · {escape(item["name"])}</span><span>打开 ↗</span></a>')
    recent_html = "\n".join(recent) if recent else '<div class="empty">首次采集完成后，历史报告会自动出现在这里。</div>'
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>绝味集团品牌情报工作台</title>
<style>
:root{{--bg:#f4f6f9;--card:#fff;--ink:#172033;--muted:#667085;--line:#e5eaf0;--blue:#315f91;--blue-soft:#edf4fb;--green:#147d64}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
a{{color:inherit;text-decoration:none}}.shell{{max-width:1180px;margin:0 auto;padding:34px 24px 56px}}
.top{{display:flex;justify-content:space-between;align-items:center;gap:18px;margin-bottom:28px}}.brand{{display:flex;align-items:center;gap:12px}}.mark{{width:42px;height:42px;border-radius:12px;background:#183b5d;color:#fff;display:grid;place-items:center;font-weight:800;letter-spacing:1px}}.eyebrow{{font-size:12px;color:var(--muted);letter-spacing:.08em}}h1{{font-size:27px;line-height:1.25;margin:2px 0 0}}.top-links{{display:flex;gap:10px;flex-wrap:wrap}}.top-links a,.button{{padding:9px 13px;border:1px solid var(--line);border-radius:9px;background:#fff;font-size:13px;color:#344054}}.hero{{background:linear-gradient(120deg,#183b5d,#315f91);color:#fff;border-radius:18px;padding:26px 28px;margin-bottom:22px}}.hero h2{{font-size:20px;margin:0 0 7px}}.hero p{{margin:0;color:#dbe7f3;max-width:760px}}.meta{{display:flex;gap:18px;flex-wrap:wrap;margin-top:18px;font-size:12px;color:#dbe7f3}}.section-title{{font-size:17px;margin:28px 0 12px}}.cards{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}}.metric-card{{display:block;background:var(--card);border:1px solid var(--line);border-radius:15px;padding:19px;transition:transform .15s,border-color .15s}}.metric-card:hover{{transform:translateY(-2px);border-color:#9eb4ca}}.metric-title{{font-size:15px;font-weight:700}}.metric-number{{font-size:34px;font-weight:750;letter-spacing:-.04em;margin:9px 0 1px}}.metric-number small{{font-size:13px;font-weight:500;color:var(--muted)}}.metric-desc{{min-height:48px;color:var(--muted);font-size:13px}}.metric-foot{{display:flex;justify-content:space-between;gap:8px;border-top:1px solid var(--line);padding-top:12px;margin-top:14px;color:var(--muted);font-size:12px}}.metric-foot span{{color:var(--blue);font-weight:650}}.columns{{display:grid;grid-template-columns:1.3fr .7fr;gap:14px}}.panel{{background:#fff;border:1px solid var(--line);border-radius:15px;padding:20px}}.panel h3{{font-size:15px;margin:0 0 12px}}.recent-row{{display:flex;justify-content:space-between;gap:12px;padding:11px 0;border-bottom:1px solid #f0f2f5;font-size:13px}}.recent-row:last-child{{border-bottom:0}}.recent-row span:last-child{{color:var(--blue);white-space:nowrap}}.quick{{display:grid;gap:9px}}.quick a{{padding:12px;border-radius:10px;background:var(--blue-soft);color:#254d75;font-size:13px;font-weight:650}}.status{{margin-top:14px;padding:13px;border-radius:10px;background:#f8fafc;color:#475467;font-size:12px}}.status strong{{color:#344054}}.empty{{padding:18px;background:#f8fafc;border-radius:10px;color:var(--muted);font-size:13px}}.footer{{color:#8a94a6;font-size:11px;margin-top:25px}}@media(max-width:800px){{.cards{{grid-template-columns:1fr}}.columns{{grid-template-columns:1fr}}.top{{align-items:flex-start;flex-direction:column}}h1{{font-size:23px}}.shell{{padding:22px 15px 40px}}.metric-desc{{min-height:0}}}}
</style></head>
<body><main class="shell">
<header class="top"><div class="brand"><div class="mark">绝味</div><div><div class="eyebrow">BRAND INTELLIGENCE</div><h1>绝味集团品牌情报工作台</h1></div></div>
<nav class="top-links"><a href="reports/latest.html">最新报告</a><a href="reports/history/index.html">历史归档</a><a href="editor/index.html">配置中心</a><a href="https://github.com/AFK-CN/TrendRadar/actions">运行记录 ↗</a></nav></header>
<section class="hero"><h2>品牌传播 · 竞品动态 · 食品行业研究</h2><p>聚合公开热榜、行业订阅与定向搜索结果，按业务主题分类呈现。用于发现信号、跟踪变化和辅助研判；重要信息请回到原始来源核实。</p><div class="meta"><span>报告更新：{escape(timestamp)}</span><span>命中分组：{group_total}</span><span>历史归档：最近 {RETENTION_DAYS} 天</span></div></section>
<h2 class="section-title">情报分类</h2><section class="cards">{{cards_join}}</section>
<h2 class="section-title">报告与工具</h2><section class="columns">
<div class="panel"><h3>最近报告</h3>{recent_html}</div>
<div class="panel"><h3>常用入口</h3><div class="quick"><a href="reports/latest.html">打开最新完整报告 →</a><a href="reports/history/index.html">按日期回看历史报告 →</a><a href="editor/index.html">调整监测关键词与配置 →</a><a href="https://github.com/AFK-CN/TrendRadar/actions/workflows/crawler.yml">手动触发采集 →</a></div>
<div class="status"><strong>监测说明</strong><br>当前报告基于已启用的热榜平台与 RSS。定向联网搜索需配置 WEB_SEARCH_API_KEY 并启用 web_search；AI 研判需配置 AI_API_KEY 并启用 ai_analysis。未配置的能力不会显示为已启用。</div></div>
</section><div class="footer">绝味集团品牌情报工作台 · TrendRadar · 自动采集时间以 GitHub Actions 实际启动时间为准</div>
</main></body></html>""".replace("{cards_join}", "\n".join(cards))


def main() -> None:
    if not REPORT_FILE.exists():
        raise SystemExit("未找到根目录 index.html：请先成功运行 TrendRadar 采集任务。")
    if not EDITOR_DIST.exists():
        raise SystemExit("未找到 editor/dist：请先完成可视化配置编辑器构建。")

    report_html = REPORT_FILE.read_text(encoding="utf-8")
    groups = parse_groups(report_html)
    metrics = category_metrics(groups)

    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    (SITE_DIR / "reports").mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPORT_FILE, SITE_DIR / "reports" / "latest.html")

    for key, category in CATEGORIES.items():
        filtered = inject_category_filter(report_html, category["groups"])
        (SITE_DIR / "reports" / f"{key}.html").write_text(filtered, encoding="utf-8")

    shutil.copytree(EDITOR_DIST, SITE_DIR / "editor")
    items = copy_history()
    write_archive_page(items)

    timestamp = report_timestamp()
    (SITE_DIR / "index.html").write_text(
        dashboard_html(metrics, items, timestamp, len(groups)), encoding="utf-8"
    )
    (SITE_DIR / ".nojekyll").write_text("", encoding="utf-8")
    (SITE_DIR / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (SITE_DIR / "workbench-manifest.json").write_text(
        json.dumps({
            "generated_at": timestamp,
            "groups": groups,
            "categories": metrics,
            "history_count": len(items),
            "history_retention_days": RETENTION_DAYS,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"工作台构建完成：{SITE_DIR}")
    print(f"关键词分组：{len(groups)}；历史报告：{len(items)}；报告更新时间：{timestamp}")


if __name__ == "__main__":
    main()
