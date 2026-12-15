# IP 生图 Prompt（AGENTS.md B10）

风格：简约高级的 3D 角色形象（哑光材质、柔和配色、产品摄影式布光），纯色浅灰背景 #F5F5F7，1:1。负向提示：

```text
text, letters, logo, watermark, realistic human, extra limbs, blurry, low quality, existing franchise character
```

**保持一致的做法：** 先生成 `ping`（NPC），选定一张后把它作为之后每个角色的风格参考图；模型支持固定种子时统一使用种子 `20261215`。每个角色生成 4 张候选，挑一张保存为 `assets/ip/raw/<id>.png`，然后运行 `python scripts/process_assets.py process`。

**原图要求：** 边长不小于 1024 像素；背景是纯色浅灰 #F5F5F7，没有地面、没有投影（投影会被当成角色的一部分，导致缩放和对齐出错）；角色完整，不被画面边缘裁切。已经去好背景的透明 PNG 也可以直接放入 `raw/`。

**挑选标准（B10.2）：** 约 2.5 头身、大眼睛、表情友好自信；主色和点缀色与设定一致；道具清楚可辨；没有文字、Logo 或与已有作品相似的造型。

美术资产由 AI 生成并经人工筛选，许可见 `assets/ip/LICENSE.md`。

## `ping` · 向导 · 橘猫 Ping（NPC）

```text
A refined, minimal 3D character figure of a friendly orange tabby cat wearing a small canvas messenger bag, waving one paw warmly, with a small brass compass as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color tangerine (#FB923C), accent color cream (#FFF7ED), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `octo` · 八爪调度师 · Octo（Agent 与大模型应用开发）

```text
A refined, minimal 3D character figure of a small purple octopus with big curious eyes, each tentacle busy with a different tool, with a magnifier, a tiny terminal, a database cylinder and a browser window as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color purple (#7C3AED), accent color cyan (#22D3EE), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `loss` · 炼丹狐 · Loss（大模型算法工程师）

```text
A refined, minimal 3D character figure of a clever red fox in an alchemist apron, stirring a cauldron confidently, with a bronze cauldron whose flame forms a descending curve as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color coral (#E4572E), accent color pale yellow (#FDE68A), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `kernel` · 熔炉獾 · Kernel（AI Infra 工程师）

```text
A refined, minimal 3D character figure of a sturdy honey badger wearing welding goggles, holding a big wrench over shoulder, with a small glowing server rack furnace as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color orange (#F97316), accent color charcoal gray (#334155), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `rank` · 寻花蜂 · Rank（搜索推荐广告算法工程师）

```text
A refined, minimal 3D character figure of a round fuzzy honeybee with tiny glasses, hovering and pointing at flowers, with a basket of flowers sorted by size as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color golden yellow (#EAB308), accent color black (#1F2937), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `shell` · 承重龟 · Shell（后端与分布式工程师）

```text
A refined, minimal 3D character figure of a calm green tortoise, standing firmly with arms crossed, with a shell shaped like a multi-layer server tower with tiny lights as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color green (#16A34A), accent color light cyan (#A7F3D0), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `pixel` · 幻彩变色龙 · Pixel（前端与客户端工程师）

```text
A refined, minimal 3D character figure of a cheerful chameleon with gradient skin, painting in the air with its tail, with a paintbrush leaving colorful UI shapes as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color pink (#EC4899), accent color light cyan (#A5F3FC), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `root` · 地心鼹鼠 · Root（系统底层与嵌入式工程师）

```text
A refined, minimal 3D character figure of a determined mole wearing a miner helmet with lamp, digging through layered crystal rock, with a pickaxe and a small glowing silicon chip as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color slate gray (#64748B), accent color golden yellow (#FBBF24), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `watchdog` · 守夜犬 · Watchdog（测试开发与 SRE）

```text
A refined, minimal 3D character figure of a loyal shiba inu in a night patrol cloak, holding up a lantern, alert ears, with a lantern and a small monitoring screen with a steady line as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color blue (#2563EB), accent color golden yellow (#FACC15), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `query` · 矿脉松鼠 · Query（数据开发与数据分析）

```text
A refined, minimal 3D character figure of a lively squirrel with a bar-chart shaped tail, hugging a glowing acorn, with a glowing data acorn and a tiny mining cart as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color lime green (#84CC16), accent color brown (#78350F), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `exploit` · 白帽刺猬 · Exploit（安全工程师）

```text
A refined, minimal 3D character figure of a sharp-eyed hedgehog wearing a white hood, crouching playfully, ready to spring, with spines shaped like tiny keys and a padlock as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color teal (#0F766E), accent color mint (#4ADE80), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `frame` · 造梦水獭 · Frame（游戏开发工程师）

```text
A refined, minimal 3D character figure of a joyful otter, floating on its back holding a game controller, with floating pixel blocks forming a mini level as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color cyan (#06B6D4), accent color pink (#F472B6), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `alpha` · 闪电猎豹 · Alpha（量化开发工程师）

```text
A refined, minimal 3D character figure of a sleek cheetah cub in a tailored vest, mid-sprint pose with a confident grin, with a tiny stopwatch and a golden abacus as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color black (#111827), accent color golden yellow (#FBBF24), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `prism` · 瞭望狐獴 · Prism（AI 产品经理）

```text
A refined, minimal 3D character figure of an attentive meerkat standing tall, looking into the distance with one paw shading eyes, with a crystal prism splitting light into icons of people as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color sky blue (#38BDF8), accent color golden yellow (#FDE047), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `roadmap` · 筑巢河狸 · Roadmap（产品经理（互联网与 B 端））

```text
A refined, minimal 3D character figure of a friendly beaver wearing a builder's tool belt, presenting a blueprint proudly, with a rolled blueprint and a small wooden product model as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color amber (#A16207), accent color peach (#FDBA74), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `bridge` · 架桥小象 · Bridge（解决方案架构师（技术售前））

```text
A refined, minimal 3D character figure of a gentle baby elephant in a smart blazer, carrying a small bridge segment on its back, with a bridge segment connecting two tiny cloud icons as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color slate gray (#6B7FA3), accent color pale yellow (#FDE68A), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `grid` · 守塔熊猫 · Grid（央国企技术岗）

```text
A refined, minimal 3D character figure of a sturdy panda in a work uniform with safety helmet, standing proudly next to a tower, with a small communication tower with glowing lines as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color red (#DC2626), accent color off-white (#F8FAFC), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `ledger` · 镇账貔貅 · Ledger（国有银行与金融机构科技岗）

```text
A refined, minimal 3D character figure of a cute auspicious pixiu creature, original design, sitting on a large ledger book, with a ledger book with glowing balanced numbers as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color amber (#CA8A04), accent color dark green (#065F46), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `seal` · 青羽仙鹤 · Seal（公务员与选调生）

```text
A refined, minimal 3D character figure of an elegant red-crowned crane chick in a traditional robe with cloud patterns, bowing slightly, holding an official seal, with a red official seal and a scroll as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color crimson (#B91C1C), accent color teal (#0D9488), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `paper` · 深潜鲸 · Paper（继续读博深造）

```text
A refined, minimal 3D character figure of a small blue whale, swimming upward with a stack of books on its back, with a stack of books and a glowing question mark as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color navy (#1E3A8A), accent color light blue (#93C5FD), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `lab` · 萤火虫 · Lab（高校科研助理）

```text
A refined, minimal 3D character figure of a round glowing firefly with a tiny lab coat, holding a test tube, light shining from its tail, with a test tube and a small notebook as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color mint (#4ADE80), accent color cream (#FEF9C3), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `insight` · 破晓渡鸦 · Insight（企业研究院与科研院所研究员）

```text
A refined, minimal 3D character figure of a clever raven wearing a small explorer scarf, perched on a stack of papers, head tilted, with a small telescope and a glowing idea crystal as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color deep indigo (#312E81), accent color lavender (#C7D2FE), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```

## `professor` · 执卷猫头鹰 · Professor（高校教职与博士后）

```text
A refined, minimal 3D character figure of a wise owl in an academic gown, holding a chalk pointer near a tiny blackboard, with a mortarboard and a small blackboard as its signature prop, about 2.5 heads tall, large calm eyes, friendly confident expression, main color brown (#78350F), accent color pale yellow (#FDE68A), smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, 3/4 front view, eye-level camera, 50mm lens, full body, centered, figure fills 70% of frame height, plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, high detail, clean silhouette, original character design, no text, no logo, no watermark
```
