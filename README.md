# 🎬 豆瓣电影 Top250 爬虫

使用 Python 爬取豆瓣电影 Top250 的详细信息，并生成数据分析报告。

## 功能特性

- ✅ 爬取电影排名、名称、导演、主演、年份、国家、类型、评分、评价人数、简介、海报链接
- ✅ 随机 User-Agent + 随机延时，模拟正常浏览器访问
- ✅ 断点续爬：中途中断后可继续
- ✅ 数据导出为 CSV / JSON / TXT
- ✅ pandas 数据清洗
- ✅ matplotlib 统计图表（年代分布、国家分布、评分直方图、导演排行）
- ✅ 自动生成精美 HTML 数据分析报告

## 安装依赖

```bash
pip install -r requirements.txt
```

依赖库列表：

| 库 | 用途 |
|---|---|
| `requests` | HTTP 请求 |
| `beautifulsoup4` + `lxml` | HTML 解析 |
| `pandas` | 数据清洗 |
| `matplotlib` | 图表绘制 |
| `jinja2` | HTML 报告模板 |

## 使用方法

```bash
# 完整爬取 250 部电影
python main.py

# 测试模式（仅爬取第 1 页，25 部电影）
python main.py --test

# 断点续爬（中断后继续上次进度）
python main.py --resume

# 仅生成分析报告（需已有 JSON 数据）
python main.py --analysis-only

# 指定输出目录
python main.py --output-dir my_output
```

## 输出文件

运行完成后，`output/` 目录下将包含：

```
output/
├── douban_top250.csv       # CSV 格式数据
├── douban_top250.json      # JSON 格式数据
├── image_links.txt         # 海报图片链接（每行一条）
├── report.html             # HTML 数据分析报告
├── spider.log              # 运行日志
├── checkpoint.json         # 断点续爬进度文件
└── charts/                 # 统计图表
    ├── year_distribution.png
    ├── country_distribution.png
    ├── rating_distribution.png
    └── director_ranking.png
```

## 项目结构

```
├── main.py             # 主入口
├── douban_spider.py    # 核心爬虫类
├── data_storage.py     # 数据存储模块
├── data_analysis.py    # 数据分析与报告
├── requirements.txt    # 依赖列表
└── README.md           # 使用说明
```

## 反爬策略说明

豆瓣网站有一定的反爬措施，本爬虫采用以下策略应对：

1. **随机 User-Agent**：每次请求随机选择不同的浏览器 UA，避免被识别为爬虫
2. **随机延时**：每次请求前等候 1-3 秒，模拟人类浏览节奏
3. **Session 会话**：使用 `requests.Session` 自动管理 Cookie
4. **请求头模拟**：携带 Referer、Accept-Language 等头信息
5. **反爬检测与重试**：遇到 HTTP 403/418 时自动增大延时并重试（最多 3 次）
6. **断点续爬**：即使因反爬被中断，下次也可从已完成的页继续

### 如果仍遭遇反爬

- 降低爬取频率：修改 `douban_spider.py` 中 `_get_page` 方法的 `random.uniform(1.0, 3.0)` 参数
- 使用代理 IP：在 `session.get()` 中添加 `proxies` 参数
- 添加 Cookie：在浏览器中登录豆瓣后导出 Cookie，添加到请求头中

## 许可证

MIT License
