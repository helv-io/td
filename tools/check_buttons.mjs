import { chromium } from "playwright";

const url = process.argv[2] || "http://127.0.0.1:8090/?map=0";
const browser = await chromium.launch({ headless: true, args: ["--no-sandbox", "--use-gl=swiftshader"] });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
await page.addInitScript(() => localStorage.setItem("td.hint.v1", "1"));
await page.goto(url, { waitUntil: "networkidle" });
await page.waitForTimeout(1600);
await page.locator('.dock .tower-card[data-kind="0"]').click();
const spot = await page.evaluate(() => window.__tdBoard.screenOf(6, 6));
await page.mouse.click(spot.x, spot.y);
await page.waitForTimeout(200);
if (!(await page.locator("#place-confirm").isHidden())) await page.locator("#btn-place-ok").click();
await page.waitForTimeout(300);
await page.mouse.click(spot.x, spot.y);
await page.waitForTimeout(400);

const bad = await page.evaluate(() => {
  const missing = [];
  for (const btn of document.querySelectorAll("button")) {
    const style = getComputedStyle(btn);
    if (style.display === "none" || style.visibility === "hidden" || btn.closest("[hidden]")) continue;
    const img = btn.querySelector("img");
    const text = (btn.innerText || "").trim();
    if (img && (!img.complete || img.naturalWidth < 2)) missing.push(`${btn.id || btn.className}: icon failed`);
    else if (!img && !text && !btn.getAttribute("aria-label")) missing.push(`${btn.id || btn.className}: no icon or label`);
  }
  return missing;
});
await browser.close();
if (bad.length) {
  console.error(bad.join("\n"));
  process.exit(1);
}
console.log("buttons ok");
