# 苏州职聘雷达（PWA）

独立部署在现有 GitHub Pages 仓库的 `/job-radar/` 子目录，不修改大乐透应用。

## 已部署能力
- iPhone Safari 可安装到主屏幕，独立名称为“苏州职聘雷达”。
- 岗位关键词搜索、苏州区域与岗位类别筛选。
- 收藏、已投递状态保存在当前设备。
- Supabase 数据库 REST 读取与三项 Edge Functions 已通过 GitHub Actions smoke test。
- Web Push 的 VAPID 密钥已生成并写入 Supabase Secrets；前端只包含公钥。
- 已接入阿法拉伐（Alfa Laval）官方招聘页的小时级采集任务，发现仍在官方职位列表中的苏州/昆山订单类岗位后自动入库。
- `subscribe` 保存 iPhone Web Push 订阅；`send-push` 只向已核实且 active 的岗位订阅者发送通知；`ingest-job` 对接收数据去重并触发通知。

## 岗位定制简历模块（v1）
- 新增「智能简历」入口，可填写目标公司、岗位名称、公司介绍及岗位要求。
- 根据用户已提供的中文/英文真实履历匹配 Oracle、SAP、订单执行、交付跟踪、库存及财务协同等能力。
- 支持中文、英文、中英双语初稿，岗位匹配版/完整经历版，浏览器本机保存版本。
- 使用浏览器打印功能输出 A4 PDF；简历资料与历史版本只保存在本机 localStorage，不上传 Supabase。
- 当前为规则辅助的定制初稿，不是云端大模型生成；AI 深度改写和自动读取企业介绍需接入模型 API 密钥后才能启用。邮件自动发送/官网自动填表不启用，用户需预览并自行确认投递。

## 当前尚未完成
- 目前已接入的官方自动采集来源以阿法拉伐为首个来源，苏州全市覆盖仍需扩充更多企业官网采集器。
- 当前首批来源为阿法拉伐官方招聘页；其他苏州企业来源仍需逐步扩展。
- AI 模型驱动的深度简历改写、邮件直投和自动填写企业申请表尚未完成。
- 只有官方招聘页确认仍开放、且有有效投递入口的岗位才应设置为 `active` + `is_verified=true`；未经核实的岗位不推送。

## iPhone 安装与通知验收
1. 用 iPhone Safari 打开 `https://jxsuenhuen.github.io/dlt-pwa/job-radar/`。
2. 点击分享 → 添加到主屏幕。
3. 从桌面图标启动“苏州职聘雷达”。
4. 点击“开启提醒”，允许系统通知。
5. 页面显示“iPhone 已成功订阅岗位通知”后，表示订阅请求已保存到 Supabase；还需用一条真实核实岗位完成端到端推送验收。

## Supabase
- 项目：`jqyphhdbzrnmjftaqfws`
- SQL schema：`supabase/schema.sql`（应已在项目 SQL Editor 执行）
- 必须补充执行：`supabase/grant-service-role.sql`（授权 Edge Functions 访问 Job Radar 专属表）
- Secrets：`VAPID_SUBJECT`、`VAPID_PUBLIC_KEY`、`VAPID_PRIVATE_KEY`、`JOB_RADAR_PUSH_SECRET`、`JOB_RADAR_INGEST_SECRET`
- 不得将 service_role、VAPID 私钥或 ingest/push secret 放进前端或公开仓库。

## 自动化测试
`.github/workflows/job-radar-smoke-test.yml` 检查：
- PWA 首页存在且名称正确；
- GitHub Pages 发布内容可访问；
- Supabase `job_radar_jobs` 表可通过公开只读 REST 访问；
- `subscribe`、`send-push`、`ingest-job` Edge Functions 的 CORS 预检响应正常。
