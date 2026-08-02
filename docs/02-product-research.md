# 02 · 选品：Google Trends + 葡市场事实

## 1. 葡电商品类事实（比单次 Trends 更稳）

综合 Geopost / CTT / 本地电商描述（量级会变，方向相对稳）：

| 优先级 | 品类 | 说明 |
|--------|------|------|
| 体量大 | 服装 / 鞋 / 配饰 | 线上购买比例最高档之一 |
| 体量大 | 美妆 / 健康 | 高渗透 |
| 增速快 | 家居 / 厨卫 / 家用 | 多份报告点名增长 |
| 稳增 | 宠物、个护、补剂 | 复购与内容友好 |
| 红海 | 泛 3C 配件、超低价小商品 | Temu/Shein/速卖通挤压 |
| 高客单候选 | 运动户外、专业装备、工具、健康器械 | 需单独看法规与物流 |

**价格敏感**：葡消费者决策中价格权重常高于欧陆均值 → 中高客单不能硬刚最低价，要靠：

- 解决方案感（省事/专业）
- 3 秒可演示
- 套装 / 配件生态抬客单
- 葡语信任与售后

> 「真人 CS / airsoft 装备」仅作高客单**举例**，上架前必须做法规与平台政策专项（见 checklists）。

## 2. Google Trends 标准作业（每周）

入口：https://trends.google.pt

1. 地区 = **Portugal**（对比 Spain、Europe）
2. 时间 = **12 个月 + 5 年**（防伪趋势）
3. 尽量开 **购物 Shopping** 相关过滤/对比
4. 每个词看：稳中有升？Rising/Breakout？地区是否集中？
5. **葡语 + 英语**都查（混搜常见）
6. 填入选品卡评分（见 `templates/product-scorecard.md`）

### 种子词（可直接贴 Trends）

| 方向 | 葡语示例 |
|------|----------|
| 家居清洁 | aspirador robô, esfregona rotativa, organizador de cozinha |
| 健康运动 | tapete de yoga, banda elástica, massageador, suplemento proteína |
| 宠物 | comedouro automático, árvore para gatos, roupa para cão |
| 美妆个护 | escova secadora, skincare, protetor solar |
| 车载出行 | suporte telemóvel carro, aspirador de carro, power bank |
| 高客单样例 | airsoft, equipamento paintball, cadeira gaming |
| 季节 | ventilador torre, aquecedor, luz solar jardim |

## 3. 选品漏斗

```
Trends 上升
  → Amazon.es / Worten / Temu 是否已红海
  → 评论痛点能否用「中国供货 + 更好包装/套装」解决
  → 到岸 + 23% VAT + 佣金后毛利是否达标
  → CE/欧代/电池/食品接触等？
  → 7 天内能否拍 10 条测试短视频
  → 小预算测 3 个 SKU，杀 2 留 1
```

## 4. 高客单技巧

- 主货 + 耗材/配件/保养包
- 捆绑「开箱即用」套装
- 内容强调前后对比、专业场景，而非只打价格

## 5. 自动化（待建）

- [ ] pytrends 周报 CSV → `research/trends/`
- [ ] Hermes skill `portugal-product-research`
- [ ] n8n 每周一写 Notion/Sheet

模板：`templates/weekly-battle-pack.md`、`templates/product-scorecard.md`
