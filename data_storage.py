"""
数据存储模块

负责将爬取到的电影数据保存为 CSV、JSON、TXT 等格式，
并使用 pandas 对数据进行清洗。
"""

import json
import logging
import os
from typing import Any, Dict, List

import pandas as pd

logger = logging.getLogger("douban_spider")


class DataStorage:
    """
    数据存储类

    支持多种格式的数据导出和基本的数据清洗。
    """

    def __init__(self, output_dir: str = "output"):
        """
        初始化存储模块。

        Args:
            output_dir: 输出目录路径
        """
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    # --------------------------------------------------------
    # 数据清洗
    # --------------------------------------------------------

    def clean_data(self, data: List[Dict[str, Any]]) -> pd.DataFrame:
        """
        使用 pandas 对原始数据进行清洗。

        清洗步骤：
        1. 转为 DataFrame
        2. 去除完全重复的行
        3. 填充缺失值
        4. 转换数值类型（评分、评价人数）
        5. 按排名排序

        Args:
            data: 原始电影数据列表

        Returns:
            清洗后的 DataFrame
        """
        df = pd.DataFrame(data)

        logger.info(f"数据清洗: 原始记录 {len(df)} 条")

        # 去重（基于电影排名）
        before = len(df)
        df.drop_duplicates(subset=["排名"], keep="first", inplace=True)
        if len(df) < before:
            logger.info(f"  去除重复 {before - len(df)} 条")

        # 填充缺失值
        text_cols = [
            "中文名", "外文名", "导演", "主演",
            "制片国家/地区", "电影类型", "一句话简介", "海报链接",
        ]
        for col in text_cols:
            if col in df.columns:
                df[col] = df[col].fillna("").astype(str).str.strip()

        # 数值类型转换
        if "豆瓣评分" in df.columns:
            df["豆瓣评分"] = pd.to_numeric(df["豆瓣评分"], errors="coerce")
        if "评价人数" in df.columns:
            df["评价人数"] = pd.to_numeric(df["评价人数"], errors="coerce").astype("Int64")
        if "上映年份" in df.columns:
            df["上映年份"] = df["上映年份"].astype(str).str.strip()

        # 按排名排序
        df.sort_values("排名", inplace=True)
        df.reset_index(drop=True, inplace=True)

        logger.info(f"数据清洗完成: {len(df)} 条有效记录")
        return df

    # --------------------------------------------------------
    # 数据导出
    # --------------------------------------------------------

    def save_csv(self, df: pd.DataFrame, filename: str = "douban_top250.csv") -> str:
        """
        保存为 CSV 文件。

        Args:
            df: 清洗后的 DataFrame
            filename: 输出文件名

        Returns:
            文件完整路径
        """
        path = os.path.join(self.output_dir, filename)
        df.to_csv(path, index=False, encoding="utf-8-sig")
        logger.info(f"CSV 已保存: {path}")
        return path

    def save_json(self, df: pd.DataFrame, filename: str = "douban_top250.json") -> str:
        """
        保存为 JSON 文件（中文不转义）。

        Args:
            df: 清洗后的 DataFrame
            filename: 输出文件名

        Returns:
            文件完整路径
        """
        path = os.path.join(self.output_dir, filename)
        # 将 DataFrame 转为字典列表后用 json 模块写入，以控制格式
        records = df.to_dict(orient="records")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2, default=str)
        logger.info(f"JSON 已保存: {path}")
        return path

    def save_image_links(
        self, df: pd.DataFrame, filename: str = "image_links.txt"
    ) -> str:
        """
        将海报图片链接保存为文本文件，每行一条。

        Args:
            df: 清洗后的 DataFrame
            filename: 输出文件名

        Returns:
            文件完整路径
        """
        path = os.path.join(self.output_dir, filename)
        links = df["海报链接"].dropna().tolist()
        with open(path, "w", encoding="utf-8") as f:
            for link in links:
                link = str(link).strip()
                if link:
                    f.write(link + "\n")
        logger.info(f"图片链接已保存: {path} ({len(links)} 条)")
        return path

    def save_all(self, data: List[Dict[str, Any]]) -> pd.DataFrame:
        """
        执行完整的存储流程：清洗 → CSV → JSON → TXT。

        Args:
            data: 原始电影数据列表

        Returns:
            清洗后的 DataFrame（供后续分析使用）
        """
        df = self.clean_data(data)
        self.save_csv(df)
        self.save_json(df)
        self.save_image_links(df)
        return df
