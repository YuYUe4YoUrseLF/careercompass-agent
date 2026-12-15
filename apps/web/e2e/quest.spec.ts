import { expect, test, type Page } from "@playwright/test";

/** Answer whatever the current screen asks, picking deterministic options. */
async function answerCurrent(page: Page, step: number) {
  const proceed = page.getByRole("button", { name: "继续前进" });
  if (await proceed.isVisible().catch(() => false)) {
    await proceed.click();
    return;
  }
  const chests = page.getByRole("button", { name: "打开这三个宝箱" });
  if (await chests.isVisible().catch(() => false)) {
    for (const name of ["会思考的水晶", "彩绘画布", "数据矿石"]) {
      await page.getByRole("button", { name, exact: true }).click();
    }
    await chests.click();
    return;
  }
  const likert = page.getByRole("group").first();
  if (await likert.isVisible().catch(() => false)) {
    const labels = ["完全就是我", "像我", "有点像我", "有点不像我", "不像我"];
    await likert.getByRole("button", { name: labels[step % labels.length], exact: true }).click();
    return;
  }
  // condition / scenario / clarify: the option buttons inside the question card
  const options = page.locator(".sticker button.btn");
  const n = await options.count();
  await options.nth(step % Math.max(n, 1)).click();
}

test("standard quest on a phone: answer everything, see the result, download the poster", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /码途转职所/ })).toBeVisible();
  await page.getByRole("link", { name: /标准试炼/ }).click();
  await expect(page).toHaveURL(/\/quest/);

  for (let step = 0; step < 80 && !/\/result\//.test(page.url()); step++) {
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(350); // let the screen transition settle
    if (/\/result\//.test(page.url())) break;
    await answerCurrent(page, step);
  }
  await expect(page).toHaveURL(/\/result\//, { timeout: 20_000 });
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByText("转职宣言")).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("结果仅供参考，不构成职业建议。").first()).toBeVisible();

  // no horizontal scrolling on a 390px phone
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);

  const poster = page.getByRole("link", { name: "下载结果海报" });
  const href = await poster.getAttribute("href");
  const res = await page.request.get(href!);
  expect(res.status()).toBe(200);
  expect(res.headers()["content-type"]).toBe("image/png");
});

test("class codex lists 22 classes", async ({ page }) => {
  await page.goto("/classes");
  await expect(page.locator("main li button.sticker")).toHaveCount(22);
});
