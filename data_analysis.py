"""
数据分析与报告生成模块

对爬取的豆瓣电影 Top250 数据进行统计分析，
生成图表和 HTML 报告。
"""

import base64
import io
import logging
import os
from collections import Counter
from typing import List, Tuple

import matplotlib
matplotlib.use("Agg")  # 非交互式后端，无需 GUI
import matplotlib.pyplot as plt
import pandas as pd
from jinja2 import Template

logger = logging.getLogger("douban_spider")

# 设置 matplotlib 中文字体
plt.rcParams["font.sans-serif"] = [
    "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei",
    "SimHei", "Arial Unicode MS", "DejaVu Sans",
]
plt.rcParams["axes.unicode_minus"] = False


class DataAnalysis:
    """
    数据分析类

    根据清洗后的 DataFrame 生成统计图表和 HTML 报告。
    """

    def __init__(self, df: pd.DataFrame, output_dir: str = "output"):
        """
        初始化分析模块。

        Args:
            df: 清洗后的电影 DataFrame
            output_dir: 输出目录
        """
        self.df = df
        self.output_dir = output_dir
        self.chart_dir = os.path.join(output_dir, "charts")
        os.makedirs(self.chart_dir, exist_ok=True)
        self._chart_base64: dict = {}  # 缓存图表的 base64 编码

    # --------------------------------------------------------
    # 图表生成
    # --------------------------------------------------------

    def _save_and_encode(self, fig: plt.Figure, name: str) -> str:
        """保存图表为 PNG 并返回 base64 编码。"""
        # 保存到文件
        path = os.path.join(self.chart_dir, f"{name}.png")
        fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
        logger.info(f"图表已保存: {path}")

        # base64 编码（用于 HTML 内联）
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor="white")
        buf.seek(0)
        b64 = base64.b64encode(buf.read()).decode("utf-8")
        plt.close(fig)
        return b64

    def chart_year_distribution(self) -> str:
        """
        生成各年代电影数量分布图。

        将年份按 10 年为一个年代分组统计。

        Returns:
            图表的 base64 编码字符串
        """
        df_valid = self.df[self.df["上映年份"].str.match(r"^\d{4}$", na=False)].copy()
        df_valid["年代"] = (df_valid["上映年份"].astype(int) // 10 * 10).astype(str) + "s"

        decade_counts = df_valid["年代"].value_counts().sort_index()

        fig, ax = plt.subplots(figsize=(10, 5))
        colors = plt.cm.viridis([i / len(decade_counts) for i in range(len(decade_counts))])
        bars = ax.bar(decade_counts.index, decade_counts.values, color=colors, edgecolor="white")

        # 在柱子上方标注数量
        for bar, val in zip(bars, decade_counts.values):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.3,
                    str(val), ha="center", va="bottom", fontsize=10, fontweight="bold")

        ax.set_title("豆瓣 Top250 各年代电影数量分布", fontsize=14, fontweight="bold", pad=15)
        ax.set_xlabel("年代", fontsize=12)
        ax.set_ylabel("电影数量", fontsize=12)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        b64 = self._save_and_encode(fig, "year_distribution")
        self._chart_base64["year"] = b64
        return b64

    def chart_country_distribution(self) -> str:
        """
        生成各国家/地区电影数量分布图。

        Returns:
            图表的 base64 编码字符串
        """
        # 拆分多国家合拍的情况
        countries: List[str] = []
        for val in self.df["制片国家/地区"].dropna():
            for c in str(val).split():
                c = c.strip()
                if c:
                    countries.append(c)

        counter = Counter(countries)
        top_n = 15  # 显示前 15 个国家
        most_common: List[Tuple[str, int]] = counter.most_common(top_n)
        labels, values = zip(*most_common) if most_common else ([], [])

        fig, ax = plt.subplots(figsize=(10, 6))
        colors = plt.cm.Set3([i / len(labels) for i in range(len(labels))])
        bars = ax.barh(range(len(labels)), values, color=colors, edgecolor="white")
        ax.set_yticks(range(len(labels)))
        ax.set_yticklabels(labels, fontsize=11)
        ax.invert_yaxis()

        for bar, val in zip(bars, values):
            ax.text(bar.get_width() + 0.3, bar.get_y() + bar.get_height() / 2,
                    str(val), va="center", fontsize=10, fontweight="bold")

        ax.set_title("豆瓣 Top250 各国家/地区电影数量", fontsize=14, fontweight="bold", pad=15)
        ax.set_xlabel("电影数量", fontsize=12)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        b64 = self._save_and_encode(fig, "country_distribution")
        self._chart_base64["country"] = b64
        return b64

    def chart_rating_distribution(self) -> str:
        """
        生成评分分布直方图。

        Returns:
            图表的 base64 编码字符串
        """
        ratings = self.df["豆瓣评分"].dropna()

        fig, ax = plt.subplots(figsize=(10, 5))
        n, bins, patches = ax.hist(
            ratings, bins=20, range=(8.0, 10.0),
            color="#4C72B0", edgecolor="white", alpha=0.85,
        )

        # 用渐变色上色
        cm = plt.cm.RdYlGn
        for i, (patch, val) in enumerate(zip(patches, n)):
            patch.set_facecolor(cm(i / len(patches)))

        ax.set_title("豆瓣 Top250 评分分布", fontsize=14, fontweight="bold", pad=15)
        ax.set_xlabel("豆瓣评分", fontsize=12)
        ax.set_ylabel("电影数量", fontsize=12)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        b64 = self._save_and_encode(fig, "rating_distribution")
        self._chart_base64["rating"] = b64
        return b64

    def chart_director_ranking(self) -> str:
        """
        生成导演作品数量排行 Top10。

        Returns:
            图表的 base64 编码字符串
        """
        directors = self.df["导演"].dropna()
        directors = directors[directors != ""]
        counter = Counter(directors)
        top10 = counter.most_common(10)
        labels, values = zip(*top10) if top10 else ([], [])

        fig, ax = plt.subplots(figsize=(10, 6))
        colors = plt.cm.Paired([i / len(labels) for i in range(len(labels))])
        bars = ax.barh(range(len(labels)), values, color=colors, edgecolor="white")
        ax.set_yticks(range(len(labels)))
        ax.set_yticklabels(labels, fontsize=11)
        ax.invert_yaxis()

        for bar, val in zip(bars, values):
            ax.text(bar.get_width() + 0.05, bar.get_y() + bar.get_height() / 2,
                    str(val), va="center", fontsize=10, fontweight="bold")

        ax.set_title("豆瓣 Top250 导演作品数量排行 Top10", fontsize=14, fontweight="bold", pad=15)
        ax.set_xlabel("作品数量", fontsize=12)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        b64 = self._save_and_encode(fig, "director_ranking")
        self._chart_base64["director"] = b64
        return b64

    # --------------------------------------------------------
    # 生成全部图表
    # --------------------------------------------------------

    def generate_all_charts(self) -> None:
        """按顺序生成全部四张图表。"""
        logger.info("开始生成统计图表...")
        self.chart_year_distribution()
        self.chart_country_distribution()
        self.chart_rating_distribution()
        self.chart_director_ranking()
        logger.info("所有图表生成完成")

    # --------------------------------------------------------
    # HTML 报告
    # --------------------------------------------------------

    def generate_html_report(self, filename: str = "report.html") -> str:
        """
        使用 Jinja2 渲染 HTML 报告。

        报告包含基本统计信息和四张内联图表。

        Args:
            filename: 输出文件名

        Returns:
            报告文件完整路径
        """
        # 确保图表已生成
        if not self._chart_base64:
            self.generate_all_charts()

        # 基本统计数据
        stats = {
            "total": len(self.df),
            "avg_rating": f"{self.df['豆瓣评分'].mean():.2f}" if not self.df["豆瓣评分"].isna().all() else "N/A",
            "max_rating": f"{self.df['豆瓣评分'].max():.1f}" if not self.df["豆瓣评分"].isna().all() else "N/A",
            "min_rating": f"{self.df['豆瓣评分'].min():.1f}" if not self.df["豆瓣评分"].isna().all() else "N/A",
            "total_reviews": f"{self.df['评价人数'].sum():,}" if not self.df["评价人数"].isna().all() else "N/A",
            "year_range": (
                f"{self.df['上映年份'].min()} ~ {self.df['上映年份'].max()}"
                if not self.df["上映年份"].isna().all()
                else "N/A"
            ),
        }

        # 评分最高的 10 部电影
        top10 = self.df.nlargest(10, "豆瓣评分")[
            ["排名", "中文名", "导演", "上映年份", "豆瓣评分", "评价人数"]
        ].to_dict("records")

        html = _HTML_TEMPLATE.render(
            stats=stats,
            top10=top10,
            charts=self._chart_base64,
        )

        path = os.path.join(self.output_dir, filename)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)

        logger.info(f"HTML 报告已生成: {path}")
        return path


# ============================================================
# HTML 报告模板（Jinja2）
# ============================================================

_HTML_TEMPLATE = Template('''\
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>豆瓣电影 Top250 数据分析报告</title>
  <style>
    :root {
      --primary: #1a73e8;
      --bg: #f5f7fa;
      --card-bg: #ffffff;
      --text: #333;
      --text-light: #666;
      --border: #e0e0e0;
      --shadow: 0 2px 12px rgba(0,0,0,.08);
    }
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
      background: var(--bg); color: var(--text); line-height: 1.6;
    }
    .container { max-width: 1100px; margin: 0 auto; padding: 30px 20px; }
    h1 {
      text-align: center; font-size: 2em; color: var(--primary);
      margin-bottom: 8px; font-weight: 700;
    }
    .subtitle { text-align: center; color: var(--text-light); margin-bottom: 40px; font-size: .95em; }

    /* 统计卡片 */
    .stats-grid {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 16px; margin-bottom: 40px;
    }
    .stat-card {
      background: var(--card-bg); border-radius: 12px;
      padding: 20px; text-align: center; box-shadow: var(--shadow);
      transition: transform .2s;
    }
    .stat-card:hover { transform: translateY(-3px); }
    .stat-card .value { font-size: 1.8em; font-weight: 700; color: var(--primary); }
    .stat-card .label { font-size: .85em; color: var(--text-light); margin-top: 4px; }

    /* 图表 */
    .chart-section {
      background: var(--card-bg); border-radius: 12px;
      padding: 24px; margin-bottom: 24px; box-shadow: var(--shadow);
    }
    .chart-section h2 { font-size: 1.2em; margin-bottom: 16px; color: var(--text); }
    .chart-section img { width: 100%; height: auto; border-radius: 8px; }

    /* 表格 */
    .table-section { background: var(--card-bg); border-radius: 12px; padding: 24px; box-shadow: var(--shadow); margin-bottom: 24px; }
    .table-section h2 { font-size: 1.2em; margin-bottom: 16px; }
    table { width: 100%; border-collapse: collapse; }
    th { background: var(--primary); color: #fff; padding: 10px 12px; text-align: left; font-size: .9em; }
    th:first-child { border-radius: 8px 0 0 0; }
    th:last-child { border-radius: 0 8px 0 0; }
    td { padding: 10px 12px; border-bottom: 1px solid var(--border); font-size: .9em; }
    tr:hover td { background: #f0f5ff; }

    footer { text-align: center; color: var(--text-light); font-size: .8em; padding: 20px 0; }
  </style>
</head>
<body>
<div class="container">
  <h1>🎬 豆瓣电影 Top250 数据分析报告</h1>
  <p class="subtitle">基于豆瓣电影 Top250 榜单数据的统计分析</p>

  <!-- 汇总统计 -->
  <div class="stats-grid">
    <div class="stat-card">
      <div class="value">{{ stats.total }}</div>
      <div class="label">电影总数</div>
    </div>
    <div class="stat-card">
      <div class="value">{{ stats.avg_rating }}</div>
      <div class="label">平均评分</div>
    </div>
    <div class="stat-card">
      <div class="value">{{ stats.max_rating }}</div>
      <div class="label">最高评分</div>
    </div>
    <div class="stat-card">
      <div class="value">{{ stats.min_rating }}</div>
      <div class="label">最低评分</div>
    </div>
    <div class="stat-card">
      <div class="value">{{ stats.total_reviews }}</div>
      <div class="label">总评价人数</div>
    </div>
    <div class="stat-card">
      <div class="value" style="font-size:1.1em">{{ stats.year_range }}</div>
      <div class="label">年份跨度</div>
    </div>
  </div>

  <!-- 图表 -->
  {% if charts.get("year") %}
  <div class="chart-section">
    <h2>📅 各年代电影数量分布</h2>
    <img src="data:image/png;base64,{{ charts.year }}" alt="年代分布">
  </div>
  {% endif %}

  {% if charts.get("country") %}
  <div class="chart-section">
    <h2>🌏 各国家/地区电影数量</h2>
    <img src="data:image/png;base64,{{ charts.country }}" alt="国家分布">
  </div>
  {% endif %}

  {% if charts.get("rating") %}
  <div class="chart-section">
    <h2>⭐ 评分分布直方图</h2>
    <img src="data:image/png;base64,{{ charts.rating }}" alt="评分分布">
  </div>
  {% endif %}

  {% if charts.get("director") %}
  <div class="chart-section">
    <h2>🎬 导演作品数量排行 Top10</h2>
    <img src="data:image/png;base64,{{ charts.director }}" alt="导演排行">
  </div>
  {% endif %}

  <!-- 评分最高 Top10 -->
  <div class="table-section">
    <h2>🏆 评分最高的 10 部电影</h2>
    <table>
      <thead>
        <tr><th>排名</th><th>电影名称</th><th>导演</th><th>年份</th><th>评分</th><th>评价人数</th></tr>
      </thead>
      <tbody>
        {% for m in top10 %}
        <tr>
          <td>{{ m["排名"] }}</td>
          <td>{{ m["中文名"] }}</td>
          <td>{{ m["导演"] }}</td>
          <td>{{ m["上映年份"] }}</td>
          <td>{{ m["豆瓣评分"] }}</td>
          <td>{{ m["评价人数"] }}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>

  <footer>
    报告由 DoubanSpider 自动生成 &copy; 2024
  </footer>
</div>
</body>
</html>
''')
