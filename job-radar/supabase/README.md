# Supabase 配置（沿用你现有的项目）

1. 打开现有 Supabase 项目 → SQL Editor → New query。
2. 将 `schema.sql` 全文粘贴并执行。该脚本只新增 `job_radar_*` 表，不改动大乐透表。
3. 在 Edge Functions 中部署 `subscribe` 与 `send-push` 两个函数（目录内分别有 index.ts）。
4. 为项目配置函数 Secrets：`JOB_RADAR_PUSH_SECRET`、`VAPID_SUBJECT`、`VAPID_PUBLIC_KEY`、`VAPID_PRIVATE_KEY`。SUPABASE_URL 和 SUPABASE_SERVICE_ROLE_KEY 使用 Supabase Edge Functions 默认环境变量。
5. VAPID 私钥只保存在 Supabase Secrets，不得放入 PWA、GitHub 仓库或聊天消息。
6. 还需接入招聘来源采集器，只有核实为开放且官方投递链接可用的岗位才写入 active + is_verified=true。

当前 subscribe 端点为无登录订阅接口，正式公开使用前建议增加 CAPTCHA/速率限制及订阅删除机制。
