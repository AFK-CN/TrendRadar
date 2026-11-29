# 绝味集团品牌情报监控部署说明

## 当前监控范围

- 集团与旗下品牌：绝味食品、绝味鸭脖、绝味新鲜零食、绝小鲜、廖记棒棒鸡、盛香亭、邻家奈奈、精武
- 卤味与熟食竞品：周黑鸭、煌上煌、紫燕百味鸡、久久丫、留夫鸭等
- 量贩零食与休闲食品：鸣鸣很忙、赵一鸣零食、好想来、万辰集团，以及三只松鼠、良品铺子、盐津铺子、卫龙、王小卤等
- 食品产业：食品安全、监管政策、鲜食、冷链、供应链、预制菜、食品零售、消费趋势
- 品牌营销：品牌传播、事件营销、社交媒体、品牌联名、达人营销、小红书与抖音营销

## 自动运行

- GitHub Actions 每 2 小时运行一次。
- GitHub Actions cron 使用 UTC；TrendRadar 报告时区设为 Asia/Shanghai。
- 原仓库 7 天试用到期检查已移除。
- SQLite 历史数据保存在 Actions Cache 的 `output/` 目录中，并在每次运行时恢复、更新。
- 每次成功运行会上传 HTML 报告 Artifact，保留 14 天。

注意：Actions Cache 适合轻量持续运行，但不是长期归档或备份服务。若数据库持续增长或需要可靠长期保存，建议后续改用 Cloudflare R2、阿里云 OSS 等 S3 兼容存储。

## 需要在 GitHub Secrets 中配置的内容

进入仓库 **Settings → Secrets and variables → Actions → New repository secret**。

### 通知推送（二选一即可）

- `FEISHU_WEBHOOK_URL`：飞书群机器人 Webhook
- `WEWORK_WEBHOOK_URL`：企业微信群机器人 Webhook

也可按需配置钉钉、Telegram、邮件、ntfy、Bark 或 Slack。不要把 Webhook、Token 或密码直接写入公开仓库的配置文件。

### 定向联网搜索（可选）

- `WEB_SEARCH_API_KEY`：DeepSeek API Key

配置后，还需要将 `config/config.yaml` 中 `web_search.enabled` 改为 `true`。搜索主题已经写入 `config/search_queries.txt`。

### AI 分析（可选）

- `AI_API_KEY`：所选模型服务商的 API Key
- `AI_MODEL`：可选，覆盖默认模型
- `AI_API_BASE`：仅在使用兼容接口或自定义服务商时填写

当前为了避免未配置密钥导致任务失败，AI 分析和 AI 翻译默认关闭。确认 API Key 可用后，再按需开启 `config/config.yaml` 中的 `ai_analysis.enabled` 与 `ai_translation.enabled`。

## 首次启用步骤

1. 将本分支的 Pull Request 合并到 `master`。
2. 打开仓库 **Actions**，确认允许 Actions 运行。
3. 配置至少一个通知渠道的 Secret。
4. 在 Actions 中手动运行一次 **Get Hot News**，检查采集结果与推送。
5. 成功运行后，进入该次运行页面的 **Artifacts** 下载 `juewei-brand-intelligence-report`。

## 后续维护

- 关键词：编辑 `config/frequency_words.txt`
- 定向搜索问题：编辑 `config/search_queries.txt`
- AI 分类偏好：编辑 `config/ai_interests.txt`
- 数据源、推送与调度：编辑 `config/config.yaml`
- 采集频率：编辑 `.github/workflows/crawler.yml` 中的 cron 表达式

## 数据源说明

热榜数据沿用 TrendRadar 原有 NewsNow 平台源。RSS 初始接入中国连锁经营协会的行业动态及政策/报告/标准栏目，通过 RSSHub 公共实例转换为 RSS。该 RSS 转换服务属于第三方依赖，若不可用，可停用对应 feed 或改用自建 RSSHub 实例。
