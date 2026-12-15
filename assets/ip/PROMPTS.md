# IP 生图 Prompt（AGENTS.md B10）

风格：3D Q 版潮玩手办风，纯色背景 #F5F1EA，1:1。负向提示：

```text
text, letters, logo, watermark, realistic human, extra limbs, blurry, low quality, existing franchise character
```

**保持一致的做法：** 先生成 `ping`（NPC），选定一张后把它作为之后每个角色的风格参考图；模型支持固定种子时使用同一个种子。每个角色生成 4 张候选，挑一张保存为 `assets/ip/raw/<id>.png`，然后运行 `python scripts/process_assets.py process`。

美术资产由 AI 生成并经人工筛选，许可见 `assets/ip/LICENSE.md`。

## `ping` · 转职所所长 · 橘猫 Ping（NPC）

```text
A cute chibi 3D vinyl toy figure of a chubby orange tabby cat wearing a tiny guild master robe, waving one paw warmly, holding a glowing scroll with a small radar ping icon, main color #FB923C, accent color #FFF7ED, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `octo` · 八爪调度师 · Octo（Agent 与大模型应用开发）

```text
A cute chibi 3D vinyl toy figure of a small purple octopus with big curious eyes, each tentacle busy with a different tool, holding a magnifier, a tiny terminal, a database cylinder and a browser window, main color #7C3AED, accent color #22D3EE, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `loss` · 炼丹狐 · Loss（大模型算法工程师）

```text
A cute chibi 3D vinyl toy figure of a clever red fox in an alchemist apron, stirring a cauldron confidently, holding a bronze cauldron whose flame forms a descending curve, main color #E4572E, accent color #FDE68A, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `kernel` · 熔炉獾 · Kernel（AI Infra 工程师）

```text
A cute chibi 3D vinyl toy figure of a sturdy honey badger wearing welding goggles, holding a big wrench over shoulder, holding a small glowing server rack furnace, main color #F97316, accent color #334155, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `rank` · 寻花蜂 · Rank（搜索推荐广告算法工程师）

```text
A cute chibi 3D vinyl toy figure of a round fuzzy honeybee with tiny glasses, hovering and pointing at flowers, holding a basket of flowers sorted by size, main color #EAB308, accent color #1F2937, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `shell` · 承重龟 · Shell（后端与分布式工程师）

```text
A cute chibi 3D vinyl toy figure of a calm green tortoise, standing firmly with arms crossed, holding its shell is a multi-layer server tower with tiny lights, main color #16A34A, accent color #A7F3D0, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `pixel` · 幻彩变色龙 · Pixel（前端与客户端工程师）

```text
A cute chibi 3D vinyl toy figure of a cheerful chameleon with gradient skin, painting in the air with its tail, holding a paintbrush leaving colorful UI shapes, main color #EC4899, accent color #A5F3FC, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `root` · 地心鼹鼠 · Root（系统底层与嵌入式工程师）

```text
A cute chibi 3D vinyl toy figure of a determined mole wearing a miner helmet with lamp, digging through layered crystal rock, holding a pickaxe and a small glowing silicon chip, main color #64748B, accent color #FBBF24, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `watchdog` · 守夜犬 · Watchdog（测试开发与 SRE）

```text
A cute chibi 3D vinyl toy figure of a loyal shiba inu in a night patrol cloak, holding up a lantern, alert ears, holding a lantern and a small monitoring screen with a steady line, main color #2563EB, accent color #FACC15, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `query` · 矿脉松鼠 · Query（数据开发与数据分析）

```text
A cute chibi 3D vinyl toy figure of a lively squirrel with a bar-chart shaped tail, hugging a glowing acorn, holding a glowing data acorn and a tiny mining cart, main color #84CC16, accent color #78350F, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `exploit` · 白帽刺猬 · Exploit（安全工程师）

```text
A cute chibi 3D vinyl toy figure of a sharp-eyed hedgehog wearing a white hood, crouching playfully, ready to spring, holding spines shaped like tiny keys, a padlock in hand, main color #0F766E, accent color #4ADE80, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `frame` · 造梦水獭 · Frame（游戏开发工程师）

```text
A cute chibi 3D vinyl toy figure of a joyful otter, floating on its back holding a game controller, holding floating pixel blocks forming a mini level, main color #06B6D4, accent color #F472B6, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `alpha` · 闪电猎豹 · Alpha（量化开发工程师）

```text
A cute chibi 3D vinyl toy figure of a sleek cheetah cub in a tailored vest, mid-sprint pose with a confident grin, holding a tiny stopwatch and a golden abacus, main color #111827, accent color #FBBF24, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `prism` · 瞭望狐獴 · Prism（AI 产品经理）

```text
A cute chibi 3D vinyl toy figure of an attentive meerkat standing tall, looking into the distance with one paw shading eyes, holding a crystal prism splitting light into icons of people, main color #38BDF8, accent color #FDE047, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `roadmap` · 筑巢河狸 · Roadmap（产品经理（互联网与 B 端））

```text
A cute chibi 3D vinyl toy figure of a friendly beaver wearing a builder's tool belt, presenting a blueprint proudly, holding a rolled blueprint and a small wooden product model, main color #A16207, accent color #FDBA74, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `bridge` · 架桥小象 · Bridge（解决方案架构师（技术售前））

```text
A cute chibi 3D vinyl toy figure of a gentle baby elephant in a smart blazer, carrying a small bridge segment on its back, holding a bridge segment connecting two tiny cloud icons, main color #6B7FA3, accent color #FDE68A, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `grid` · 守塔熊猫 · Grid（央国企技术岗）

```text
A cute chibi 3D vinyl toy figure of a sturdy panda in a work uniform with safety helmet, standing proudly next to a tower, holding a small communication tower with glowing lines, main color #DC2626, accent color #F8FAFC, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `ledger` · 镇账貔貅 · Ledger（国有银行与金融机构科技岗）

```text
A cute chibi 3D vinyl toy figure of a cute auspicious pixiu creature, original design, sitting on a large ledger book, holding a ledger book with glowing balanced numbers, main color #CA8A04, accent color #065F46, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `seal` · 青羽仙鹤 · Seal（公务员与选调生）

```text
A cute chibi 3D vinyl toy figure of an elegant red-crowned crane chick in a traditional robe with cloud patterns, bowing slightly, holding an official seal, holding a red official seal and a scroll, main color #B91C1C, accent color #0D9488, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `paper` · 深潜鲸 · Paper（继续读博深造）

```text
A cute chibi 3D vinyl toy figure of a small blue whale, swimming upward with a stack of books on its back, holding a stack of books and a glowing question mark, main color #1E3A8A, accent color #93C5FD, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `lab` · 萤火虫 · Lab（高校科研助理）

```text
A cute chibi 3D vinyl toy figure of a round glowing firefly with a tiny lab coat, holding a test tube, light shining from its tail, holding a test tube and a small notebook, main color #4ADE80, accent color #FEF9C3, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `insight` · 破晓渡鸦 · Insight（企业研究院与科研院所研究员）

```text
A cute chibi 3D vinyl toy figure of a clever raven wearing a small explorer scarf, perched on a stack of papers, head tilted, holding a small telescope and a glowing idea crystal, main color #312E81, accent color #C7D2FE, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `professor` · 执卷猫头鹰 · Professor（高校教职与博士后）

```text
A cute chibi 3D vinyl toy figure of a wise owl in an academic gown, holding a chalk pointer near a tiny blackboard, holding a mortarboard and a small blackboard, main color #78350F, accent color #FDE68A, matte soft-touch material with subtle hand-painted texture, soft studio three-point lighting from top-left, gentle rim light, 3/4 front view, full body, centered, figure fills 70% of frame height, plain solid background #F5F1EA, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```
