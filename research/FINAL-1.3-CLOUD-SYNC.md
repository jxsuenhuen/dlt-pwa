# FINAL 1.3 预测封存云同步配置
本次升级仅影响独立研究页面 `research/final.html`，不修改 V15 主程序、授权逻辑或开奖数据。

## 一次性启用
1. 登录 Supabase 项目控制台，打开 **SQL Editor**。
2. 在 GitHub 打开本文件旁边的 `dlt-prediction-sync.sql`，复制全部 SQL。
3. 在 Supabase SQL Editor 新建查询，粘贴并点击 **Run**。
4. 确认执行成功，出现表 `public.dlt_prediction_records`。

## 电脑与 iPhone 使用
1. 在两台设备分别打开大乐透 V15 主页面。
2. 使用同一 Supabase 项目配置和同一个账号登录（不要把 service_role key 填入网页；只使用 Supabase anon/publishable key）。
3. 打开独立预测页：`/dlt-pwa/research/final.html`。
4. 看到“云端已同步”后即可使用。生成封存记录、登记开奖核对后会自动尝试同步；也可点击“立即同步云端记录”。
5. 首次同步会把本机尚未存在于云端的封存记录补传；相同用户、相同期号由数据库主键防止重复插入。云端已有的开奖核对结果优先保留。

## 安全与限制
- 表启用 RLS；每个账号只能读取、写入自己的记录。
- 该页面依赖 V15 主页面保存的 `dlt-sync-config-v1` 配置及同源 Supabase 登录会话。
- 未运行 SQL、未登录或网络不可用时，页面会提示云同步未就绪；记录仍保存在当前浏览器本机，不会假装已同步。
- 仍建议定期导出 JSON 备份。