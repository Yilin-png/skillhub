---
name: legal-source-research
description: >-
  权威法律检索、原始底稿拉取与逐字核验技能。当用户要求开展法律检索、起草或复核法律备忘录/法律意见书/合规报告、核验现行法律法规与监管问答、检索A股IPO审核问询案例或司法判例、或整理可溯源的原始法律底稿时激活。强制要求不依赖客户或二手提供版本，必须从官方权威网站独立拉取真实原页面（原生打印PDF）或官方原始附件（PDF/DOCX），严禁自建文字或URL拼凑底稿。
---

# Legal Source Research & Primary Archive

以一线商事律师底稿留痕标准开展中国法（及跨境监管）检索与核验：**独立溯源、直取官源、原貌留档、逐字校验**。每一项引用的法律条文、监管口径、交易所公开问询与司法判例，均须落盘为可审计、可复现的原始官方页面或原件底稿。

## Core Iron Rules（六项核心铁律）

1. **绝不依赖客户或二手提供版本**
   - 客户、对手方或旧项目模板提供的法规附件、法条摘录或案例摘要，仅可作为检索线索，**绝不可直接复制改名充当检索底稿**。
   - 所有涉及的法律、行政法规、部门规章、规范性文件、监管问答、交易所信披文件与裁判文书，必须自行从权威官方渠道独立核查**现行有效性**（是否修订、废止、新旧衔接日期）并重新拉取。

2. **强制拉取官方原件或原页面，严禁自建文字/URL底稿**
   - 底稿只接受两种形态：
     - **官方原件直链下载**：权威网站提供的原始 `.pdf` / `.docx` / `.doc` / `.xlsx` 文件（逐字节保持原貌）。
     - **权威网页原生打印 PDF**：通过真实浏览器（Chrome/Edge Headless）对权威官方页面直接执行原生打印保存为 PDF，**保留浏览器原生页眉页脚**（自动印刻真实 URL、页面标题、打印日期及页码），作为页面真实性的客观凭证。
   - **严禁**将网页正文复制粘贴进自建 HTML / Word / Markdown 拼凑“仿真底稿”；**严禁**仅建一个含 URL 链接的文本文件充当底稿；**严禁**在原始 PDF 前插入自制封面页或涂改原页面。

3. **拉取受阻必须持续排障换源，直至成功**
   - 遇到中文政务网站 `http://` 链接被自动升级为 `https://` 报错（`ERR_BLOCKED_BY_CLIENT` / 证书无效）、代理拦截、旧链接 404 或反爬 403/521 时，**不得放弃或退回文字摘录**。
   - 按下文“拉取排障阶梯”依次排查参数、切换同级权威官源（如国务院公报、部委文告、最高法公报、交易所静态资源库），直至每个条目均实际落盘并通过内容校验。

4. **长文档“双轨原貌”归档**
   - 对数十至数百页的 IPO 法律意见书、问询回复、招股书或实务指引，须将**逐字节未修改的完整官方原件**归档至 `原始完整PDF原件/` 子目录；
   - 同时使用无损页面抽取脚本（[extract_pdf_pages.py](./scripts/extract_pdf_pages.py)）提取“第 1 页封面/抬头 + 相关论述原始页面”作为顶层速查底稿，严禁增删像素或添加自制封面。

5. **法条与引文逐字核验闭环**
   - 备忘录、法律意见书或附件表格中凡加双引号（“……”）的法条原文、监管回复或判例摘录，必须对照已拉取的本地官方底稿**逐字比对**（重点核查：官方全称是否带发文机关前缀、文号、印发/施行日期、条/款/项/目精确序号、引号内严禁混入律师自加的括号注解）。

6. **合规与反爬边界**
   - 严禁绕过或破解 CAPTCHA、人机校验、付费墙或权限控制。若某站点存在强人机验证或登录墙，应优先切换免验证的权威官方平替源（详见 [official-sources-catalog.md](./references/official-sources-catalog.md)）；确无公开替代源时，明确向用户说明阻断点，请用户在可见浏览器中人工完成后继续。

## Standard 5-Stage Workflow

### Stage 1：拆解检索清单与权威来源映射
1. 从委托背景或待核查文稿中列出全部检索对象，分为四类：**法律/行政法规**、**部委规章/规范性文件与监管问答**、**交易所公开信披案例（IPO法律意见书/问询回复）**、**司法判例与权威实务指引**。
2. 参照 [official-sources-catalog.md](./references/official-sources-catalog.md)，为每一项锁定首选权威官源（及至少 1 个同级备用官源），同时核查法规最新修订/废止状态。

### Stage 2：拉取官方原件与原生网页打印 PDF
使用配套脚本 [fetch_official_source.py](./scripts/fetch_official_source.py) 执行拉取（支持单条及 JSON 批量清单）：

- **直接下载官方原件 PDF/DOCX**（优先选用，如交易所静态 PDF、财政部/国资委挂网附件）：
  ```bash
  python scripts/fetch_official_source.py download \
    --url "https://static.sse.com.cn/..." \
    --out "底稿目录/原始完整PDF原件/01_案例原件.pdf"
  ```
- **原生打印权威网页为 PDF**（自动关闭代理/扩展并禁用 Chrome HTTPS 自动升级，专治中文政务 `http://` 站点）：
  ```bash
  python scripts/fetch_official_source.py print \
    --url "http://www.sasac.gov.cn/..." \
    --out "底稿目录/01_中华人民共和国企业国有资产法（国务院国资委官网原页面）.pdf"
  ```
- **批量清单模式**：
  ```bash
  python scripts/fetch_official_source.py batch --manifest sources.json
  ```

### Stage 3：长文档无损抽取相关页面
对已落盘的完整官方 PDF，用 [extract_pdf_pages.py](./scripts/extract_pdf_pages.py) 按 1-indexed 页码无损抽取封面页与核心页，并将完整原件一并归档：

```bash
python scripts/extract_pdf_pages.py \
  --src "底稿目录/原始完整PDF原件/案例原件.pdf" \
  --pages "1,49-53" \
  --out "底稿目录/04_案例名称_交易所官源_补充法律意见书_原件第1页及第49-53页.pdf"
```

### Stage 4：自动化内容验真与视觉抽检
1. 运行底稿全目录校验，拦截空文件、假 PDF（HTML 404/403 伪装）、空白页或浏览器报错页：
   ```bash
   python scripts/fetch_official_source.py verify --dir "底稿目录"
   ```
2. 对首次拉取的新域名、扫描版 PDF 及关键页进行视觉抽检（确认正文完整渲染、无弹窗遮挡、无“加载中/404/拒绝访问”截断）。
3. 编写脚本或逐条核对交付法律文书中的所有法规全称、文号、生效日期及引号内原文，确保与本地官方底稿 100% 一致。

### Stage 5：规范归档与溯源总目录
按照 [workpaper-structure.md](./references/workpaper-structure.md) 组织底稿文件夹并生成《法律法规及市场案例原始文档溯源总目录》，逐项列明来源机构、真实 URL、本地底稿路径及页码锚点，便于合伙人复核与客户审计追溯。

## Troubleshooting Ladder（拉取排障阶梯）

当拉取权威网站失败时，按以下顺序逐级排障，切勿直接跳过：

1. **Chrome 打印 `http://` 政务网报 `ERR_BLOCKED_BY_CLIENT` 或空白页**
   - 根因：现代 Chrome/Edge 默认开启 HTTPS-First / 自动 HTTPS 升级，或受本机代理/浏览器扩展干扰。
   - 解法：`fetch_official_source.py print` 默认已注入 `--no-proxy-server --disable-extensions --disable-features=HttpsUpgrades,HttpsFirstBalancedModeAutoEnable,HttpsFirstModeV2ForEngagedSites` 及隔离临时 `--user-data-dir`。若页面含动态 JS 渲染，增加 `--virtual-time-budget 25000`。
2. **部委站内旧链接 404 / 栏目改版**
   - 切换同级官方镜像源：优先查**中国政府网国务院公报**（`www.gov.cn/gongbao`）、**中国政府网政策文件库**（`www.gov.cn/zhengce/zhengceku`）、**国家法律法规数据库**（`flk.npc.gov.cn`）、**最高人民法院公报**（`gongbao.court.gov.cn`）或**财政部文告/部委公告栏**。
3. **直链下载返回 HTML 登录页/反爬页（魔数非 `%PDF-` / `PK`）**
   - 补充合法 `Referer`（对应交易所或部委详情页 URL）；对于深交所/上交所公告，优先定位官方静态 CDN 直链（`static.sse.com.cn` / `reportdocs.static.szse.cn` / `static.cninfo.com.cn`）。
4. **遇强制验证码或登录墙**
   - 严禁绕过；切换无验证官方平替源（如用最高法公报或律所官方公开完整 PDF 实务指引佐证裁判要旨）；如确无替代，暂停并向用户明确报告阻断页面。

## Gotchas

- **发文机关前缀陷阱**：很多部委通知正文标题本身**不含**部委名称（如财金〔2014〕31号、财金〔2016〕122号原文标题以“关于……”开头），但少数文件标题本身**含**部委名称（如财金〔2011〕59号原文标题为《财政部关于……》）。必须以官方原页面标题为准确定书名号位置。
- **印发日期 ≠ 发布日期 ≠ 施行日期**：官网“发布时间”常晚于落款印发日期数日至数月（如国资发产权规〔2025〕17号落款 2025年2月18日印发并自印发之日起施行，官网发布时间为 2025年3月3日）。引用施行日期必须核对末条生效条款与落款日期。
- **保留原生打印页眉页脚**：使用 Chrome Headless 打印网页底稿时，**不要**隐藏页眉页脚，让浏览器自动保留真实 URL 与打印时间戳，可显著提升底稿证明力。
- **PowerShell 编码与参数转义**：在 Windows PowerShell 5.1 下优先通过 `scripts/` 下的 Python 脚本及 UTF-8 JSON 清单执行，避免内联命令行转义破坏中文文件名或 URL 查询参数。
