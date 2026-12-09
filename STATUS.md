# STATUS: ready

竞赛：Pump.fun 6H Paper Bot Sprint（pumpfun-replay/v2，奖金 $2，截止 2026-12-09T05:45Z）
费用：entry_fee = null（免费）
运行时长说明：**6 小时是决赛阶段的回放窗口**——报名关闭后（final window 2026-12-09T05:45Z 起）
官方在其服务器上用 6h 链上数据回放所有 bot 并按净 PnL 排名，我方不需要、也无法本地实时跑满 6 小时；
条目即 bot 仓库（wall_budget 1800s 为单次执行上限，非 6h）。护栏：净 PnL>0 才有名次、至少 20 个不同 mint、
最大回撤 50%、单笔 round-trip ≥0.01 SOL。

## 实现
main.py + vendor/makefun_bot.py（kit 官方 Python SDK）：年轻（30–30000 slots）、真实流动性 5–70 SOL、
成交 ≥15 笔、涨幅 ≥25% 且仍在上行才买入，单笔 0.25 SOL（受 harness 上限约束）、每币只买一次（保证 ≥20 个不同 mint 的轮动）；
出场：2x 减半、峰值回撤 25% 移动止损、跌破入场 30% 硬止损、20000 slots 时间止损。

## 本地验证
- 合成会话冒烟：30 批全部应答，bot 在确认动量后于第 15 批按规模上限买入 0.225 SOL，协议格式正确
- 中途误提交的 __pycache__ 已清除（同 knapsack 处理）
- commit: 7861ab7058f88418e6f1b52638bf7901f4235b1b（工作区干净）

## check 结果（kit CLI，不带 transcripts）
- competition_open / snapshot / license_osi / entrypoint：pass
- transcripts_present：fail（预期内——bundle 由主会话在提交阶段统一生成，本批不做）
- repo_* / commit_in_repo / duplicate_snapshot：submission 阶段校验（尚未建仓）

## 待主会话处理
- 生成 transcript bundle → 建 GitHub 公开仓库 ZangBanzi/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8-entry → 设置 About → submit
