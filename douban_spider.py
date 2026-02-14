"""
豆瓣电影 Top250 爬虫核心模块

使用 requests + BeautifulSoup 爬取豆瓣电影 Top250 的详细信息，
包含反爬策略、断点续爬、异常处理等功能。
"""

import json
import logging
import os
import random
import re
import time
from typing import Any, Dict, List, Optional

import requests
from bs4 import BeautifulSoup

# ============================================================
# 常量定义
# ============================================================

BASE_URL = "https://movie.douban.com/top250"
CHECKPOINT_FILE = "output/checkpoint.json"

# 多个 User-Agent 随机切换，降低被识别为爬虫的风险
USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) "
    "Gecko/20100101 Firefox/121.0",
]


def _setup_logger() -> logging.Logger:
    """配置并返回 logger，同时输出到控制台和日志文件。"""
    logger = logging.getLogger("douban_spider")
    if logger.handlers:
        return logger  # 避免重复添加 handler

    logger.setLevel(logging.DEBUG)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 控制台 handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 文件 handler
    os.makedirs("output", exist_ok=True)
    file_handler = logging.FileHandler("output/spider.log", encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


class DoubanSpider:
    """
    豆瓣电影 Top250 爬虫

    功能：
    - 自动遍历 10 页数据（每页 25 部电影）
    - 随机 User-Agent + 随机延时，模拟正常浏览器行为
    - 断点续爬：中途中断后可从上次进度继续
    - 完善的异常处理和日志记录
    """

    def __init__(self, resume: bool = False, test_mode: bool = False):
        """
        初始化爬虫。

        Args:
            resume: 是否从断点继续爬取
            test_mode: 测试模式，仅爬取第一页
        """
        self.logger = _setup_logger()
        self.session = requests.Session()
        self.movies: List[Dict[str, Any]] = []
        self.resume = resume
        self.test_mode = test_mode
        self.completed_pages: List[int] = []  # 已完成的页码偏移量

        # 如果需要断点续爬，则加载上次进度
        if self.resume:
            self._load_checkpoint()

    # --------------------------------------------------------
    # 网络请求
    # --------------------------------------------------------

    def _build_headers(self) -> Dict[str, str]:
        """构建随机请求头，模拟真实浏览器访问。"""
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;"
                "q=0.9,image/avif,image/webp,*/*;q=0.8"
            ),
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Referer": "https://movie.douban.com/",
            "Cache-Control": "max-age=0",
        }

    def _get_page(self, url: str, max_retries: int = 3) -> Optional[str]:
        """
        发送 GET 请求获取页面 HTML。

        包含重试机制和反爬应对策略：
        - 每次请求前随机延时 1-3 秒
        - 遇到 403/418 等反爬状态码时，增大延时并重试
        - 最多重试 max_retries 次

        Args:
            url: 目标 URL
            max_retries: 最大重试次数

        Returns:
            页面 HTML 文本，失败返回 None
        """
        for attempt in range(1, max_retries + 1):
            try:
                # 随机延时，避免请求过于频繁
                delay = random.uniform(1.0, 3.0)
                self.logger.debug(f"延时 {delay:.1f}s 后请求: {url}")
                time.sleep(delay)

                headers = self._build_headers()
                response = self.session.get(url, headers=headers, timeout=15)

                # ---------- 反爬检测 ----------
                if response.status_code in (403, 418):
                    wait = 5 * attempt + random.uniform(1, 3)
                    self.logger.warning(
                        f"检测到反爬 (HTTP {response.status_code})，"
                        f"等待 {wait:.0f}s 后重试 ({attempt}/{max_retries})"
                    )
                    time.sleep(wait)
                    continue

                response.raise_for_status()
                response.encoding = "utf-8"
                self.logger.info(f"成功获取页面: {url}")
                return response.text

            except requests.exceptions.Timeout:
                self.logger.warning(
                    f"请求超时 ({attempt}/{max_retries}): {url}"
                )
            except requests.exceptions.ConnectionError:
                self.logger.warning(
                    f"连接错误 ({attempt}/{max_retries}): {url}"
                )
            except requests.exceptions.HTTPError as e:
                self.logger.error(f"HTTP 错误: {e}")
                break  # 其他 HTTP 错误不再重试
            except requests.exceptions.RequestException as e:
                self.logger.error(f"请求异常: {e}")
                break

        self.logger.error(f"页面获取失败，已达最大重试次数: {url}")
        return None

    # --------------------------------------------------------
    # 页面解析
    # --------------------------------------------------------

    def _parse_movie(
        self, item: BeautifulSoup, rank: int
    ) -> Optional[Dict[str, Any]]:
        """
        解析单部电影的所有信息。

        Args:
            item: 电影条目的 BeautifulSoup 节点
            rank: 电影排名（从 1 开始）

        Returns:
            包含电影信息的字典，解析失败返回 None
        """
        try:
            movie: Dict[str, Any] = {"排名": rank}

            # ---------- 电影名称 ----------
            title_span = item.select("span.title")
            # 第一个 span.title 是中文名，第二个（如果有）是外文名
            movie["中文名"] = title_span[0].get_text(strip=True) if title_span else ""
            movie["外文名"] = (
                title_span[1].get_text(strip=True).lstrip("\xa0/\xa0")
                if len(title_span) > 1
                else ""
            )

            # ---------- 详情文本（导演 / 主演 / 年份 / 国家 / 类型） ----------
            bd_div = item.select_one("div.bd")
            detail_p = bd_div.select_one("p") if bd_div else None
            detail_text = detail_p.get_text("\n", strip=True) if detail_p else ""

            # 解析导演和主演
            movie["导演"] = ""
            movie["主演"] = ""
            director_match = re.search(r"导演:\s*(.+?)(?:\s{3}|$)", detail_text)
            if director_match:
                movie["导演"] = director_match.group(1).strip().split("/")[0].strip()

            actor_match = re.search(r"主演:\s*(.+)", detail_text.split("\n")[0])
            if actor_match:
                actors = actor_match.group(1).strip().split("/")
                # 最多保留 3 个主演
                movie["主演"] = " / ".join(
                    a.strip() for a in actors[:3]
                )

            # 解析年份、国家、类型（通常在第二行）
            lines = detail_text.split("\n")
            info_line = lines[1] if len(lines) > 1 else ""
            info_parts = [p.strip() for p in info_line.split("/")]

            movie["上映年份"] = ""
            movie["制片国家/地区"] = ""
            movie["电影类型"] = ""

            if len(info_parts) >= 1:
                year_match = re.search(r"(\d{4})", info_parts[0])
                movie["上映年份"] = year_match.group(1) if year_match else info_parts[0]
            if len(info_parts) >= 2:
                movie["制片国家/地区"] = info_parts[1].strip()
            if len(info_parts) >= 3:
                movie["电影类型"] = info_parts[2].strip()

            # ---------- 评分 ----------
            rating_span = item.select_one("span.rating_num")
            movie["豆瓣评分"] = (
                rating_span.get_text(strip=True) if rating_span else ""
            )

            # ---------- 评价人数 ----------
            rating_people = item.select_one("div.star span:last-child")
            if rating_people:
                people_text = rating_people.get_text(strip=True)
                people_match = re.search(r"(\d+)", people_text)
                movie["评价人数"] = people_match.group(1) if people_match else ""
            else:
                movie["评价人数"] = ""

            # ---------- 一句话简介 ----------
            quote_span = item.select_one("span.inq")
            movie["一句话简介"] = (
                quote_span.get_text(strip=True) if quote_span else ""
            )

            # ---------- 海报图片链接 ----------
            poster_img = item.select_one("div.pic img")
            movie["海报链接"] = poster_img.get("src", "") if poster_img else ""

            self.logger.debug(f"  #{rank} {movie['中文名']} 解析成功")
            return movie

        except Exception as e:
            self.logger.error(f"解析电影 #{rank} 时出错: {e}", exc_info=True)
            return None

    # --------------------------------------------------------
    # 断点续爬
    # --------------------------------------------------------

    def _save_checkpoint(self) -> None:
        """保存当前爬取进度到 JSON 文件。"""
        os.makedirs("output", exist_ok=True)
        checkpoint = {
            "completed_pages": self.completed_pages,
            "movies": self.movies,
        }
        with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
            json.dump(checkpoint, f, ensure_ascii=False, indent=2)
        self.logger.debug(f"断点已保存: 已完成 {len(self.completed_pages)} 页")

    def _load_checkpoint(self) -> None:
        """从 JSON 文件加载上次的爬取进度。"""
        if not os.path.exists(CHECKPOINT_FILE):
            self.logger.info("未找到断点文件，将从头开始爬取")
            return

        try:
            with open(CHECKPOINT_FILE, "r", encoding="utf-8") as f:
                checkpoint = json.load(f)
            self.completed_pages = checkpoint.get("completed_pages", [])
            self.movies = checkpoint.get("movies", [])
            self.logger.info(
                f"已加载断点: {len(self.completed_pages)} 页已完成，"
                f"共 {len(self.movies)} 部电影"
            )
        except (json.JSONDecodeError, KeyError) as e:
            self.logger.warning(f"断点文件损坏，将从头开始: {e}")
            self.completed_pages = []
            self.movies = []

    # --------------------------------------------------------
    # 主流程
    # --------------------------------------------------------

    def crawl(self) -> List[Dict[str, Any]]:
        """
        执行爬取流程，遍历所有分页。

        Returns:
            包含所有电影信息的列表
        """
        # 计算需要爬取的页码偏移量（每页 25 部，共 10 页）
        page_offsets = list(range(0, 250, 25))
        if self.test_mode:
            page_offsets = [0]  # 测试模式只爬第一页
            self.logger.info(">>> 测试模式：仅爬取第 1 页 <<<")

        total_pages = len(page_offsets)
        self.logger.info(f"开始爬取豆瓣电影 Top250，共 {total_pages} 页")

        for page_idx, offset in enumerate(page_offsets, start=1):
            # 断点续爬：跳过已完成的页
            if offset in self.completed_pages:
                self.logger.info(
                    f"[{page_idx}/{total_pages}] 页面 start={offset} 已完成，跳过"
                )
                continue

            url = f"{BASE_URL}?start={offset}&filter="
            self.logger.info(
                f"[{page_idx}/{total_pages}] 正在爬取: {url}"
            )

            html = self._get_page(url)
            if html is None:
                self.logger.error(f"第 {page_idx} 页获取失败，跳过")
                continue

            # 解析页面
            soup = BeautifulSoup(html, "lxml")
            items = soup.select("ol.grid_view > li")
            if not items:
                self.logger.warning(f"第 {page_idx} 页未找到电影条目")
                continue

            self.logger.info(f"第 {page_idx} 页找到 {len(items)} 部电影")

            for idx, item in enumerate(items):
                rank = offset + idx + 1
                movie = self._parse_movie(item, rank)
                if movie:
                    self.movies.append(movie)

            # 记录已完成页码并保存断点
            self.completed_pages.append(offset)
            self._save_checkpoint()

        self.logger.info(
            f"爬取完成！共获取 {len(self.movies)} 部电影信息"
        )
        return self.movies
