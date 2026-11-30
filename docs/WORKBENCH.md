# 绝味集团品牌情报工作台

## 1. 日常入口

工作台首页（GitHub Pages 发布后）：

`https://afk-cn.github.io/TrendRadar/`

- `/reports/latest.html`：最新完整报告
- `/reports/brand.html`：品牌传播分类
- `/reports/competitors.html`：竞品动态分类
- `/reports/industry.html`：行业研究分类
- `/reports/history/index.html`：最近 90 天历史报告
- `/editor/`：TrendRadar 可视化配置中心
- GitHub Actions：手动触发采集、查看执行日志

## 2. 运行频率

`.github/workflows/crawler.yml` 已配置：

- 每天 09:07（北京时间 / 新加坡时间）
- 每天 16:07（北京时间 / 新加坡时间）
- `workflow_dispatch`：保留手动触发

GitHub Actions 使用 UTC，当前两次定时分别为 01:07 UTC 和 08:07 UTC。实际启动可能延迟，不能视为准点任务。

## 3. 当前监测范围

关键词分组位于 `config/frequency_words.txt`，包括：

- 绝味集团及旗下品牌：绝味、绝小鲜、廖记棒棒鸡、盛香亭、邻家奈奈、精武
- 卤味和休闲食品竞品：周黑鸭、煌上煌、紫燕百味鸡、久久丫、量贩零食及相关品牌
- 行业研究：食品安全、监管政策、鲜食冷链、供应链、消费趋势、食品零售、本地生活和品牌营销

当前配置启用 11 个热榜平台和 2 个中国连锁经营协会 RSS 订阅源。

## 4. 需要补齐的 API 能力

当前仓库的定向联网搜索和 AI 分析均为关闭状态，不能把它们当作已启用功能。

### 开启定向联网搜索

1. 在 GitHub 仓库 Settings → Secrets and variables → Actions → New repository secret 添加：
   - Name：`WEB_SEARCH_API_KEY`
   - Secret：DeepSeek API Key
2. 在 `config/config.yaml` 中将 `web_search.enabled` 改为 `true`。
3. 保留 `config/search_queries.txt` 中的集团品牌、竞品、食品安全、消费趋势和冷链搜索主题。

### 开启 AI 研判（可选）

1. 添加 `AI_API_KEY` Secret。
2. 在 `config/config.yaml` 中将 `ai_analysis.enabled` 改为 `true`。
3. AI 提示词已增加绝味业务口径，要求围绕品牌传播、竞品动态、食品行业研究输出判断，并区分已证实信息和待核实信息。

API 服务商可能产生费用；未配置密钥时不要打开对应功能。

## 5. 发布网页工作台

当前仓库为公开仓库，GitHub Pages 发布后，网页报告对任何能访问链接的人公开。不要把内部经营数据、未公开策略或个人信息放入公开报告。

如确认可以公开发布：

1. 仓库 Settings → Pages。
2. Build and deployment → Source 选择 **GitHub Actions**。
3. Settings → Secrets and variables → Actions → Variables → New repository variable。
4. Name 填 `PUBLISH_PUBLIC_REPORTS`，Value 填 `true`。
5. 下一次成功运行 Get Hot News 后，工作台会自动部署。

未设置该变量时，工作流只构建工作台文件，不会发布到 GitHub Pages。

如需仅限公司内部访问，应改用带访问控制的托管方式（例如 Cloudflare Access），不能把公开 GitHub Pages 当作内网系统。

## 6. 历史数据说明

工作流会尝试通过 GitHub Actions Cache 恢复 `output/`，并将最近 90 天可用的 HTML 快照放入工作台归档。Actions Cache 不是永久数据库，缓存可能被平台清理。

如果需要稳定保存长期历史、跨运行保留完整排名轨迹，建议配置 S3 兼容存储（例如 Cloudflare R2），并在仓库 Secrets 中配置：

- `S3_BUCKET_NAME`
- `S3_ACCESS_KEY_ID`
- `S3_SECRET_ACCESS_KEY`
- `S3_ENDPOINT_URL`
- `S3_REGION`（服务商需要时）

## 7. GitHub Actions 的签到要求

上游项目说明 GitHub Actions 需要每 7 天手动运行一次 `Check In` 工作流以维持活跃。该工作流会清理 Actions 运行记录；这不等同于删除已发布的 HTML 报告归档。

## 8. 故障判断

- `Queued` 且没有 Jobs：任务尚未分配到 Runner，采集代码还没有开始执行。
- `In progress`：Runner 已开始执行，可查看具体步骤日志。
- `Failure`：进入失败 Job 查看错误步骤；优先排查依赖安装、采集源、API Key、推送渠道和报告构建。
- 报告生成成功但页面没有更新：检查 `PUBLISH_PUBLIC_REPORTS`、Settings → Pages 的 Source，以及 `Deploy Juewei Intelligence Workbench` Job。

工作台不会伪造采集结果；未成功运行时只会显示尚无新报告或沿用上次可用报告。
