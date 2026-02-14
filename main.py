"""
豆瓣电影 Top250 爬虫 — 主入口

用法：
    python main.py              # 完整爬取 250 部电影
    python main.py --test       # 测试模式，仅爬取第 1 页（25 部）
    python main.py --resume     # 从上次断点继续爬取
    python main.py --analysis-only  # 跳过爬取，仅对已有数据生成分析报告
"""

import argparse
import logging
import os
import sys

from douban_spider import DoubanSpider
from data_storage import DataStorage
from data_analysis import DataAnalysis


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""
    parser = argparse.ArgumentParser(
        description="豆瓣电影 Top250 爬虫",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--test", action="store_true",
        help="测试模式：仅爬取第 1 页（25 部电影）",
    )
    parser.add_argument(
        "--resume", action="store_true",
        help="从上次的断点继续爬取",
    )
    parser.add_argument(
        "--analysis-only", action="store_true",
        help="跳过爬取步骤，直接使用已有 JSON 数据生成分析报告",
    )
    parser.add_argument(
        "--output-dir", type=str, default="output",
        help="输出目录（默认: output）",
    )
    return parser.parse_args()


def main() -> None:
    """主流程：爬取 → 存储 → 分析。"""
    args = parse_args()
    output_dir = args.output_dir

    # 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)

    # ========== 步骤 1：爬取数据 ==========
    if args.analysis_only:
        # 直接加载已有的 JSON 数据
        import json
        json_path = os.path.join(output_dir, "douban_top250.json")
        if not os.path.exists(json_path):
            print(f"错误: 未找到数据文件 {json_path}，请先运行爬虫")
            sys.exit(1)
        with open(json_path, "r", encoding="utf-8") as f:
            movies = json.load(f)
        print(f"已加载 {len(movies)} 部电影数据")
    else:
        print("=" * 60)
        print("  豆瓣电影 Top250 爬虫")
        print("=" * 60)
        spider = DoubanSpider(resume=args.resume, test_mode=args.test)
        movies = spider.crawl()

        if not movies:
            print("未能获取任何电影数据，请检查网络连接或日志文件")
            sys.exit(1)

    # ========== 步骤 2：数据存储 ==========
    print("\n--- 正在保存数据 ---")
    storage = DataStorage(output_dir=output_dir)
    df = storage.save_all(movies)
    print(f"数据已保存到 {output_dir}/ 目录")

    # ========== 步骤 3：数据分析 ==========
    print("\n--- 正在生成分析报告 ---")
    analysis = DataAnalysis(df, output_dir=output_dir)
    analysis.generate_all_charts()
    report_path = analysis.generate_html_report()

    # ========== 完成 ==========
    print("\n" + "=" * 60)
    print("  ✅ 全部任务完成！")
    print("=" * 60)
    print(f"\n输出文件：")
    print(f"  📊 CSV 文件:    {output_dir}/douban_top250.csv")
    print(f"  📋 JSON 文件:   {output_dir}/douban_top250.json")
    print(f"  🖼️  图片链接:    {output_dir}/image_links.txt")
    print(f"  📈 分析报告:    {report_path}")
    print(f"  📉 统计图表:    {output_dir}/charts/")
    print(f"  📝 运行日志:    {output_dir}/spider.log")
    print()


if __name__ == "__main__":
    main()
