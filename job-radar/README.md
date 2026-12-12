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

## 当前尚未完成
- 首个官方来源采集器已接入，但 Edge Function 的 service_role 数据库权限仍需执行一次 SQL 授权，之后才能成功写入岗位。
- 当前首批来源为阿法拉伐官方招聘页；其他苏州企业来源仍需逐步扩展。
- iPhone 实机订阅和真实通知尚未完成用户端验收。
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
