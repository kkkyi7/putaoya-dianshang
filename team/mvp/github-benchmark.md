# GitHub 电商智能体对照（2026-08-10）

这次没有照搬一个“全能电商 Agent”，而是抽取四类项目中最能当天落地的共同结构。

| 项目 | 它怎么做 | 对 v0.1 的影响 |
|---|---|---|
| [Shopify AI Toolkit](https://github.com/Shopify/Shopify-AI-Toolkit) | 用平台文档、API schema、验证工具和技能模块约束 Agent | 把事实输入、规则计算和生成文案分开；输出必须可验证 |
| [NVIDIA Retail Agentic Commerce](https://github.com/NVIDIA-AI-Blueprints/Retail-Agentic-Commerce) | 把搜索推荐、促销、支付、售后拆成独立服务和 Agent | 不在第一天做“万能店长”；先做单一闭环，后续再接店铺与工作流 |
| [eCommerce Skills](https://github.com/nexscope-ai/eCommerce-Skills) | 用结构化技能做选品、市场缺口和关键词研究；明确技能本身没有实时数据 | 评分维度、缺失事实清单、估算标记和人工补证进入标准输出 |
| [eCommerce Customer Support Agent](https://github.com/Aakash109-hub/eCommerce-Customer-Support-Agent) | LangGraph 状态流 + 确定性工具 + RAG + Streamlit；高风险事项升级人工 | 毛利和合规由确定性代码处理，LLM 只能改写摘要，红灯不能被越过 |
| [Crate e-commerce AI agent](https://github.com/m-peker/ecommerce-ai-agent) | 三节点 ReAct、函数工具调用、FastAPI、Streamlit、一键启动和测试 | 参考其“模型选工具、代码执行业务事实、结果再交给模型解释”的外壳；没有复制客服订单层 |

## 今天版的产品边界

输入候选商品和成本假设后，v0.1 会完成：

1. 读取仓库当前 Top3；
2. 按葡萄牙 23% IVA 口径计算单件贡献和保本售价；
3. 执行合规、负毛利、11 维评分和 MOQ 首批资金门禁；
4. 生成 pt-PT 上架草稿及开测待补事实；
5. 下载可审计的 Markdown 报告。

实时 Google Trends 是可选增强，失败时核心评估仍能运行。手动决策台不依赖 LLM；电商 Agent 需要支持 OpenAI tool/function calling 的模型。v0.1 不连接真实店铺，不自动采购、上架或投放。
