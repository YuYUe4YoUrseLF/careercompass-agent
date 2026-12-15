# 录制 README 演示 GIF

目标：一张约 15 秒的 GIF，左边是命令行答题，右边是 Web 结果页翻卡与海报。

1. 命令行部分：用 [asciinema](https://asciinema.org/) 录制 `careercompass play --offline --mode quick`，手动作答几题后结束；用 `agg` 转成 GIF。
2. Web 部分：启动后端与前端，用浏览器的设备模拟（390×844）完成一次快速试炼，用任意录屏工具录下结果页的翻卡揭晓；用 `ffmpeg` 转成 GIF：
   ```bash
   ffmpeg -i web.mp4 -vf "fps=12,scale=390:-1:flags=lanczos" -loop 0 web.gif
   ```
3. 把两张 GIF 放进 `docs/`，在 README 顶部替换演示占位说明。

录制前建议先按 `assets/ip/PROMPTS.md` 生成 IP 形象，并设置 `PUBLIC_REPO_URL`，让海报带上二维码。
