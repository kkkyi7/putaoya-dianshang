# Runbook · M2 一键作战包流水线

## 目标

第 3 份作战包由流水线产出；你只做审批与葡语抽检。

## 编排顺序

```
A1 选品 → A2 成本 ∥ A3 合规 → 合成 Top3
  → 人工审批门（选 A/B/C）
  → A4 文案 ∥ A5 分镜 → A6 brief → 装订 battle-pack.md → GitHub → 通知
```

## 步骤

1. 确认 M1 冒烟与 A1 周报已跑通。  
2. 导入 `team/n8n/workflows/03-battle-pack-pipeline.json`。  
3. 按粘性便签在 UI 中补齐：
   - 两个 AI Agent（系统提示分别粘贴 `agents/02-landed-cost.md` / `03-compliance.md` 的骨架）
   - **Wait** 或 **Chat** 审批节点替换 `Human Gate Placeholder`
   - A4/A5 Agent + 写文件/GitHub 节点
4. 用 M0 样板品数据做一次「回放」：输入 ORG-KIT-EXPAND-01，看输出目录结构是否与 `battle-packs/2026-W32-*` 一致。  
5. 真人审批一次并抽检葡语。

## 验收

- [ ] 人工门未点通过时，不会生成对外文案  
- [ ] 产出目录含 scorecard / landed-cost / compliance / listing / video-scripts / battle-pack  
- [ ] 红灯候选不能被默认选中  

## 红线

不自动开广告、不自动上架、不自动放量。
