# 腾讯点选验证码 SOP（实测）

## DOM 结构
- `#tcaptcha_iframe_dy` 验证码 iframe（360x360）
- `#slideBg` 背景图容器（10,69 340x243）
- `.tc-click-mark` 点击标记（**点击后生成的，坐标=我点了哪里，不是数字在哪**）
- `.tc-click-mark-number` 标记里的数字文字
- `.tc-opera` 图片容器（含刷新按钮）
- `.tc-fail-btn` 失败刷新按钮

## 判定
- `tc-click-mark` 存在 = 我点过了，不代表点对了
- iframe 文字含"验证错误" = 点错了
- iframe 文字含"请依次点击："且无数字 = 已通过
- 主页面 `captchaVisible: false` = 弹窗已关闭（真正通过）

## 定位方法（实测有效）
1. `document.querySelectorAll('*')` 找 `textContent === '数字'` 且 `offsetParent !== null` 且 `width > 10`
2. 取 `getBoundingClientRect()` 的 x,y,w,h
3. CDP `Input.dispatchMouseEvent` 派发 `mouseMoved`/`mousePressed`/`mouseReleased` 到该坐标
4. 确定按钮在 iframe 内 `(286,311) 64x49`

## 坐标换算
- iframe 视口坐标 × (图片宽/360) + 图片偏移 = 屏幕物理坐标
- 窗口物理位置每次实时取，不沿用旧记录
- DPI 1.25 换算

## 刷新
- 图片加载失败时点 `.tc-opera`（"加载失败，请点击刷新"）
- 点错时点"返回安全验证"重新开始
