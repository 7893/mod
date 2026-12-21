# MOD 当前状态

更新日期：2026-12-21
状态：现行事实入口
适用范围：当前运行、数据、功能、质量、安全状态与操作边界

本文是项目当前事实入口。历史多 Agent 协作状态机（调度器、agent 定义、任务与交接文件）退出运行后，
已于 2026-09-17 经授权删除；其演进事实由 Git 和冻结历史文档保留，不再驱动开发流程。

2026-12-21 安全、类型门禁与模块收敛加固（本地验证，未改动生产服务与演示数据）：
- **前端依赖漏洞清零**：在 `frontend/pnpm-workspace.yaml` 增加/上调传递依赖覆盖（`cross-spawn >= 7.1.1`、`minimatch >= 11.0.12`、`semver >= 7.8.6`、`ws >= 8.23.0`）并刷新 `frontend/pnpm-lock.yaml`，`pnpm audit` 清零全部已知安全告警。
- **Cloudflare Worker 纳入质量门禁**：为 `workers/mod-browser` 补充严格 `tsconfig.json`、Node 原生单元测试（覆盖 `/health`、Bearer 鉴权、`ALLOWED_HOSTS` 白名单、视口钳位与异常处理），更新 `wrangler.jsonc` 的 `compatibility_date` 至 `2026-12-21`，并在 `Makefile` 新增 `worker-check` 接入 `make check`。
- **前后端静态类型收紧**：前端开启 `noUnusedLocals`、`noUnusedParameters`、`tsconfig.node.json` 严格模式（纳入 `playwright.config.ts`），移除 `eslint.config.js` 对 `@typescript-eslint/no-explicit-any` 的全局豁免并为全部 ECharts formatter 回调补充强类型；后端引入 `ty==1.5.0` 纳入 `make backend-check`，修复全部 26 处类型与空值边界隐患（含 `Decimal` 求和初值与 `SimulatorRuntimeService` 分支类型收窄）。
- **超长 Python 模块按职责拆分**：将 6 个超 600 行模块拆分为内聚子模块并保持原模块对外导出 100% 兼容（`simulation/runtime_service.py` 拆出 `runtime_guards.py` 与 `runtime_state.py`，`simulation/construction_models.py` 拆出 `construction_validators.py`，`simulation/construction_writer.py` 拆出 `construction_backup.py`，`backend/app/integrations/heatwave_ml.py` 拆出 `heatwave_ml_ops.py`，`backend/app/services/dashboard.py` 拆出 `dashboard_helpers.py`，`backend/app/api.py` 拆出 `governance_routes.py`），全仓所有源码文件均回落至 600 行以内。
- **工具链与容器细节对齐**：同步 `.tool-versions`、`.python-version`、`Dockerfile`、`quality.yml`、`README.md` 与 `CONTRIBUTING.md` 至 Node `26.15.1`、pnpm `12.30.1`、Python `3.13.18`、uv `0.14.0`；`Dockerfile` 内置 Nginx 补齐 `X-Content-Type-Options`、`X-Frame-Options` 与 `Referrer-Policy` 安全响应头。

2026-11-22 安全与稳定性审计修复（本地验证并推送主线，未改动生产服务）：
- **依赖漏洞清零**：升级 `backend/uv.lock`（`certifi` 2026.11.20、`filelock` 4.3.0、`virtualenv` 21.15.12）与 `frontend`（`happy-dom` 21.0.4、`vite` 7.3.8、`vitest` 5.1.1 及 `pnpm-workspace.yaml` 传递依赖安全覆盖），清零全部 Dependabot 安全告警。
- **截图代理与网关加固**：`workers/mod-browser/src/index.ts` 强制 Bearer Token 常时校验（`MOD_BROWSER_TOKEN`）、`https:` 与 `ALLOWED_HOSTS` 白名单及视口尺寸钳位；`deploy/nginx/conf.d/mod_ratelimit.conf` 改用受信任 realip 还原后的 `$binary_remote_addr`（取代可伪造的最左 `X-Forwarded-For`），`deploy/nginx/mod.conf.example` 移除已退役的 `/(dispatch|enrich)$` 写入路由并在所有含 `add_header` 的 `location` 补齐 HSTS / `X-Content-Type-Options` / `X-Frame-Options` 安全头。
- **后端快照、权限隔离与稳定性**：`build_dashboard_snapshot` 不再静默吞掉真库查询异常冒充 `live` 覆盖健康缓存；`scripts/project/run_unified.py` 修正环境变量优先级使独立服务 env 文件覆盖继承的 `EnvironmentFile`（保留读写账号隔离且维持显式演示模式权威）；`simulation/runtime_service.py` 在 `prune_outbox_deferred` 删除行后显式提交并将 `MOD_CF_AI_ENABLED` 默认值收敛为 `false`；`/api/governance/issues` 增加分页边界校验；`LiveProjectionBroker._read` 使用 `asyncio.shield` 防止单客户端断开取消共享读取，且关闭实时投影时 `/api/live-projection/events` 返回 `204 No Content` 并通知前端停止重连；`get_ai_quota_status` 改用 `Asia/Hong_Kong` 业务日与 `QuotaWatchdog` 对齐。
- **前端、容器与 CI 收敛**：`frontend/index.html` 移除无条件 `upgrade-insecure-requests` 以保障本地 HTTP Docker 演示；ECharts 自定义 Tooltip 统一通过 `escapeHtml` 转义动态字符串；`Dockerfile` 运行阶段补齐 `fallback-snapshot.json`，移除无引用的 `frontend/d-diff-latest.png` 与死文件 `backend/app/v2-sim-snapshot.json`；`.github/workflows/quality.yml` 收敛 `push` 至 `main` 并配置 `concurrency`。
- 以上规则取代下文 KI-078 中关于 `X-Forwarded-For` 最左 IP 提取与 `mod_write_limit` 写入路由的旧描述；历史记录保留。

2026-10-08 HeatWave 卸载与云端入口停用：
经所有者针对本次操作明确授权，仅对生产 `mod` 库的 12 张已加载表逐张执行 `SECONDARY_UNLOAD`。
验收时 MOD 加载数为零，43 张源 InnoDB 表保留；未执行业务记录删除、模型卸载或账号变更。
其他库的一张加载表及状态未变，共享 HeatWave 节点保留，MODO 服务状态与进程未变。
数据库自身 `rapid_self_load_enabled` 已为 OFF，本次未改全局变量、二级引擎定义或其他库。
MOD 服务、模拟器、自动加载与重训任务保持停用；已验收演示包无变化。
MOD 专属 CloudFront 分发仅将 `Enabled` 改为 false，已完成边缘传播（`Deployed`）；
分发及其余配置保留，另一个分发配置完整比对未变。未删除分发、证书或其他云资源。
所有者另行授权仅删除 MOD 公开域名的解析，其他解析必须保持原状。
该解析位于 GCP Cloud DNS；现有 gcloud 与应用默认凭据均要求重新认证，当前尚未删除记录。
恢复配置、精确目标、执行与验收证据只留在 JPA 受限临时目录；此记录不含域名、真实 IP 或凭据。
以下同日“未执行内存卸载”属于本次授权前的历史状态，已被本条取代；生产数据保留方案仍有效。

2026-10-08 GitHub 签名验证修复：
经所有者明确授权，六个新增工作提交改用账号关联的 GitHub 隐私 noreply 邮箱重新签名，
GitHub 逐个返回 `verified: true`、`reason: valid`。每个提交的文件树、原提交说明及日期保持不变，
完整提交检查逐个通过；仅签名、邮箱与父提交引用改变，旧新 SHA 见 [签名修复映射](../archive/signature-commit-map.json)。
主线通过精确旧 SHA 租约更新，两个既有标签未改；分支保护已全部恢复，签名要求始终保持启用。
GitHub Secrets 保留，生产环境未改。后续工作提交继续使用此隐私邮箱和本地归档签名密钥。
下述 `no_user` 与匿名示例邮箱限制是修复前的历史事实，已被本条取代。

2026-10-08 所有者明确保留生产数据：
取消源库删除提议，生产 `mod` 库、全部记录、账号、模型及部署文件保留备用。
模拟器保持停止；MOD HeatWave 自动加载与模型重训定时器保持禁用。
本次未执行 HeatWave 已加载表的内存卸载，也不停止 MODO 使用的共享 MySQL/HeatWave。
GitHub 中已验收的全量演示包继续保留。恢复模拟器、加载或训练须另有明确操作授权。
下述源库删除授权边界是历史约束，不代表仍有待执行的删除计划。

2026-10-07 MOD 生产停用（服务与站点已关闭，源库保留）：
经所有者针对本次操作授权，`mod.service` 及三个 MOD 定时器已停止并禁用，
配套 oneshot 无运行进程，统一服务进程组为空，回环端口 8100 无监听。
MOD 专属 Nginx 普通配置文件已移出启用目录并完整保留，配置校验与共享 Nginx 重载通过；
旧主机名不再由源站提供应用，公网读取也未取得应用成功响应。
MODO 服务主 PID 未变化、监听连接正常，未修改其服务、入口或业务库。
两项目使用同一 MySQL 主机、不同业务库；本次没有停止共享 MySQL/HeatWave，也没有删源数据。
停用后只读一致性快照核验已完成：每批 25,000 行读取全部 43 表、47,551,621 行，
逐表行数、逻辑摘要及表结构全部与 GitHub 演示包一致，环境信息处理仍为七处；无需重导或重压缩。
此前核验期间记录（已被上述完整结果取代）：已启动分批比对，完整结果尚未确认，不据此授权删库。
管理员只读元数据核对未发现其他库以外键或视图引用 MOD 库，目标库没有启用的数据库事件。
当前源数据未删除；任何删库、账号或模型清理仍须单独核验影响范围并取得明确授权。
回滚配置和受限证据只保存在 JPA 临时目录，不进入 Git；生产部署文件与 GitHub Secrets 保留。
所有者明确不提交 GitHub Support 申请，接受旧提交仍可按 SHA 读取的残留；申请草稿未发送。
以下同日“生产未停用”说明记录之前的阶段，已被本条取代。

2026-10-07 GitHub 备份迁移（已同步，生产未停用）：
经所有者授权，`main` 与两个现有标签已原子替换为清理后的历史；分支保护全部恢复。
全新远端克隆核验 594 个跟踪文件与本地一致，393 个提交、两个标签及 9 个数据包文件通过；
43 表、47,551,621 行的包摘要无变化，可达历史文本敏感项扫描为零，私有 env 与签名私钥不在仓库。
76 次旧 Actions 运行及日志、两个旧构件已清理；两个无附件 Release 保留。
四项部署 Secrets 按所有者要求保留备用，未读取或导出值；当前主线工作流只有质量检查，无部署作业。
归档签名公钥已登记到 GitHub；两个新增归档提交的本地签名有效，
但匿名示例邮箱不能关联 GitHub 账户，远端签名状态为 `no_user`，不能声称 GitHub Verified。
旧提交缓存清理尚须 GitHub Support 受理，不能以强推代替；生产服务与源数据库尚未停用。
以下同日“未推送”段落记录迁移之前的本地阶段，不再代表当前 GitHub 状态。

2026-10-07 所有者授权的本地归档隐私整理：
47 份公开文档中的主机路径已改为角色参数，并同步历史公开副本的完整性清单；
受限原件、冻结业务记录、私有 env 文件及全部演示数据字节保持不变。
全部本地分支、标签和远程跟踪引用使用脱敏后的 391 个历史提交，保留日期、顺序与拓扑，
提交身份统一为示例归档身份；21 条含邮箱的提交说明已处理。384 个失效旧签名按授权移除。
历史中的真实 IP、生产域名、云资源标识和主机路径文本复核通过；
35 个历史 PNG 无文本/EXIF 元数据，17 个当前截图与 18 个历史截图的 OCR 未检出基础设施信息。
旧提交编号与新编号的对应保留在 [提交映射](../archive/history-commit-map.json)，用于追溯历史引用。
此后新增工作提交要求签名，采用不超过七个单词的英语；发布身份不携带个人姓名或邮箱。
签名归档提交 `cedb39e` 已通过本地 SSH 签名核验；归档专用私钥只保存在未跟踪的 Git 内部目录。
本轮完整质量检查通过：后端 289、前端 169、项目脚本 54 项；普通环境跳过可选 Arrow。
API 测试在沙箱内等待，停止该次本地检查后在沙箱外重新执行全部检查通过，未跳过或放宽测试。
本轮仅在 JPA 本地整理，未推送；GitHub 现存旧历史和生产状态不因此改变。

2026-10-07 通用演示部署整理（本地完成，未发布）：
CI 仅执行质量检查，已从本地 workflow 移除自动部署作业；远程 GitHub 尚未更新。
服务与 Nginx 使用显式参数生成模板；手动发布必须指定目标并使用 --apply，且不启用定时器。
演示 API 必须使用独立 URL，MySQL 会话只读；演示模式禁止模拟器写入、训练与外部 AI。
Docker Compose 使用独立 MySQL 8.4.11、全量初始化和只读 API 的启动顺序，不映射数据库端口。
完整 make check 通过：后端 289、前端 169、项目脚本 51 项；普通系统 Python 跳过可选 Arrow，
使用 demo 依赖补跑全部 51 项，无跳过。systemd 的演示启动参数和后台任务条件不受旧 env 文件覆盖。
最后模板补强后文档与脚本检查再次通过；Compose 配置校验及 Nginx 临时配置校验通过
（本机非特权测试端口，仅 nginx -t，未启动服务）。容器镜像实际构建、MySQL 容器全量启动未验收。
现有演示数据、Git 历史、冻结资料及生产资源未修改；9 个数据包文件的大小与摘要再次核验通过。
本轮未提交、推送、部署或启停生产；Git 历史与冻结资料中的环境信息仍须另行整理。

2026-10-07 全量模拟演示包建设（本地完成，未发布）：
所有者要求保留业务库全部模拟记录，仅脱敏真实环境信息；取消抽样、重编号、金额转换及未来快照过滤。
只读一致性快照全量导出已完成：43 表、47,551,621 行；初版约 561 MiB、53 卷，
全部解压行数、逻辑摘要及环境信息扫描已通过，仅 7 处真实环境文本被处理。
按所有者追加要求，本地已改用无损列式编码加 XZ 9e / 512 MiB 字典极限压缩，
先完成 4 个 95 MiB 上限的共享分卷并通过全量恢复核验，随后按所有者要求消除文件体积警告，
重新切为 7 个数据分卷：前六卷各 49.5 MB（49,500,000 字节），末卷约 27.18 MB；连同 schema/manifest 共 9 文件，
总计 324,335,667 字节（约 309.3 MiB），较初版减少约 44.85%。新增可选 demo 依赖。
重切前后完整容器与 43 个独立压缩流的字节摘要一致，逻辑数据及极限压缩参数不变。
最终包全部解压记录的行数、逻辑摘要及环境信息扫描通过；本地隔离 MariaDB 恢复全部记录，
43 表逐行摘要、20 外键、10 个冷启动演示读取接口均通过。MariaDB 验证不替代 MySQL 8 / HeatWave 验收，
其后台 max_execution_time 会话参数不兼容；测试使用冷缓存读取真实恢复库，未放宽生产超时保护。
完整 make check 通过（后端 284、前端 169、项目脚本 45 项，其中可选 Arrow 测试普通环境跳过）；
另以 demo 依赖执行极限包专项 10 项测试全部通过。临时库占用 /tmp 后，检查改用 /var/tmp 保留空间门槛。
后台快照仅在显式 HeatWave 开关开启时设置 RAPID，模型查询改用当前数据库，演示接口标记冻结实验来源。
未推送、部署、修改生产配置、启停服务或停用源数据库。
详见 [全量演示数据规范](development/DEMO-DATA.md)。

2026-10-03 本地工具链验证补充（取代下方尚未验收的阶段状态，历史记录保留）：
经审查重新登记本机 harness 检查清单，工具链/文档检查与完整 `make check` 通过：
后端 284 项测试、前端 169 项测试、35 项项目脚本测试，以及 lint、类型检查、构建和文档治理门禁通过。
README 与贡献指南的开发前置版本同步到 Python 3.13.16、pnpm 12.8.1、uv 0.12.22。
本轮范围为本地验证与签名提交，未推送、部署或操作生产数据库。

2026-10-02 本地工具链补丁迁移（取代下方旧开发版本记录，历史正文保留）：
当前使用 Python 3.13.16、Node.js 26.10.0、pnpm 12.8.1、uv 0.12.22；
本地版本声明、前端包管理器锁定、CI 与 Docker 构建版本已同步。后端虚拟环境已迁移，已安装依赖版本保持不变。
两项工具链一致性测试、虚拟环境依赖检查及 `uv lock --check --offline` 通过；
前端业务依赖锁定内容未变。harness 检查清单尚未获本机批准，未执行完整项目验收。
本次未提交、推送、部署或重启服务。Python 最低兼容要求仍为 `>=3.13.15,<3.14`。

2026-09-26 workflow 恢复补充（取代下方手动部署要求）：用户要求沿用原有 workflow，
恢复 `main` push 或手动运行 Quality gates 后、检查通过即执行部署作业。
环境与依赖修复保持不变；本条记录触发规则恢复，实际部署结果以 Actions 为准。

2026-09-26 环境与检查发布补充（取代下文旧开发版本及 push 自动部署描述）：
本地与公开配置统一采用 Python 3.13.15、Node.js 26.10.0、pnpm 12.6.0、uv 0.12.5；
Python 约束、锁文件、Docker 构建配置与 CI 同步。push/PR 仅运行检查；
生产部署须手动运行 Quality gates 并显式选择 deploy。本项未部署生产。
文档检查调用隔离 Git hook 继承的仓库路径，保证 linked worktree 中也能解析 Lychee 固定版本。

## 2026-09-25 Python 工具链对齐 jpa（历史记录，发布状态见上方 2026-09-26 补充）

- Python 开发版本与 CI 固定为 3.13.15，项目要求为 `>=3.13.15,<3.14`，Ruff 目标为 `py313`。
- Docker Python 基础镜像对齐为 `python:3.13.15-slim`，uv 固定为 0.12.5；Node 26.10.0 / pnpm 12.6.0 保持不变。
- 本次仅修改本地配置，未修改远端主机运行时、未推送或部署；容器实际构建仍需另行验证。

## 2026-09-23 Node 26 与 pnpm 12 工具链统一（已部署）

- 2026-09-24 本地补充修复（尚未提交或部署）：Dockerfile 前端构建阶段从遗留的 Node 22 / pnpm 11
  对齐为 `node:26.10.0-alpine` / pnpm 12.6.0，使用 npm 显式安装 pnpm，不依赖镜像预装 Corepack。
  可移植性回归测试新增 Dockerfile 与 `.tool-versions` 的一致性断言。当前开发机未安装 Docker，
  完整容器构建尚未验证；既有生产发布状态不因本地修改而改变。
- 同日 Docker 静态复核补充（尚未提交或部署）：新增 `.dockerignore`，只纳入应用构建输入并排除
  本地依赖、环境配置、私有地图目录和构建产物；安装前复制 `pnpm-workspace.yaml`，保留 esbuild
  构建许可。容器移除 Debian 默认 Nginx 站点，将 MOD 配置声明为默认站点，并在镜像构建时执行
  `nginx -t`。已补充回归断言；按 Owner 要求本轮仅文件级复核，未运行测试或实际镜像构建。
- 随后 Owner 授权提交、推送与部署：提交前完整 `make check` 已通过（后端 284 项、前端 169 项、
  项目脚本 35 项，含 Docker 配置回归断言）。继续沿用现有 Actions 非容器发布流程，不安装 Docker，
  不构建或启动容器；镜像实际构建仍未验收。发布结果以本次提交的 Actions 记录和线上探针为准。
- 项目所有者决定采用 Node.js 26.10.0 与 pnpm 12.6.0；Node 26 在实施日仍处于 Current 阶段，尚未进入
  LTS，项目通过全量质量门和 CI 验证承担该前沿版本选择。
- 仓库通过根目录 `.tool-versions` 精确固定 Node.js 与 pnpm；前端 `package.json` 同步声明
  `engines.node`、`engines.pnpm`、`packageManager: pnpm@12.6.0` 与 Node 26 类型定义，使本地、CI 和包管理器
  约束一致。
- 质量、部署与变更日志工作流统一从 `.tool-versions` 读取 Node，并升级到内部原生使用 Node 24 的稳定
  Actions 版本；不再依赖 GitHub Runner 强制兼容执行声明 Node 20 的旧 Action。
- `scripts/project/tests/test_portability_contracts.py` 阻断 Node、pnpm 与工作流 Action 版本再次漂移。
- 签名提交 `f337b98` 经 GitHub Actions 运行 `35850796848` 完成质量门与 USA 自动部署；工作流未再产生
  Node 20 Action 运行时告警，仅保留 GitHub Runner 的 Ubuntu 26 迁移通知。
- 关联问题：[KI-106](issues/KI-106-Node工具链版本漂移与Actions旧运行时告警.md)。

## 2026-09-23 中国地图数据隔离与第三方声明

- 已移除 `china-geojson` 依赖和构建期静态导入；仓库、依赖锁及默认构建均不再包含或自动下载中国地图
  几何数据。
- 地图仅在部署者设置 `VITE_CHINA_MAP_GEOJSON_URL` 后按需加载，并校验数据必须是包含命名要素的 GeoJSON
  `FeatureCollection`；未配置、加载失败或格式不合格时诚实显示不可用状态，不启用隐藏兜底。
- 项目所有者明确决定，自有的非商业学习研究生产部署继续使用历史 `china-geojson@1.0.0` 地图；该文件
  仅保存于 USA 部署机的 `frontend/shared/`，发布时复制到不可变前端 release，不进入公开仓库或默认构建。
  生产发布在目标主机已配置时强制要求 `VITE_CHINA_MAP_GEOJSON_URL`，缺失即阻断，避免自有部署再次丢图。
- 外部地图的来源、授权、行政区划现势性、审图要求与发布合规由部署者独立负责；MOD 只提供渲染、业务数据
  叠加和交互能力。Apache ECharts 的 Apache-2.0 与上游 NOTICE 已记录在 `THIRD_PARTY_NOTICES.md`。

## 2026-09-23 HeatWave SHAP 预生成方案（2026-09-24 验收完成，KI-107 DONE）

- [KI-107](issues/KI-107-HeatWave原生SHAP权限边界与预生成缺口.md) 采用“管理员后台预计算、API 只读消费”路线：
  每日重训任务以最多 10 行小批次执行 `ML_EXPLAIN_TABLE`，全量校验后原子切换解释表，
  并保留上一版回滚快照。
- API 实现已移除请求内 `sys.ML_EXPLAIN_ROW` 调用，只读取 `mod.ml_risk_explanation`；
  只有特征指纹和模型训练时间同时匹配才标记 `HEATWAVE_SHAP`，快照缺失、无效或过期时仍诚实降级为
  `RULE_BASED`。未向 API 数据库账号新增任何权限。
- 签名提交 `c58775f` 经 GitHub Actions 运行 `35867791872` 完成质量门与 USA 自动部署，生产 release 为
  `20260923-133434`；API、HeatWave 12/12、重训练 timer 与 `mod.service` 验收正常。
- `mod-ml-retrain.service` 已安装到生产 systemd，实际 `TimeoutStartUSec=3h`。
- Owner 授权的生产探针已验证 10 行 `ML_EXPLAIN_TABLE` 在 18.4 秒内生成 10 行有效归因，临时表残留为 0。
  全量 3,207 行预计约 321 批、98 分钟。
- Owner 授权的首轮生产生成于 21:44:42 至 23:25:24 完成，实际用时约 100 分 42 秒：3,207 行、
  321 批全部通过归因、指纹与模型时间戳校验后原子发布；候选/输入/输出工作表、advisory lock 与临时
  脚本均已清理。API 抽查返回 `HEATWAVE_SHAP`，`mod_readonly` 仍只有只读授权；长任务期间按设计
  延后的大屏快照已恢复为 `live/ok`。
- 2026-09-24 00:00 定时重训闭环在 01:46:11 成功结束：特征/当前解释增至 3,208 行，首轮 3,207 行
  完整保留为 `ml_risk_explanation_previous`，分类独立测试准确率 80.84%，回归独立测试 R² 0.8593；
  服务退出码 0，工作表和锁均已清理。验收同时发现解释表 `DATETIME(6)` 保存微秒、模型元数据
  `DATETIME` 只保存秒，导致 3,208 行被严格时间匹配拒绝并诚实降级为 `RULE_BASED`。本地已统一按
  秒精度写入和比较，26 项定向测试通过；该修复尚未提交、发布，生产数据库未做补写。
- 上述时间精度缺陷已于 2026-09-24 随签名提交 `37ef6ff` 经 Actions `35917950401` 修复部署，
  release 为 `20260923-204629`。全表按秒匹配错配为 0，API 抽查恢复 `HEATWAVE_SHAP`，大屏
  `live/ok`、HeatWave 12/12、模拟器与定时任务正常；账号保持只读。KI-107 已关闭，previous 的
  3,207 行保留及完整性已核验，未进行生产反向切换演练，也不代表旧模型与旧特征的完整恢复。

## 2026-09-21 AI 可靠性修正（已部署，SHAP 权限边界待处理）

- HeatWave 单单位风险解释改为向 `sys.ML_EXPLAIN_ROW` 显式传入 JSON，并设置 10 秒单语句上限；成功的
  SHAP 结果按特征值缓存 15 分钟，失败仍诚实降级为 `RULE_BASED`，日志只记录异常类型与数据库错误码。
- 每日 AutoML 重训使用 MySQL advisory lock `mod_ml_retrain` 防止重叠执行；大屏后台快照发现该锁被占用时
  保留上一份可用快照并将刷新状态标记为 `deferred/ml_retrain`，不再与训练任务争抢 HeatWave 后超时降级。
- F 屏配额胶囊与治理工单抽屉明确标注 3,000 Neurons 是“治理 AI 项目预算”，不再承诺 `$0.00` 或把它
  表述为 Cloudflare 账户账单上限；每日简报的进程内 20 次尝试限制仍是另一套独立门禁。
- 后端测试默认关闭启动期真实数据库探针与快照预热，并显式覆盖端点数据库依赖；生产默认行为不变。
  新增重训锁、快照延后、SHAP 参数/缓存和配额语义回归测试。提交 `0ab488a` 已通过 GitHub Actions
  质量门并部署。生产原生 SHAP 仍因 API 只读账号缺少 `sys.ML_EXPLAIN_ROW` 执行权限而诚实降级为
  `RULE_BASED`（数据库错误码 1370）；授予数据库例程权限属于独立生产变更，尚未执行。

## 2026-09-21 模拟器中国大陆节假日与调休日历

- 底层统一业务日历收录国务院办公厅公布的 2022—2026 年法定放假与周末调班日期，官方通知 URL
  与每年配置同文件保存，2026 年按国办发明电〔2025〕7 号完整配置。
- 2027—2030 年暂按 Owner 要求复制 2026 年的月/日标记，配置显式标记为 `provisional` 且记录模板年，
  避免被误认为官方安排；下一年度官方通知发布后应替换对应年度，而不是继续长期推算。
- 常驻模拟器事件吞吐、实时投影活动系数和治理状态机共用该日历：法定假日按低活跃日衰减，周末调班日
  按正常工作日运行；配置范围外安全退回普通周一至周五/周末规则。

## 现行架构

```text
访客 -> CloudFront(全球边缘, 带回源密钥) -> Nginx(校验密钥) / -> Vue 静态文件
                                                          -> /api/ -> FastAPI -> MySQL HeatWave（库 `mod`）
```

- 2026-09-11 恢复 USA 生产部署机与 JPA 专属开发机职责分离架构（ADR-0012）：
  - **JPA（开发工作区机）**：承载源码、Git 仓库、全套开发与测试工具链（`pytest`、`vitest`、`harness`）及本地 Osaka MySQL 开发测试库，负责通过 `publish.sh` 门禁执行远程构建发布。
  - **USA（纯生产部署机）**：承载生产运行环境，核心服务经轻量守护器统一归并为单一 `mod.service`（由 `scripts/project/run_unified.py` 同时拉起与托管 FastAPI 8100 端口与 `mod-simulator` 仿真引擎，支持一键热重载与崩溃自愈）与 MODO `modo.service`（统一托管 8000 端口与 `modo-ingest` 节点打卡），同子网局域网连接 US MySQL HeatWave（`10.0.x.x (内网地址，已脱敏)`，< 0.2ms 极速延迟），API 隔离使用 `mod_readonly` 账号。
- 访客入口经 **AWS CloudFront** 前置（隐藏源站，见下条"源站隐藏架构"）；DNS 托管在 **Google Cloud DNS**，
  站点主机名以指向 CloudFront 分发的 CNAME 记录对外解析，DNS 层查不到源站真实 IP。同时支持生产域名无缝跳转访问。具体域名、分发 ID、
  回源地址等见部署配置，不写入文档。
- 2026-09-11 规范与执行 Harness 升级：正式确立 `pi`（v0.85+）为统一执行底座；将长篇规约模块化解耦至 `.pi/skills/`；
  全仓确立 `mod_db_query` 免密只读查库标准及 `make pre-flight` 增量按需测试流水线。

## 当前数据规模（2026-09-11，KI-051 扩充与 KI-077 未来数据治理后）

经 KI-051（规模扩充）、KI-052（财务真实性）与 KI-077（未来数据清理与统计重算）后，全库规模与结构如下（拟真引擎生成，非真实业务数据）：

- **单位 `org_unit` 3,202 家**（在 2,000 基础上新增约 1,202 家）：状态自然分布（未启动/准备中/
  已具备双轨条件/双轨运行中/已上线/稳定运行，比例对齐存量），上线时间铺满 2023-08 至今，接续既有
  34 省 + 8 批次分层机制；新单位人员按省份分层配置。
- **人员 `sys_user` 41,098 人**：命名取自小说/影视/游戏正面或中性角色（排除负面人物）与扩充中文名库，
  重名率约 10%、知名角色名唯一、无不雅/谐音；每单位经办人齐备，无"无人经办"孤单据。
- **业务链规模（KI-077 清理与校准后）**：单据约 575 万、单据明细约 993 万、**会计凭证约 490 万**、
  凭证分录约 1,566 万、单据凭证关联约 490 万、集成结果约 481 万（成功 456 万）、双轨对账约 6,090 条（一致率约 96.1%）。
  时间分布 2023-08 至今日（2026-09-11），未来日期数据已全部清理，无单据或凭证时间跨越今日。
- **会计科目真实化（KI-052/KI-077）**：凭证分录由单一「银行存款/应付账款」重构为符合《企业会计准则》的
  多科目借贷（管理费用各明细/库存商品/在建工程/主营业务收入/固定资产清理/进项税/销项税等 15+ 科目），
  按单据类型与明细费用类别记账，含增值税进销项（招待费进项不抵扣、采购 13%、工程 9%、收入 6%）。
  **全库 490 万凭证借贷 0 不平、0 孤儿**（HeatWave 加速校验）。清理未来数据未破坏任何存量勾稽。
- **统计汇总与双轨核对治理（KI-077）**：`daily_stats` 累计汇总值已完成重算校准，彻底修复 KI-051 以来
  累计值落后历史断层；清理了 `dual_run_result` 中 2.6 万条跨越至 2027 年的未来对账数据，并在前后端
  查询中加入日期边界过滤；模拟器日配额熔断看门狗已重置恢复平稳运行（`RUNNING / SUCCESS`）。
- **作息节律（拟真引擎）**：核心工作时间 8:30-11:30 与 13:30-17:00，午休回落，提交时刻随机（非整点打卡）；
  早到/加班/周末/节假日加班为偶发且随机，不成固定规律；财务周期性高强度（月末结账、季度末、报税期）
  加班概率显著升高。中国大陆法定节假日与调班工作日以 `backend/app/business_calendar.py` 为唯一配置，
  由 `backend/app/live_projection/simulation_engine.py`（事件吞吐）和 `simulation/governance_state_machine.py`
  （治理推进节律）共同消费；`simulation/expense_playbook.py::_sample_worktime` 只负责日内时刻采样。
- HeatWave 列存对核心大表加速仍有效，容量健康（扩充后列存占用在 16GB 集群内）。
- **大屏面板真实性修正（KI-057）**：六屏面板全面复查后消除若干编造/硬编码兜底——C4 移除编造的
  上线率兜底（`|| 37.4`）、C1/C4 覆盖省份数改为按数据派生；F3 移除写死的过时批次假数字兜底，
  无真实规则告警时显示中性空态；E/F 屏困难户/合规风险不再用 `id % 7`/`id % 11`/`id <= 1000` 机械
  规则造标签，改为仅依据真实运行指标（凭证率、建设进度、期初数据、状态、真实 batchId）派生。
- **ML 特征表动态重建（KI-055）**：每日重训（`mod-ml-retrain`）流程首步已改为从当前业务表重建
  特征表（`ml_feat_risk` / `ml_feat_doc_delta`，`FROM org_unit` 无范围限制），使模型每次自动纳入
  当前全部单位与最新业务数据，不再训练冻结的历史特征。数据扩充后模型质量随真实全量数据提升
  （分类约 90%、回归 $R^2$ 约 0.88，真值以 `ml_model_metadata` 落库记录为准），评分覆盖当前全部单位。
- **批次映射对新增单位修正（KI-056）**：`dashboard.py` 与 `dashboard_sections.py` 的 `batch_mapped`
  原按旧 2000 家的 id 区间硬编码，导致 KI-051 新增单位（id > 2005）被 `ELSE 8` 全部错归第八批，
  C6 单位台账等面板出现"仅第八批有数据、省份筛选为空"。已修正为：存量单位（id ≤ 2005）保留原
  status+id 映射，新增单位直接采用 `org_unit.batch_id` 真实批次，双轨/第八批优先判定；修复后 C6
  八个批次与 34 省份均有数据。
- **全场景秒级响应 SLA 与台账筛选分页死锁治理（KI-059）**：
  - **B 屏台账区号规范化（方案 A）**：将建设进度下钻台账中原非连续的 `B-LEDGER`、`B-T1`、`B-T2` 规范化为连续顺延编号 **`B6`**（数据准备台账概览）、**`B7`**（单位建设与期初数据台账主表）、**`B8`**（台账变更审计留痕），与主屏 B1~B5 形成统一连续编号体系。
  - **前端台账交互闭环与筛选器治理**：
    - C6（`RolloutLedgerTable.vue`）和 B7（`ConstructionLedger.vue`）台账组件建立了筛选条件响应式重置闭环。切换批次、省份、状态或搜索关键字时，强制重置 `page.value = 1`；同时对 `totalPages` 设置安全边界钳位保护（`safePage`），彻底根除翻至高页码后切换筛选导致切片越界展示假性空白的交互缺陷。
    - 工具栏重构：B7 工具栏按标准层级调整为 `[搜索框 (支持单位名/联系人/省份/批次/编码/MOD-ID 及大小写宽容匹配)] -> [批次下拉] -> [省份下拉] -> [状态下拉] -> [重置按钮]`，移除 `flex-wrap` 消除折行被面板头部遮挡导致无法点击的选择器点击穿透缺陷。
    - 状态筛选动态计数与全生命周期补齐：状态下拉框重构为从 `store.entities` 动态派生带真实实体计数的选项列表（包含 `全部状态`、`未启动`、`准备中`、`建设中`、`双轨运行`、`已上线`），补齐类型系统与抽屉对 `未启动` 的支持；B5 饼图下钻使用独立的 `readinessStatus` 筛选，不再把数据准备状态错误映射成单位生命周期状态。
  - **大盘快照异步双缓冲与预热（SWR）**：改造快照缓存机制为 Stale-While-Revalidate（SWR）模式，消除 60s TTL 到期时同步穿透全库重新计算造成的 1.12s 阻塞；服务启动（lifespan）通过 `prewarm_snapshot()` 触发异步快照装载，前台 API 响应恒定控制在毫秒级（< 100ms），严格保障全场景 < 1.0s 的 SLA 红线。
  - **快照预热慢查询卡死与过期 fallback 修复（KI-061，DONE）**：
    - **日期锚点索引优化**：将 `LATEST_COMPLETED_DOCUMENT_DATE_SQL` 从全表扫描的 `MAX(DATE(submit_time))` 优化为索引友好的 `DATE(MAX(submit_time))`，借助 `idx_doc_submit_time` 消除 RAPID 587 万行全表聚合扫描，查询耗时由 >60 分钟降至 <1ms（实测 0.75ms）。
    - **SWR 状态机有界失败与熔断**：为后台快照构建独立连接增加会话级超时 `SET SESSION max_execution_time = 15000`，新增刷新超时（20s 自动释放重置）与失败退避（15s 防风暴重试）机制；使用 daemon 线程保障服务停止在 systemd 5 秒内退出。
    - **fallback 数据契约对齐**：补齐前后端 fallback 快照（`v2-sim-snapshot.json`）的 `rolloutTrend`、`operationsTrend` 及 `operations` 双轨明细字段（`dualRunConsistent`、`dualRunInconsistent`、`dualRunConsistencyPct`、`integrationSuccess`、`integrationFailed`），消除降级时 C3、D3、D6 面板假性空白。
    - **健康探针与发布门禁收紧**：`/api/health` 增加 `snapshot` 元数据（含 `source`、`status`、`last_refreshed_at`、`last_refresh_duration_ms`、`last_error`、`is_stale`、`consecutive_failures`）；`/api/dashboard/refresh-meta` 严格根据 `_snapshot_source` 真实返回 `data_version`（`live` 或 `frozen`）与 `status`（`ok` 或 `fallback`），禁止仅凭 DB 连接存在谎报 `live`；`publish.sh` 增加 C3/D3/D6 字段完整性发布门禁。
  - **前端零转圈策略（`stores/project.ts`）**：store 初始即用内置兜底快照（`data/fallback-snapshot.json`）预填 `snapshot`/`entities`，`loading` 初值为 `false`；`refresh()` 仅在「完全没有任何可展示数据」时才置 `loading`。因兜底数据恒存在，首屏与轮询刷新（含后端快照冷启动 >1s 的极端情形）都走静默替换，顶栏刷新指示与各屏内容区均不出现转圈/白屏。轮询刷新沿用 `silent=true`。六个屏幕（A~F）共享同一 store 快照渲染，切屏不重新请求、无独立整屏加载态；F 屏「每日简报」「风险解释」为局部按需小加载态，不影响整屏。
- **单位台账统一投影（2026-09-21，已部署）**：
  - `build_entities()` 产生的全景快照是单位台账唯一原始投影；前端 C5 与 B 屏完整台账均从 `store.entities`
    读取，共用 `useEntityLedger.ts` 的筛选与分页内核，不再为 C5 发起第二次单位列表请求。
  - 已删除 `useOrganizations.ts` 和后端 `query_entities_paginated()` 五表重算路径。`GET /api/organizations`
    仅作兼容接口，在同一快照投影上筛选、分页，不执行额外 SQL；展示端与 API 均不提供单位调态，
    权威状态只由后台业务/模拟进程推进并通过快照刷新进入前端。
  - 原 2026-09-14 的 C5 独立服务端分页路线已被本决策取代；原有降级能力不变，仍由全景快照统一切换 live/fallback。
- 数据库为托管 MySQL HeatWave（库 `mod`，Always Free 规格），连接主机、端口与凭据
  仅存于运行主机的本地环境文件，不写入版本库或文档。原运行环境的旧数据库实例已删除。
- 运行主机使用系统级 `mod.service` 统一托管 FastAPI 与模拟器子进程；FastAPI 监听
  `127.0.0.1:8100`，服务开机自启（enabled）。
- TLS 证书由 Google Trust Services 签发（acme.sh + Google Public CA EAB），acme.sh cron
  自动续期并重载 Nginx。
- MOD 不使用 Docker、DataEase、NocoDB 或 Cloudflare Worker 作为现行运行组件。
- 未接入现行链路的早期 Cloudflare Worker 原型，以及 DataEase/NocoDB Compose 实验配置，
  已于 2026-09-17 经授权从本地归档删除。
- 后端包含可选的 Cloudflare Workers AI REST 适配器，代码默认关闭（`MOD_CF_AI_ENABLED` 未设置时不启用）；
  当前生产实测状态为 `UNCONFIGURED`（未配置凭据，`/api/insights/status` 返回“未配置适配器”），
  即该适配器暂未实际提供文案摘要能力；接入需显式配置 `CLOUDFLARE_ACCOUNT_ID`/`CLOUDFLARE_API_TOKEN`；
  它不依赖已经删除的历史 Worker 原型。
- Cloudflare AI Gateway `mod-gateway` 已建立并配置为本项目 LLM 调用的统一入口（成本闸门）：
  缓存 TTL 3600 秒（相同请求命中缓存不消耗模型 token，实测 MISS→HIT 生效）、限流 100 次 / 60 秒（sliding）、
  日志开启。端点形如 `https://gateway.ai.cloudflare.com/v1/<account_id>/mod-gateway/workers-ai/<model>`；
  实测经网关调用 `@cf/meta/llama-3.1-8b-instruct` 链路通畅。凭据存于运行主机环境变量，不入库不入代码。
- 每日指挥部决策简报（KI-034 第二期）：后台服务 `mod-daily-briefing.timer`（HKT 00:30 触发）调用
  `scripts/kiro/run_daily_briefing.py`，读 dashboard overview 聚合指标经 `mod-gateway` 生成研判，写入
  `mod`.`daily_briefing` 表（一天一条，主键 briefing_date）。大屏 A 屏 A1 下方一行摘要横幅只读展示，
  点击进 F 屏；接口 `GET /api/insights/briefing`。LLM 降级时不写假简报。00:30 低频日报以
  `daily_stats` 的上一完整自然日为统计日，首页常显统计日期、悬停显示生成时点；实时日内量继续由权威快照与
  实时投影负责。读取端不会展示晚于上一完整自然日，或本地生成日期未晚于统计日期的旧口径记录。
- 时区契约：后端与 UTC 侧一律使用 UTC；面向用户的展示时区由 `MOD_DISPLAY_TIMEZONE` 决定，
  默认 `Asia/Hong_Kong`，唯一定义在 `backend/app/config.py`。快照 `meta.displayTimezone`、实时投影
  作息节律与前端时钟均派生自该来源，不得各自写死。已知偏差：`v2_connection` 的会话时区固定
  `+08:00`（见 `backend/app/db.py` 注释），调整属数据语义变更，需单独授权。

## 数据状态

- V2 冻结基线：17 张表、1,685,923 行、1,497 家单位。
- 2026-09-01 的增量导入记录：8,568,654 行。
- 2026-09-02 只读核验的 USA 合计：31,838,078 行、2,000 家单位，数据日期为 2027-02-28。
- 2026-09-04 存量数据合规治理（[KI-017](issues/KI-017-存量数据清洗与主数据重整.md) 完成）：
  - 状态值污染清理：清洗 2,304,245 笔 `business_document.status` 尾部回车符，合并为干净“处理完成”；
  - 时间逆序修正：修正 344,898 笔 `approve_time < submit_time` 业务单据；
  - 孤儿凭证清理：倒序批次删除 11,144 张无关联单据凭证及 10,556 笔关联集成记录，凭证总数收敛为 1,469,547，0 孤儿、0 断键；
  - 主数据（人员）分层重整与引用闭环：`sys_user` 按体量分层扩充至 26,713 人（大单位 30~48 人、中等 14~24 人、小单位 3~5 人，均值 13.4 人/单位）；角色分化为 2,000 财务总监、2,000 项目经理、6,350 经办人、16,363 普通用户，清除所有 `\r`；修复 12,351 笔单据占位符经办人，单据经办人 100% 命中本单位名录；连带重算 4,730 场培训数据与准备度指标；`daily_stats` 实时同步对齐。
- `artifacts/v2-sim-data/` 是冻结基线，不得修改或重复导入。
- 本地 `artifacts/v2-sim-data-inc/` 增量 CSV 已退役清理；现行运行只读取 MySQL，数据库为当前事实源，不再保留该批文件的本地精确重放能力。

## 功能状态

- 源站隐藏架构（AWS CloudFront 前置，隐藏源站 IP）：
  - 访客经 Google Cloud DNS CNAME → CloudFront 分发 → 回源到一个隐蔽回源域名（DNS-only，指向源站），回源协议 https-only。
    （具体站点域名、分发 ID、回源域名、源站 IP 均见部署配置，不入文档。）
  - **回源密钥防绕过**：CloudFront 回源时注入一个自定义密钥头；源站 Nginx 校验该头，
    无正确密钥的请求（即绕过 CloudFront 直连源站 IP 或回源域名）一律 403。密钥值只存源站 Nginx 与 CloudFront 配置，不入库不入代码。
  - 效果：对站点主机名做 DNS 查询只见 CloudFront 的 IP、查不到源站；直连源站 IP / 回源域名均被 403；仅 CloudFront 回源可达。
  - 证书：viewer 侧用 us-east-1 的 ACM 证书（CloudFront 强制证书位于 us-east-1）；缓存策略 CachingDisabled
    （大屏数据动态 + SSE 实时，全站不缓存以保证正确性）；SSE 实时投影经 CloudFront 实测正常（回源超时 60s + 转发 Host 头）。
  - DNS 托管于 Google Cloud DNS（zone `fumingname`），CNAME 记录平稳指向 CloudFront 分发，解析延迟低且具备 Google 全球 Anycast 稳定性。
- DNS 安全：CNAME 经 Google Cloud DNS 权威托管，CloudFront 全球边缘 HTTPS/TLS 1.3 终结，结合源站 Nginx 自定义回源 Secret 头校验，防 DNS 劫持与源站探测。
- 反检索/反抓取（内部交流系统，谢绝一切采集）：三层防护叠加——`robots.txt`（`Disallow: /` 且显式点名 GPTBot/ClaudeBot/
  PerplexityBot/Google-Extended/Baiduspider 等 AI 与搜索爬虫）、HTML `<meta robots/googlebot/bingbot noindex,nofollow,noarchive,nosnippet,noimageindex>`、
  HTTP 响应头 `X-Robots-Tag` 同值；并在 Nginx 层按 `User-Agent` **硬拦截** AI/检索爬虫直接返回 403（不返回任何内容），
  正常访客不受影响。robots/meta 为君子协定，Nginx UA 拦截为强制层。
- 六屏驾驶舱、只读 `/api`、34 省地图和无刷新轮询已经实现。
- 大屏中央主标题与浏览器 `<title>` 统一为「业务系统建设推广大屏演示」（`App.vue` 顶栏 `header-main-title` 与 `frontend/index.html`）。
- 前端路由采用 hash 模式（`createWebHashHistory`），URL 形如 `https://<域名>/#/a`；刷新任意屏不依赖
  服务器 fallback、永不 404。菜单从左到右严格 A→B→C→D→E→F（/d=业务运营 OperationsView、/f=风险预警 InsightsView），
  路由/组件/zone/标签/跳转全对齐。
- 浏览器全屏模式保留顶部六屏导航、在线状态、时钟、刷新与退出全屏控制；内容画布继续按导航下方
  `command-main` 的真实尺寸等比缩放，并采用水平居中、顶部锚定；宽高比不一致产生的余量留在底部，
  不再隐藏菜单、按整块物理屏幕高度覆盖导航空间或在标题栏下留出大块空白。
- 驾驶舱实时投影从 MySQL 事务性 `sim_event_outbox` 只读续播；业务数据与事件在同一事务提交，
  多个 API 实例各自读取同一持久序列，保留范围内支持 `Last-Event-ID` 续播与缺口重置。数据库快照仍是
  累计数字唯一事实源，前端会话脉搏不与快照相加，具体边界见 `development/LIVE-PROJECTION.md`。
- 拟真引擎第一步（技术验证载体）已收敛至顶层 `simulation/`：实现费用报销剧本（`ExpensePlaybook`）多表完整足迹生成与安全写库器（`SimulationWriter`），单事务原子落库 6 张表（`business_document`、`business_document_line`、`accounting_voucher`、`accounting_voucher_line`、`document_voucher_link`、`integration_result`）并级联同步 `daily_stats`；以存量治理成果为硬约束（时间线接续存量最新日期只向前生长、经办人 100% 命中本单位名录、仅限已上线单位门禁、只增不删、零 schema 变更、运行审计留痕）；开关 `MOD_SIMULATION_ENGINE_ENABLED` 默认关闭（`false`），生产由受控环境显式开启；已通过 100 笔小试落库实测，KI-017 零回归。
- 拟真引擎第二步（建设管控主线 + B模式生命周期推进器）已落地并已实测写库（`simulation/`）：
  - 核心模块：实现 7 类建设管控剧本生成器（入池、数据准备、培训认证、接口联调、双轨核对、跃迁评审、批次推进，`construction_playbooks.py`）、6 阶段生命周期状态机推进器（`lifecycle_advancer.py`，严格执行“只进不退、持续达标 N 天才跃迁、跃迁评审留痕快照”三条铁律）、快慢电影演进协调器与矛盾咬合机制（`evolution_coordinator.py`，~4% 自然涌现困难户与决策支撑风险视角 100% 咬合自洽）、建设安全事务写库器（`construction_writer.py`）；
  - 严格分批写库落地：经主控授权，2026-09-05 使用独立的一次性批量写库程序执行建设主线业务足迹真实落库，按 2,000 行/批分 3 批逐批 commit（单事务单批次），累计安全写入 4,178 行；该程序及当时的本地快照均已在 2026-09-17 清理；
  - 当前数据规模：`org_unit` 2,000 家（未启动 760、准备中 238、已具备双轨条件 49、双轨运行中 205、已上线 282、稳定运行 466）；`construction_task` 62,104 行（新增 2,194 行）；`rollout_status_snapshot` 144,870 行（新增 20 行带专家决议留痕快照）；`training` 5,520 行（新增 476 行）；`dual_run_result` 30,288 行（新增 1,230 行）；`data_readiness` 2,000 行（238 行同步更新）；
  - 验收隔离与零回归：当时的验收程序严格保持纯只读，与写库入口分离；写后 8 条硬闸门全量复测 100% PASS，KI-017 零回归。一次性验收程序已于 2026-09-17 清理。
- 拟真引擎第三步（常驻后台服务 · 持续实时增长）已落地（`simulation/runtime_service.py`、`scripts/agy/run_simulator_service.py`）：
  - 核心架构：将作息大脑 `HongKongDiurnalEngine`（24h 曲线、周末抑制、月末峰值、泊松突发）与已验证写库执行器装配为常驻后台服务 `SimulatorRuntimeService`，时钟严格对齐当前香港真实时间（`sim_time = current HKT`，不加速、不追赶、不倒插历史）；
  - 双重限流与硬保险丝：柔性作息强度与泊松间隔调度 + 滑动硬上限保险丝（每分钟 ≤ 20 笔、每天 ≤ 10000 笔可配，超限自动安全暂停并记审计日志）；
  - 周期后自检与自动容灾：每周期单事务写后自动执行确定性自检（单据与行金额求和一致、借贷平衡、时间严格递增、经办人命中本单位）；单批次自检失败立即回滚重试；连续失败达到阈值（3 次）自动触发持久化 `output/simulator_fail_closed.flag` 物理阻断写库，重启保持阻断，拒绝静默污染；
  - 服务化与运维管理：模拟器现由统一 `mod.service` 中的 `run_unified.py` 子进程托管；CLI 运维入口 `scripts/agy/run_simulator_service.py` 支持 `--status`、`--dry-run`、`--once`、`--clear-fail-closed`；每周期落盘结构化健康心跳（`output/simulator_status.json`）；安全开关 `MOD_SIMULATION_ENGINE_ENABLED` 默认关闭；短窗口实测与 8 闸门复测全绿。
  - 上线状态（2026-09-05，主控授权）：服务已系统级安装并 `enable --now`，`MOD_SIMULATION_ENGINE_ENABLED=true` 开启真实写库，常驻运行中；开机自启、崩溃自愈、运行主机重启自动继续；库按实时香港时钟自然增长、KI-017 全表零回归；主控每日巡检。
- V1 回退代码仍保留，但不作为后续功能目标。
- HeatWave AutoML 已完成特征工程重构、真实重训与独立切分验证达标（KI-034 第一期落地）：
  - 模拟器因果数据层改造：注入体量加权、经办人单点集中度瓶颈（75%）、错误率因果与期初数据差异双轨考核惩罚（+7天），从根因上彻底消除标签过度可分与周期节律缺失；
  - 特征表扩充动量特征：`mod.ml_feat_risk_train` 与 `mod.ml_feat_doc_delta_train` 扩充近 14 天推进斜率、任务停滞天数、经办人集中度、培训-报错剪刀差等核心字段；
  - 库内重训与独立测试集验证达标：风险分类模型 `MOD_RISK_CLASSIFIER` 独立测试集准确率达 89.50%（Precision 90.61%, Recall 86.77%, F1 88.65%，消除 1.0 退化）；单据量回归模型 `MOD_REGRESSION_MODEL` 独立测试集 R² 达 0.4488（MAE 0.7237，彻底消除负 R²）；
  - 模型解释来源显式化：接口使用 `explanationSource` 区分真实 `HEATWAVE_SHAP`、后端可追溯规则 `RULE_BASED` 和 `UNAVAILABLE`；只有第一类可标示 SHAP，前端不再伪造权重或现场指标；
  - 库内批量预测评分完成（各 2,000 行），元数据全量落库 `ml_model_metadata` / `ml_training_log`，`/api/insights/status` 状态晋升为 `READY`；
  - 前端归因透出联动：`AtRiskUnitTable.vue` 按来源展示模型解释、规则研判或不可用空态，切换单位采用缓存与 latest-wins；`InsightsView.vue` 分别展示真实可用模型数量并如实保留负 R²。HeatWave AutoML 的能力清单与边界见 [HeatWave AutoML 能力与边界手册](development/HEATWAVE-AUTOML-CAPABILITIES.md)。
- HeatWave 内存加速看门狗与自愈落地（KI-049 / KI-050）：应用内置轻量看门狗模块（`app/heatwave_watchdog.py`）提供 ~1ms 级状态探测；为 API 生产只读账号 `mod_readonly` 补齐 `performance_schema.rpd_tables` 与 `rpd_table_id` 的最小 `SELECT` 权限（KI-050 闭环），消除只读观测盲区，`/api/health` 探针真实透出 `heatwave: {status, loaded_count, total_target, loaded_tables, missing_tables}`；API 进程严守 KI-041 物理只读边界只做状态观测，自愈动作解耦交由具备运维凭据的系统定时器（`deploy/mod-heatwave-watchdog.timer` 与 `service`，开机及每 5 分钟巡检）；CLI 运维工具扩展 `watchdog` 指令支持周期巡检；自动化回归测试 7 项全过（`test_heatwave_watchdog.py`，全量 195 项后端单测全绿）。
- 拟真业务语料生态落地（KI-034 第三期，遵循 ADR-0010 与零运行时成本原则）：
  - 离线预生成静态语料资产（`simulation/assets/business_corpus.json`，688 条）：含 363 条符合真实国资政企财务质感的卡点事由（覆盖历史数据清洗、银企直联/税企接口、双轨平账尾差、交叉权签矩阵、流程合规等 5 大维度）与 325 条阶段跃迁《专家组上线评审决议书》专业措辞，去除虚构姓名与占位符；
  - 模拟器确定性接入：`simulation/evolution_coordinator.py` 接入 `get_friction_reason(org_id)`，约 4% 困难户卡点事由从原 3 条固定死文本扩展为 363 条多样化真实事由；`simulation/construction_playbooks.py` 接入 `get_transition_review_notes(from_status, to_status, org_id)`，替换固定模板；均基于 `org_id` 稳定 MD5 哈希查表，同一单位全程一致，保持 100% 确定性可复现；
  - 运行时零成本与零依赖：语料一次性离线生成，运行时严格本地查表，零 LLM 实时调用，零网络开销，免除 DB 建表与结构变更风险；新增 8 项回归测试，全量 `make check` 130 项测试全绿。
- 模拟器单位动态增长落地（KI-035，第八批蓄水池入池）：
  - 真实构词法与查重生成器（`simulation/org_generator.py`）：从存量 2,000 家单位提炼 34 省历史古雅地名库（覆盖率 100%）、43 个产业行业与 19 种组织后缀，严格执行既有构词法与全库查重；为每个新单位配套 3~5 名规范真实中文人名（包含 1 名财务总监、1 名项目经理与 1~3 名业务经办人），零运行时 LLM 调用；
  - 连锁数据原子入池（`simulation/pool_onboarding.py` 与 `simulation/construction_writer.py`）：新单位以第八批、未启动、进度 0 入池，联动单事务原子生成 30 项全生命周期标准任务模板（全未开始）、全 0% 期初数据准备度、初始上线快照，并级联更新 `daily_stats.org_count` 与 `user_count`；
  - 严守第八批零业务数据铁律：严格禁止对未启动的第八批单位生成任何单据、凭证、接口集成或双轨记录，确保数据金标准 0 缺陷；
  - 批次映射 SQL 逻辑加固：修复 `dashboard.py`、`dashboard_sections.py` 与 `broker.py` 中 `batch_mapped` 判定（由 `id > 1600` 加固为 `batch_id = 8` 及 `id > 1600 AND id <= 2000` 映射至第七批），杜绝新插入单位（id > 2000）被错误归入在推批次，确保批次 1~6（1002 家）、批次 7（400 家）与批次 8（647+ 家动态增长）全网勾稽一致；
  - 常驻模拟服务低频节律触发（`simulation/runtime_service.py`）：按周新增 1~3 家滚动预算受控偶发入池，保持平缓自然增长；全量回归测试套件 `test_org_onboarding.py` 通过，`make check` 全绿（后端/前端测试数量以 `make check` 实时输出为准，不在文档中手写以免失真）。
- 前端自动化测试体系基于 Vitest 5 + @vue/test-utils 2 + happy-dom（测试文件与用例数量以 `make check` 实时输出为准），实现秒级执行与 100% 离线 Mock，覆盖：
  - `useScaleScreen.ts`：普通/全屏模式视口等比计算、clamp 范围约束、零尺寸防御与生命周期事件解绑；
  - `useInsightsStatus.ts` 与 `useDailyBriefing.ts`：只读轮询、卸载停表与网络异常优雅降级；
  - `formatters/metrics.ts`：千分位与百分比格式化及各类边界数值（null/undefined/NaN/0/负数）安全保护；
  - `stores/project.ts` 与 `liveProjection.ts`：快照加载、键名递归驼峰化（fixKeys）、审计记录生成、实时投影有序应用与重置；
  - `utils/modelEvaluation.ts`：严格落实 KI-023/KI-028/ADR-0010 诚实模型判定契约（R² > 0 回归有效性、(0.5, 1.0) 分类有效性及整体 READY 判定）；
  - `utils/qualityMetrics.ts`：质量合规率、双轨一致性与困难户风险维度分布聚合纯函数运算及缺失边界防呆；
  - 六屏主面板图表：阶段矩阵与雷达结构、推广积压派生、运营规模与结果图顺序、合规缺失态、小图表禁用中心文字，以及 `AnimatedNumber` 零时长刷新不产生 `NaN`；
  - 统一面板头与缩放骨架：区号/标题/小说明保持同一行，固定画布顶部锚定，窗口与全屏尺寸变化继续由 `ResizeObserver` 和 resize/fullscreen 事件触发重算；
  - 门禁打通：`pnpm test` 正式纳入 `Makefile` 的 `frontend-check` 目标，与 typecheck 和 build 并列守护前端质量。
- 面板信息密度平衡与图表化已覆盖 A/B/C/D/E/F 屏的高收益区域：
  - **A1/C1 主面板与 B1 总览带**：A1 重构为建设/上线双进度环、实时增量、运营规模谱和风险闭环四段指挥视图，闭环率移到圆环外的明确指标位，数字组件在关闭动画后的数据刷新直接更新，避免零时长计算出现 `NaN`；C1 重构为总体上线仪表、待推进/双轨/正式上线三态比较和四项推广上下文；A1/C1 内容以分隔线组织，不再在面板内嵌同级卡框；B1 保持核心进度、任务构成与上下文总览，六屏不再强制套用同一种首屏模板；
  - **A2/A3 总览侧栏**：省域重复指标卡收敛为无中心文字的建设完成率环形进度与四项明确指标，百分比不再挤入小图标，仪表兼容接口返回的数字字符串；A3 批次推进阶梯改为纵向柱状图（X 轴批次、Y 轴百分比），建设完成度与上线率并列柱形对比；
  - **A/B/C 面板面积再平衡**：A2/A3 改为固定具名行比分配并扩大密集的 A3，A4 收敛为紧凑趋势区；B 屏上排 B2/B3 扩大、下排 B4/B5 略缩；C3 改为左侧 8 列跨两行的主分析画布，C4/C5 在右侧 4 列上下叠放，C4 省域上线分布改为纵向堆叠柱状图（X 轴省份、Y 轴单位数），C5 收为小环图配三行指标。A 屏 AI 简报始终预留固定高度且内容居中，异步返回只填充槽位、不再下压主体画布；
  - **A4/A6 趋势与质效**：累计上线改用轻量折线、双轨运行改用柱形，移除重复快照页脚；运营质效由三张拥挤指标卡收敛为双轨主数与凭证/接口成功率横向比较图，业务量明细下沉至 tooltip；
  - **B2/B4 建设与培训**：B 屏骨架保持 12 列，B2/B4 各占 8 列承担主分析，B3/B5 各占 4 列承担排行与准备度；B2 将拥挤线条重构为 8 阶段 × 3 状态的 24 格任务矩阵，并以八轴雷达轮廓补充阶段均衡判断；B4 以四类培训应到/实到/通过/认证分组柱、培训场次构成环图和总体认证漏斗组成三图全景，避免大面板只承载少量同质数字；
  - **B5 期初数据准备度**：移除与环图图例重复的 4 个状态按钮，改为点击扇区直接按状态下钻单位台账；
  - **C2/C5 推广与联系人**：C2 明确为“各批次单位推进状态”，比较 8 个批次已上线/双轨/待推进单位构成，并以固定可见高度修复原 77px 折叠画布；联系人纯数字面板改为覆盖环图配合三项精简指标；
  - **D4 凭证质量**：原三张同权数字卡与说明横幅重构为成功率环形仪表、凭证/分录规模对比条和平均分录数结构事实，缺失异常数继续明确显示接口未提供；
  - **D1/E1/F1 领域指挥盘**：D1 用业务单据、会计凭证与接口集成规模谱配合平均明细/分录效率；E1 用真实派生合规率仪表、监督分层条和主要风险 TOP 3，缺失合规率显示 `—`；F1 移除小环中心叠字，改为独立风险总数、三类风险比较条和两项真实 AutoML 独立测试质量门禁；三块主面板均取消同级内嵌框；
  - **E4 批次合规监督**：原 8 张横排卡改为合规率折线与高风险单位柱图，扩大图表画布并减少重复序列，突出批次间差异；
  - **D3/D5/D6 运营密度**：D3 将重复标签与手绘进度条合并为四阶段横向规模图；D5 将成功率、总调用与异常数集中在左侧，右侧以成功/异常结果图比较；D6 移除易叠字的小环，改为面板唯一一致率 KPI、与生命周期同源的 98% 门禁状态和一致/差异两行结果图；缺失明细继续显示明确空态；
  - **D7 数据质量金标准**：4 项规则压缩为单行状态带，主画布用于横向通过率柱状比较；真实接入快照 `quality`（`voucherBalanceErrors`、`timeOrderErrors`、`orphanLinkErrors`、`organizationsWithStatusProgression`），0 异常如实展示；
  - **F3 综合态势预警**：在确定性规则研判卡左侧新增困难户风险维度分布柱状图，直观展现准备期卡顿、双轨核对差异与建设严重滞后各维度预警单位数及集中批次，撑起版面空间；
  - **F4/F5 智能研判**：F4 两个模型改为上下质量仪表卡，正文说明下沉到悬停提示，首屏只保留真实质量、算法、目标、验证状态与两项特征；F5 将 Markdown 文字墙解析为“成效/瓶颈/行动”三列简报卡，每类首屏显示前三条且卡片悬停保留完整内容；
  - **统一图表契约**：全量走 `charts/theme.ts`（`chartPalette`、`chartInk`、`chartTooltip`、`calmAnimation`），零硬编码十六进制色值，缺失数据显示 `—`，0 值如实展示；
  - **图例空间统一**：A3/A4、B4、C2/C4、D3、E4 等笛卡尔图表的图例移入面板标题行，窄面板仅显示带悬停说明的颜色块，不再占用图内顶部或切割绘图区右侧；A2 与 B5/C5 等环图保持图形在左、精确读数或图例在右；
  - **调态对话框居中（历史形态）**：当时把 C6/B7 台账编辑弹窗改为居中对话框；该写入口与组件已于 2026-09-21 按 KI-092 退役；
  - **调态持久化 API（P4，历史形态）**：曾新增 `PATCH /api/organizations/{id}` 支持持久化单位状态调整，并以只读模式返回 403；该半成品写链路已于 2026-09-21 按 KI-092 决策整体退役，现行展示 API 不暴露单位调态；
  - **质量缺失态修正**：D7 缺失稽核规模、异常数或状态演进数据时不再回填 100%/0 异常/2000 家，卡片与图表统一显示 `—`。
- KI-048 低效面板治理已完成代码实现、等待人工视觉验收：
  - A8 移除与 C5 重复的联系人覆盖，改为只展示接口失败、双轨差异与金标异常的聚合运营红线哨位；
  - B4 将培训三图压缩为一张参培认证漏斗，主画布改为期初数据、接口联调、双轨验证和用户培训四道上线门禁；
  - C3 移除以静态批次冒充趋势的柱线图，新增由历史推广快照派生的“日期 × 批次”上线率热力矩阵；
  - D3 移除与 D1/D2 重复的累计规模阶梯，新增由 `daily_stats` 派生的近 7 日单据/凭证增量与集成成功率趋势；
  - D7 保留紧凑规则状态带，主图由四根相同的 100% 合规柱改为带精确标签的实际核验覆盖规模比较；
  - 快照新增可选只读字段 `rolloutTrend` 与 `operationsTrend`，旧响应与数据库不可用降级路径保持兼容；没有新增 TPS、并发、金额阈值、越级审批或数据库触发器等无来源指标。
- 前端构建按库分包（`vite.config.ts` `manualChunks`）：echarts / vue 全家桶 / 地图 GeoJSON / 图标各自独立 chunk，
  业务视图 chunk 从数百 KB 降至数十 KB（改动不再让用户重下 echarts），`chunkSizeWarningLimit` 上调至 700 消除噪音。
  注：`element-plus`、`vxe-table`、`@element-plus/icons-vue` 为未使用依赖，已移除。
- F 屏 F5 已由“手动点击生成研判”改为纯展示每日自动简报（与 A 屏简报同源、零交互，读 `GET /api/insights/briefing`），
  A 屏一行摘要、F 屏按成效/瓶颈/行动结构化展示，完整条目保留于卡片提示，消除两处 LLM 研判入口的重复。
- Cloudflare AI Gateway 用量可只读巡检：`scripts/kiro/inspect_gateway_usage.py`（缓存命中率、累计 token、错误数），
  实测缓存生效、消耗极低，支撑长期演示成本可控。
- Cloudflare AI 适配器已接入并经 `mod-gateway` 实测可用（生成每日决策简报）；无论 AI 是否启用，都不应把未生成的预测或
  未经真实评估的模型质量展示为真实结果（见 [KI-023](issues/KI-023-AutoML质量分硬编码兜底.md)，已闭环）。
- 本地接口与前端已将建设、问题、单位与运营屏统一到数据库当前快照口径；缺失指标展示为 `—` 或明确的
  “未提供”，不再以冻结基线数值替代实时结果。已随运行主机生产构建生效。
- 单据与凭证“当日新增”统一使用 `daily_stats.stat_date` 指向的同一业务日；省域单据增量也按该日聚合，
  fallback 保持同日口径和省级合计一致。旧 R6“单据取前一完整日、凭证取快照日”的日期区分已废止。
- 本地前端已修复 1440 宽度导航重叠和 1920×1080 驾驶舱首屏溢出，地图色阶改为按当前数据动态
  缩放；智能研判关闭态不再暗示存在现行 Cloudflare Worker。已随运行主机生产构建生效。
- 本地 B 屏建设进度已迁移到 `CockpitPanel`、具名 Grid 与统一 Token，旧 `construction.css`
  及关联遗留规则已删除，缺失建设数据不再使用硬编码数值回填。已随运行主机生产构建生效。
- 本地前端全局样式已收敛为 `styles/theme.css`、`base.css`、`shell.css`、`blocks.css` 四层：
  `foundation.css`、`components.css`、`utilities.css`、`page-hierarchy.css`、`dashboard-topbar.css`、
  `responsive-breakpoints.css` 及其中约 120 条无引用规则已删除，地图与投影指示器样式内聚到各自组件。
  Token 单一来源收敛为 `theme.css` 的 `@theme`：`:root` 下的 `--c-*`/`--text-*`/`--space-*`/`--radius-*`
  旧变量体系已全部删除，文字与信号色改用 Tailwind 内置 slate/sky/emerald/amber/rose，字号只保留
  `cockpit-*` 固定阶梯（xs 13px / sm 14px / md 16px / lg 18px / metric 20px / kpi 26px）；图表坐标轴标签 14px、tooltip 15px、
  小号标注 12-13px。图表色统一取自 `charts/theme.ts`（新增 `mapRamp`、`chartInk.textDim/onAccent`），
  地图实时光圈与浮条由调色板外的荧光青改为 sky-400。未被引用的 `AnimatedProgress.vue`、`MarkdownLite.vue`
  已删除。新增 `scripts/project/lint_frontend_styles.py` 闸门（样式文件集、色值位置、旧变量、媒体查询位置、
  死选择器、`@reference`）纳入 `make check` 与 CI。待发布并需人工视觉验收。
- 本地台账层已去重：C5/B 屏/F 屏表格组件的搜索框、筛选下拉和分页条统一复用
  `components/ledger/`、`usePagedList`、`useEntityLedger` 与 `utils/entityOptions.ts`；2026-09-21 按 KI-092
  删除调态抽屉、编辑组合式函数和伪审计，单位台账保持只读。`AtRiskUnitTable` 已补齐总页数收缩到 0
  时的最小页钳位。
- 本地 C/D/E/F 屏已收敛到积木库：新增 `blocks/CommandBand`、`NoteBanner`、`EmptyNote`，`MetricGrid`/`StatList`
  增加 `flat` 平铺形态，`StatusList` 增加 `wrap`；四屏手写的指挥带栅格、事实栏、D7 核验四卡、F3 告警卡、
  F4/F5 提示条与六处空态全部改为积木 + 数据映射，四视图由 1462 行降至约 1220 行。E 屏合规监督与
  F 屏困难户的风险判定收敛为 `utils/riskRules.ts` 单一来源（配套单测），E5 清单改用台账物料并补齐
  筛选变动回第 1 页；F3 页脚门禁文案改为读取 `businessRules`（此前硬编码 95% 与实际 98% 门禁不一致）。
  已用无头 Chromium 在 1920×1080 下对 C/D/E/F 四屏做渲染冒烟，无控制台错误。待发布并需人工视觉验收。
- 本地前端展示格式化已收口到 `formatters/metrics.ts`：新增 `formatDateTime`（顶栏时钟、AI 生成时间、
  台账审计时间共用），视图/组件/图表 tooltip/store 中 30 余处 `toLocaleString`/`Intl.*` 全部改为
  `formatCount`/`formatDateTime`，数字展示统一 zh-CN 千分位、空值统一 `—`。待发布。
- 本地后端单位状态词表已收口到 `backend/app/business_rules.py` 单一来源：`ORG_LIFECYCLE_STAGES`/
  `BATCH_LIFECYCLE_STAGES`（原 `simulation/construction_models.py` 定义处改为转引）、`LAUNCHED_STATUSES`
  「已上线族」、`ACTIVE_BUSINESS_STATUSES`、数据库六态→前端五态的 `DISPLAY_STATUS_MAPPING`（原散在
  `dashboard_sections.py`）、SQL 片段 `SQL_LAUNCHED_STATUSES` 与三处重复的推断批次 `SQL_INFERRED_BATCH_ID`；
  `dashboard.py`/`dashboard_sections.py`/`heatwave_sql.py`/`simulation/engine_context.py`
  中 40 余处状态字面量改为引用常量，`public_business_rules()` 新增只读 `orgStages`/`launchedStatuses`。
  新增 `tests/test_business_rules.py` 契约测试（词表有序唯一、映射覆盖全部状态、SQL 模块禁止散写状态
  字面量）。未改变任何 SQL 语义。待发布。
- 本地 D7/F3/F5 去模板化：新增积木 `blocks/BriefingList`，F5 每日简报由三列彩色底卡+截断改为纵向分节全文
  展示；D7 核验卡去掉无语义的进度轨与胶囊标签；F3 分布图去掉面板内底卡并隐藏与柱标重叠的坐标刻度。
  已在 1920×1080 无头渲染核对，无控制台错误。待发布并需人工视觉验收。
- 本地后端 KI-027 补遗：`PageV2→Page`、`build_dashboard_snapshot_v2→build_dashboard_snapshot`，docstring/错误消息中
  残留的 `/api/v2/`、`V2`、`USA` 字样清除，删除无引用死 schema `RefreshMeta`/`Overview`；生产简报入口已直接调用
  `build_dashboard_snapshot`，旧兼容别名及失效说明已清理。待发布。
- 本地删除旧「五层模型」模拟器死代码：`backend/app/business_simulator.py`、`backend/app/simulator_config.py`、
  `simulation/models.py` 及其专属测试 `test_business_simulator.py`（约 1,400 行）。三者未被 `main.py`、任何 systemd
  服务或 `simulation/runtime_service.py` 引用，仅被自身测试引用；环境变量 `MOD_SIMULATOR_ENABLED`/`MOD_DB_WRITE_URL`
  随之从 `.env.example` 移除（生产 `.env.systemd` 中的同名行已无读取方，可在下次运维时清理）。现行拟真引擎
  唯一入口为 `scripts/agy/run_simulator_service.py` → `simulation/runtime_service.py`，门禁 `MOD_SIMULATION_ENGINE_ENABLED`。
  注：`scripts/kiro/ki051_stage2_parallel.py`（KI-051 已完成的一次性脚本，Kiro 目录）曾导入 `simulation.models.TimePatternSystem`，
  若需重跑须由 Kiro 自行调整。pytest 249→230。待发布。
- 本地后端异常处理收口：Ruff 新增 `S110`/`SIM105` 闸门（`backend/pyproject.toml`），`backend/app` 内 15 处
  `try/except: pass` 全部处理——连接关闭/任务取消等清理型改为 `contextlib.suppress`（看门狗行解析收窄为
  `IndexError/TypeError/KeyError`），`heatwave_ml.py` 中评分表读取失败、SHAP 归因失败由静默变为 `warning` 日志
  （只记异常类名），`prediction_json` 解析收窄为 `ValueError/TypeError/AttributeError`。行为不变，可观测性提升。待发布。
- 本地拟真引擎 `simulation/` 首次纳入 Ruff 闸门（`make check`），清零 34 项：修复 `pool_onboarding.py` 未导入 `Tuple`
  的真实 `NameError` 隐患（类型注解在运行期求值路径）、5 处分号多语句、4 处 `l` 歧义变量名、1 处未用变量；13 处
  `try/except: pass` 按同一原则处理——语料资产加载失败改为 `warning`、失败审计自身失败改为 `warning`、AI 响应 JSON
  提取收窄为 `JSONDecodeError`、临时文件 unlink/chmod 收窄为 `OSError`、错误路径 rollback 用 `suppress(Exception)`。待发布。
- 前端状态词表已与后端四态对齐：`RolloutStatus` 去掉幻影「建设中」，`EntityRow.rawStatus` 与 `api.py` 的 `rawStatus` 过滤死分支一并删除；后端新增 `CONSTRUCTION_CRITICAL_RATE`/`DISPLAY_STATUSES` 并通过 `businessRules.risk.constructionCriticalRate`/`lifecycle.displayStatuses` 下发。建设滞后只评估「双轨运行」，准备中走「准备期卡顿」，合规标签枚举加入「准备期卡顿」；F3 风险维度门禁文案与高危数由规则和单位级判定派生；「正式上线」口径统一为「已上线」。
- A 屏规则告警（`insights.ruleBasedAlerts`）由 `dashboard_sections.compose_rule_based_alerts(rollout_rows, voucher_success_pct)` 从批次推进事实派生：双轨批次家数与加权建设度、已推进批次上线家数与占比、在建/储备批次进度均取自 `rollout_rows`，不再写死「91.9%」「400 家 62.7%」「全量投产」等与真数据矛盾的字面量。前端 `overview` 类型去掉后端不返回的 `leadershipAttention`，补 `issuesSummaryText`/`batches`；删除无引用的 `frontend/src/data/sim-snapshot.json`。
- A3 批次推进阶梯改为「建设完成度」「上线率」两条并列条形，不再把分母不同的两项指标堆叠在同一根条里；E 屏批次合规率在批次无单位时返回 `null`（图上留空），不再用 `|| 1` 兜底成 100%；`LiveActivityTicker` 删除三条虚构 fallback 活动，接口为空时显示「暂无治理活动记录」并隐藏翻页控件；F 屏高危单位数按单位级 `riskLevel` 统计。
- 数据源徽标如实：`/api/dashboard/snapshot` 响应新增 `meta.source`（live/fallback），前端 `dataSource` 据此判定，不再把 SWR 返回的兜底缓存当作真库数据。前端删除无任何视图消费的 `useAiInsights.ts`（生成按钮状态机、action token、`/insights/latest` 拉取共 180 行）及其测试，改为 40 行类型化 `useInsightsStatus.ts` 只读轮询 `/api/insights/status`（`InsightsStatus` 类型覆盖 `hw_ml`/`predictions`/`cf_ai`，`InsightsView` 去掉全部 `as any`）；`DashboardView` 首屏动效定时器与 `ChinaMap` 横幅定时器在卸载时清理。
- 页面 meta、根 `robots.txt`、Nginx 与 API 响应均设置禁止索引指令。

## 运行安全状态

- 2026-09-05 迁移完成后旧运行环境侧清理确认：系统级与用户级 `mod-api.service` 均已停止、禁用
  并删除（用户级服务形态由 `docs/operations/USA-DEPLOYMENT-LAYOUT.md` 记录后核对发现）；旧
  部署目录已删除；旧 Nginx 站点配置及对应 TLS 证书与续期配置已删除；旧环境 `8100` 端口无监听。
  旧环境上其他无关项目未受影响。
- JPA `${MOD_PROJECT_ROOT}` 是源码、Git、文档和测试的事实源；USA `${MOD_PROJECT_ROOT}` 只接收通过门禁的
  release 并运行统一 `mod.service`。两台主机通过 GitHub Actions 默认流水线或经授权的 `publish.sh` 发布链路衔接。

## 本地质量基线

- 2026-09-07 记录的旧质量基线为前端 84 项 Vitest、后端 139 项 pytest；该数字作为历史增长节点保留，不再代表当前总数。
- 前端：Vue 3、TypeScript、Vite；通用静态检查由 ESLint/Stylelint 承担，MOD Design Token、
  全局样式文件集与 Tailwind 任意值契约由项目专用检查补足；单元测试、类型检查与生产构建
  均经 `make check` 执行，具体用例数量由测试运行器派生，不在现行文档手工固化。
- 后端：FastAPI、SQLAlchemy；最新提交 `bfa02e9` 的 CI 已通过 pytest；KI-060 已将 Starlette `TestClient`
  的开发依赖从已弃用的 `httpx` 回退路径迁移至精确锁定的 `httpx2==2.12.0`，并将对应弃用警告设为测试失败。
- 大屏图表细节优化（KI-065，DONE）：
  - 全屏 Tooltip 越界治理：`charts/theme.ts` 的 `chartTooltip` 基线统一加入 `confine: true`，`RolloutView.vue` 与 `ChinaMap.vue` 补齐该约束，确保全屏 28 处图表在面板边缘悬浮时不溢出面板容器、不被相邻卡片遮挡。
  - A4 时间轴居中：`backend/app/services/dashboard.py` 优化走势快照窗口构建算法，剔除增量试点噪声（`HAVING COUNT(*) > 100`），构建以今日（09-09）为中心的 7 节点对称时间窗（3 过去 + 今日居中 + 3 未来），`OverviewTrendChart.vue` 配套增加对称截窗逻辑，今日刻度稳定落在横轴中间。
  - C5 覆盖率环图去字留白：`charts/panelOptions.ts::createCoverageOption` 移除环心标题与“单位覆盖率”文字，避免在小尺寸环图内挤占重叠，数值与分布改由受限 Tooltip 呈现。
- 风险派生数据真实性与界面体验优化（KI-066 / KI-067，DONE）：
  - E/F 屏风险真实派生（KI-066）：`backend/app/services/dashboard_sections.py::build_entities` 引入 `dual_run_result` CTE 预聚合，派生各单位真实凭证一致率（`voucherRate`），不再恒为 `None`；E 屏与 F 屏「双轨核对差异」与「借贷试算不平风险」维度恢复正常触发与自愈能力，单次聚合查询维持在 ~40ms 亚秒级。
  - 金标稽核诚实性重构（KI-066）：`backend/app/services/dashboard.py` 将未执行全量离线扫表的借贷平衡、时序逻辑与孤儿链路 3 项异常数由硬编码 `0` 改为如实上报 `None`，恪守 KI-023 诚实性纪律，前端优雅降级展示为 unknown 灰色状态与 `—`；保留第四项经真库日结核验的组织状态演进追踪（`org_total`）。
  - E 屏与 A1 语义分工澄清（KI-066）：E 屏 E5 面板副标题明确“单位指标态现场判定（阈值派生）与治理工单处置流转”分工；A1 顶部总览将演示投影会话计数澄清为「实时集成脉搏」，并采用 sky-400 色调与真库今日增量（emerald-400）进行视觉区隔。
  - B2 雷达图 Tooltip 补齐百分号（KI-067）：`frontend/src/charts/constructionOptions.ts::createTaskStageRadarOption` 增加自定义 formatter，各阶段完成率读数规范补齐 `%` 后缀，语义严谨。
  - D7 数据质量金标准面板界面重构：`frontend/src/views/OperationsView.vue` 将四项金标准规则重构为左侧 7 列 2x2 科技感指标矩阵排布（含借贷平衡、时序逻辑、孤儿链路、状态演进），强化数字字号、合规率微型进度条与状态色标；右侧 5 列对齐承载实际核验覆盖规模条形图，不更改任何指标读数与展示内容，全面提升大屏视觉美感与信息层级。
  - E 屏布局流向优化：`frontend/src/views/IssuesView.vue` 将治理自愈动态广播流（`LiveActivityTicker`）从屏顶移至 E1「合规监督指挥盘」下方，首屏顶部优先展现全网合规大盘与 TOP3 风险维度，紧随其后呈现动态自愈事件流。
- 双轨运行真实性演进落地与对账维度穿透（KI-053，DONE P3）：
  - 真实财务差异语料化（`simulation/construction_models.py`）：建立三大对账类别 15 组高保真专业语料库（`DUAL_RUN_DIFFERENCE_REASONS`，涵盖总账汇率截断时差、跨期预付账款挂账重分类、资产折旧尾差等真实事由），底表模型扩展 `difference_reason` 字段并落实勾稽校验；
  - 财务周期强节律机制（`simulation/construction_playbooks.py`）：引入月末结账期（自然月 26~31 日及月初 1~2 日）差异与核对量自然脉冲逻辑，动态匹配《差异专项排查与单边冲销》或《月末试算平衡核验》建设任务；
  - 驾驶舱 D6 细分对账穿透（`backend/app/services/dashboard.py`，`OperationsView.vue`）：后端扩展 `dualRunBreakdown` 细分维度统计，前端 D6 面板在一致率仪表下直观呈现月末科目余额（92.5%）、凭证借贷汇总（93.2%）与单据金额（92.7%）三大核心财务对账通过率；
  - 测试套件全量覆盖：231 项 pytest 与 112 项 Vitest 自动化测试 100% 通过。
- 双轨核对一致率分子分母同源闭环（KI-069，DONE P2）：
  - 根因消除（`backend/app/services/dashboard.py`）：将 `dualRunConsistencyPct` 与 `dualRunResult` 的计算分母由 `daily_stats.dual_run_count` 滞后快照修正为 `dual_run_result` 实时聚合总数（`dual_consistent + dual_inconsistent`），分子分母严格同源，彻底杜绝线上因模拟器增长导致一致率超过 100%（如 102.65%）的穿帮缺陷；
  - 前端防御性收敛（`frontend/src/utils/qualityMetrics.ts`）：`calcDualRunConsistency` 增加 `safeTotal = Math.max(total, c)` 防护，确保大屏仪表一致率数值恒定在 `[0, 100]` 区间，并与 D6 穿透细分口径完美对齐；
  - 勾稽与测试：全库行数 `full_rows` 同步使用实时 `dualRunResult`，新增前后端回归测试断言，`make check` 全绿。
- 矛与盾攻防博弈与合规治理引擎（GI-004 & KI-062/KI-063 治理闭环）：
  - 昼夜作息与月末生物钟（GI-004，`simulation/governance_state_machine.py`）：引入 $k_{\text{rhythm}}$ 节律因子，工作日早晚黄金工段 1.8x 加速、午间 0.5x 放缓、夜间 22:00-07:00 彻底冻结（杜绝半夜出具验收通报虚假繁荣）、月末 25 日起叠加 1.5x 冲刺乘数，二次核验返工率动态适配。
  - 30~45 单动态平衡走廊（GI-004，`simulation/construction_propeller.py`）：实时感知未结案库存；低于 35 单时提升阻力暗礁触发率至 50% 并放缓消缺，高于 45 单时降低阻力触发率至 5% 并加速消缺，确保大盘恒定平稳呼吸，告别全绿死水与人工干预。
  - 跨屏因果涟漪网络（GI-004，E $\to$ B $\to$ C/D）：工单闭环后治理推进器只修复建设指标和阻力；单位状态必须继续由唯一 `EvolutionCoordinator/LifecycleAdvancer` 按正式门槛评审跃迁，不再由推进器直接跳到双轨运行。
  - 治理实时广播与展厅智能巡航（GI-004，`LiveActivityTicker.vue`, `KioskSpotlightTour.vue`）：E1 下方暗黑科技风走字流动态轮播专班一线处置流水；空闲 45 秒无感激活展厅聚光灯巡航 HUD 浮窗，任意交互瞬时淡出。
  - 实时治理动态接口（GI-004，`GET /api/governance/recent-activities`）：以毫秒级 SLA 供给最新工单事件流。
  - 测试套件离线自洽与凭据脱敏（KI-063）：移除了测试与代码中硬编码的内网 IP 与账号默认值，构建内存 `MockLedgerConnection` 与隔离 Mock 消除测试对真实生产库的直连与写库操作，完全符合 ENFORCEMENT 闸门 A/B 要求。
  - 模拟主循环编排收敛（KI-062/KI-072，`simulation/runtime_service.py`）：治理推进器、涓流回填和正式六阶段 `EvolutionCoordinator` 共用慢周期，由运行时独占业务事务提交权；建设成功审计在提交后记录，生命周期长期状态另行原子持久化，恢复失败进入 fail-closed。
  - 数据库就绪三张治理与配额审计表：`governance_issue`（存量 45 单）、`issue_timeline`（存量 139 条流水）、`sim_ai_quota_ledger`（日级看门狗流水账）。
  - 盾（`simulation/governance_state_machine.py`）：六态治理有限状态机、容量为 8 的专家专班调度池、15% 严苛二次返工回路、五大行业高拟真离线叙事库。
  - 矛（`simulation/construction_propeller.py`）：批次推进与阻力陷阱动力学，结合消缺解冻与推进器协同。
  - 配额看门狗（`simulation/quota_watchdog.py`）：按 HKT 业务日使用数据库行锁在外部调用前预留、调用后结算，项目侧预算为每日 3,000 Neurons；该预算闸门不等同于云厂商计费上限，也不承诺账单恒为零。
  - AI 算力挂接与零故障降级（`simulation/cf_ai_client.py`）：接入 Cloudflare Workers AI，异常或断网时平滑降级至本地离线叙事库。
  - 涓流回填流水线（`simulation/trickle_backfill.py`）：受控微批量（≤3 单）异步富化存量工单与时间线，实现历史数据真实有机充填。
  - 治理与配额端点（`backend/app/api.py`, `backend/app/services/governance.py`）：展示 API 只提供工单分页查询、详情透视、全景时间线、近期活动与配额透视（`GET /api/governance/ai-quota`）；派单和 AI 富化由模拟器/后台写进程承担，不暴露在线写路由。
  - 前端 E/F 屏只读核查抽屉（`ComplianceInspectDrawer.vue`, `AiQuotaCapsule.vue`）：E 屏提供六态流转 Stepper、专班展示、历史研判与多节点流水，所有请求按最新目标隔离；F 屏胶囊展示项目侧每日预算状态，不把它描述为云账单保证。
  - 编号口径与线上追踪（KI-064）：治理仿真的 "GI-001~GI-004" 是文档「演进代际」叙事编号，与 GitHub Issue 真实编号 `#1~#4` 不逐一对应，权威映射见 [GOVERNANCE-SIMULATION-SYNTHESIS.md](development/GOVERNANCE-SIMULATION-SYNTHESIS.md) 第一章。承载上述能力的 GitHub Issue `#1`/`#2`/`#3`/`#4` 均已随生产发布 `20260909-095536` 上线并以 `completed` 回写关闭，当前线上无 open issue；KI（本地缺陷看板）与 GI（GitHub 新功能）分轨管理沿用 AGENTS.md 四铁律。
- Ruff 检查已清零并纳入 `make check`。
- 文档治理闸门已纳入 `make check` 与 CI：阻断已跟踪文档删除、冻结正文减损、KI 状态分裂、必需元数据缺失与现行索引漏项；核心行为变更未同步本文时直接失败，不再仅输出警告。
- 公开仓库脱敏闸门已纳入 pre-commit、`make doc-check` 与 CI：扫描受跟踪及待提交文本中的具体网络地址、
  云资源标识、已登记生产域名与维护者私有资产清单；命中诊断只显示路径、行号和类别，不回显真实值。
  冻结文档仅允许由同一规则证明的确定性占位符替换，并同步历史完整性清单。
- 公共协作采用“公开源码 + 审阅 Pull Request”模式；Issues 与 Discussions 保持关闭且不承诺支持 SLA，
  外部贡献者无需操作内部 KI。GitHub Private Vulnerability Reporting 尚待仓库管理员启用并实测，
  启用前不得声称存在可用的私密报告入口。
- 数据库连接默认 `MOD_HW_ENABLED=false`，普通 MySQL 不接收 HeatWave 专用会话语句；显式启用 HeatWave
  时配置错误会中止连接而非静默降级。公共 `make check` 不依赖 Harness，维护者 `make pre-flight`
  在 Harness 缺失时明确返回“未执行”的非零状态。
- CHANGELOG 从 `.git-cliff-baseline` 记录的真实公开就绪提交起计，使用锁定的 git-cliff 2.13.1 生成；质量闸门校验基线可达性、配置与生成标记，`v*` tag/人工触发工作流只上传变更日志产物，无仓库写权限。
- 本地 Git hooks 已强制执行凭据扫描、`make check` 和提交信息格式；GitHub Actions workflow 在拉取请求和
  推送中复用质量闸门，push 至 `main` 或人工触发时在闸门通过且部署 Secrets 可用的前提下发布至 USA。
- 通用质量工具已按 ADR-0018 收敛：`uv` 锁定 pre-commit/detect-secrets，`pnpm` 锁定
  ESLint/Stylelint，gitlint/Lychee 由 pre-commit 以不可变提交锁定并隔离运行；被取代的凭据扫描、提交信息和 Markdown 链接
  3 个自研脚本及专用测试已删除，共减少 429 行手写实现/测试。
- GitHub Actions 只额外执行需比较基线的凭据/提交/文档检查，其余统一进入
  `make check`，不再重复直接调用已覆盖步骤。
- 本目录已开始采用 Git 管理；大体积 CSV、原始参考材料、构建产物和本地密钥不纳入版本库。
- 2026-09-17 完成退役资产集中清理：移除项目级 R2 备份链路及本地备份、旧部署与实验原型、
  一次性生成/迁移/修复脚本、自研协作状态机、重复工作台、旧发布生成物和原始 Office 参考资料；
  `archive/` 仅保留说明与两个受 Git 文档治理保护的历史 issue 模板，`references/` 仅保留驾驶舱需求导出工具。
- 2026-09-17 只读核验 OCI 当前 MySQL.Free 备份策略：自动增量备份已启用，保留期为 1 天，PITR 关闭；
  项目不再维护 R2 或其他第二套数据库备份，因此恢复能力仅以 OCI 当时仍可用的 `ACTIVE` 备份为准。
- 本地代码智能与架构拓扑图谱已刷新（ADR-0015，2026-09-17）：
  - CodeGraph：本地索引（`.codegraph/`）覆盖 215 个代码文件、2,923 个语法节点和 7,674 条依赖边，状态为 up to date；
  - Graphify：多模态拓扑（`graphify-out/`）包含约 4,350 个节点、约 7,580 条边和约 350 个社区，已重建交互式 `graph.html` 与 `GRAPH_REPORT.md`；健康检查无缺失端点、悬空边或折叠边，保留 37 个来源自身关系形成的 self-loop。`.githooks/post-commit` 继续提供提交后的代码增量刷新。

KI-060 更新前的本节原文完整保存在
[2026-09-08 本地质量基线更新前快照](history/2026-09-08-本地质量基线更新前快照.md)。

## KI-070~074 本地整改状态（2026-09-09）

本轮只修改本地代码、测试、文档和发布门禁，未写生产数据库、未启停服务、未调用外部 AI、未发布：

- [KI-070](issues/KI-070-驾驶舱跨屏业务口径与交互状态不一致.md)：业务门槛改由快照统一下发；B5 与 C4
  下钻口径、治理抽屉并发/终态、快照 latest-wins、fallback 来源以及 1920×980 缩放契约已完成本地修复。
- [KI-071](issues/KI-071-F屏模型就绪与SHAP归因来源失真.md)：模型数量、负 R²、解释来源、缺失指标和请求乱序
  已完成本地修复；未创建、重训或调用生产 HeatWave 模型。
- [KI-072](issues/KI-072-常驻模拟器生命周期编排事务与安全状态未闭环.md)：六阶段编排、事务所有权、重启状态、
  原子限流、配额预留和状态/发布门禁已闭环；新增 MySQL `GET_LOCK` 数据库级领导锁与 STANDBY 备用状态防止双实例并发写入；2026-09-13 代码已部署至 USA 生产节点并通过线上探针验证，已满足验收并关闭为 DONE。
- [KI-073](issues/KI-073-实时投影与持久化模拟器双轨事件链事实分裂.md)：独立随机投影已移除，SSE 只消费提交后
  日志；实现基于 JSONL 的 `replay_from_id()` 与 `Last-Event-ID` 断线重放机制及日志轮转，已满足验收并关闭为 DONE。
- [KI-074](issues/KI-074-历史文档未版本化保全与语义治理闸门缺失.md)：23 份受限历史资料已通过 `scripts/project/sanitize_history.py` 自动化生成 `.sanitized.md` 脱敏副本并纳入版本库跟踪；建立 `docs/development/SANITIZATION-RULES.md` 脱敏标准；53 份历史原件与脱敏副本全部纳入 `docs/history/MANIFEST.sha256` 与 `docs/HISTORY-CATALOG.md`；全量完整性测试 100% 通过；已满足验收并关闭为 DONE。（注：原配套的 R2 灾备工具已随 [KI-095](issues/KI-095-项目级R2备份链路退役.md) 退役。）
- [KI-075](issues/KI-075-前后端审计后遗留死接口静态兜底与命名残留.md)：21 条前端逻辑审计项已全部修复（`c16530e`…`6c0421e`）；
  遗留的无消费者 AI 生成接口、静态冻结的 `insights` 段、无效 `fixKeys`、跨目录 `v2` 命名与生产环境变量残留只登记不修复，待逐项授权。
- 当前受管工具沙箱内，Python 3.13.15 的异步事件循环等待线程池任务会死锁，最小 `anyio.to_thread`
  与 Starlette/httpx2 `TestClient` 均可复现；因此本轮只完成不经过该桥接层的 198 项后端测试及完整前端、文档
  检查，不能把全量 `make check` 标为通过。该现象未在生产进程上做任何验证，也未改生产依赖或服务。

## KI-076 前端本地整改与展示契约验收（2026-09-11 至 2026-09-12）

- 治理广播每 30 秒更新，巡航使用广播同一事件列表，不再内置三条剧情；查看按工单 ID 定位，空态和读取失败不保留过时故事。
- 顶栏精准区分实时数据、降级快照与刷新受阻；提供详细业务日期及快照生成时点。
- D4/D5/D6 使用 `ChartFacts` 有限组合；指标提供完整值提示与横向阅读入口。
- 两类抽屉共用 `DrawerShell`，挂载于窗口并支持 Escape、焦点循环与恢复。
- `visual` 构建使用独立输出和无 API 代理的预览；组件展例仅在该构建开放。
- 自动化离线视觉回归套件（Playwright，20 项测试）全量通过，已完成最终验收闭环，状态转为 DONE（见 [KI-076](issues/KI-076-FRONTEND-PRESENTATION-CONTRACT.md)）。

## 前端面板视觉居中对齐优化（2026-09-12）

- `MetricGrid` 与 `CommandBand` 扩展 `align?: 'left' | 'center'` 契约，在 `blocks.css` 中增加 `.metric-grid--center` 规整网格单元格标题、数值、元信息及提示文本中轴对齐。
- **B1 面板**：首尾两段（主 KPI 建设完成度与事实指标三卡）由靠左改为居中对齐。
- **B6 面板**（数据准备台账与单位状态）：概览指标卡片（纳管总单位、当前筛选结果、期初数据完成、建设完成度 4 项）接入 `align="center"` 与 `.metric-grid--inline.metric-grid--center` 样式，补齐各指标卡内部图文与中轴居中对齐。
- **C1 面板**：推广攻坚总盘右侧事实指挥指标（纳管单位、推广批次、覆盖省份、联系人）采用居中对齐。
- **D1 面板**：规模总盘右侧数据规模与效率指标卡（数据总规模、单据平均明细、凭证平均分录）采用居中对齐。
- **D5 / D6 面板**：接口集成入账指标首段（集成成功率与调用/异常卡）、双轨运行首段（核对一致率及门禁提示）采用居中对齐。
- **D7 面板**：金标准稽核首段规则指标网格（凭证借贷平衡等核心约束指标）采用居中对齐。
- **E1 面板**：右侧主要风险维度 TOP 3 增加水平内收边距并居中，消除两端贴边分散感。
- **F1 面板**：风险研判指挥盘首段风险单位核心指标采用居中对齐，第二段风险分布条形图调整图表左右内距向中轴收拢。
- **顶栏导航、时间展示与状态控制区右对齐优化**：
  - 顶栏右上角时点调整为不显示年份，仅展示月日时分秒（`MM-DD HH:mm:ss`），在较窄屏幕（≤ 1600px）下自动精简为时分秒（`HH:mm:ss`），保留实时时钟感知；
  - 顶部外壳 `.header-status` 明确配置 `margin-left: auto;`，确保实时数据徽标、时点以及刷新/全屏等功能按钮始终吸附右侧边界居右显示；中央大屏主标题严格居中；
  - `.header-nav` 设置 `flex-shrink: 0` 并微调内边距，彻底消除“风险预警”选中高亮背景胶囊与右侧状态徽标的视觉碰撞，在 1280px～2560px 全视口梯度下均保持安全清晰的留白。
- **CI/CD 默认流水线规范化**：确立以 GitHub Actions Workflow（`.github/workflows/quality.yml`）为默认 CI/CD 发布链路，push 至 main 分支自动触发完整质量门禁、前端打包与 USA 生产机原子软链部署；`scripts/project/publish.sh` 同步更新服务重启指令为 `mod.service` 并作为应急/直连备用渠道。

## KI-078 安全基线治理与基石加固（2026-09-12）

- **API 交互文档公网屏蔽**：生产模式（`MOD_ENV=production`）下 FastAPI 默认关闭 `docs_url` 与 `openapi_url`（支持通过 `MOD_ENABLE_DOCS=1` 显式开启），源站 Nginx 新增规则直接对 `/api/docs`、`/api/docs/` 与 `/api/openapi.json` 实施硬拦截响应 404，消除接口模式与数据结构的公网信息泄露。
- **请求频控与防刷保护（Rate Limiting）**：Nginx 新增 `/etc/nginx/conf.d/mod_ratelimit.conf`，提取客户端真实 IP（优先解析 `X-Forwarded-For` 最左 IP，回退至 `$remote_addr`）；读接口配置 `zone=mod_api_limit`（25r/s，burst=50），敏感写入接口配置 `zone=mod_write_limit`（2r/s，burst=5），超频统一返回 HTTP 429 Too Many Requests，保障免登大屏在公网环境下的抗刷能力。
- **源站回源密钥模板化与源码彻底解耦**：移除原 Nginx 配置模板中硬编码的密钥明文，新增 `deploy/nginx/snippets/mod-origin-secret.conf.example`；生产真实密钥由运维部署至本地 `/etc/nginx/snippets/mod-origin-secret.conf`（权限 0600，不入 Git 仓库），通过 include 引用，代码库彻底消除明文凭据与豁免标记。

## KI-079 历史快照断档与吞吐量增量毛刺算法治理（2026-09-12）

- **A4/B1 历史走势采样断档与跌零治理**：底层 `rollout_status_snapshot` 除系统全量基准切片（2,000+ 组织）外，包含模拟器日常推进或增量入库产生的零星片段（5~132 条）。原 SQL 阈值（`> 100` 或无过滤）错误采纳了未推进的零星片段导致各批次上线率跌零；提升门禁至 `HAVING COUNT(*) >= 1000` 并融合当日实时批次分布，确保走势图连续平滑。
- **D 屏 operationsTrend 天量毛刺与成功率越界治理**：当历史存量回填或断档跳变导致累积差值出现非物理天量增量（如单日跳变 341 万笔）时，`build_operations_trend` 自动按当期单据/凭证规模平滑约束；同时将 `integrationSuccessPct` 严格钳位在 `[0.0, 100.0]`，消除 `850.0%` 等逻辑错误。
- **兜底快照清洗与单测兜底**：更新 `frontend/src/data/fallback-snapshot.json` 消除历史遗留的 `850.0%` 及 354 万天量毛刺，新增单元测试覆盖跳变平滑与百分比钳位；状态转为 DONE（见 [KI-079](issues/KI-079-历史快照断档与吞吐量增量毛刺算法治理.md)）。

## 2026-09-13 AI 本地代码修正（KI-080，DONE，未部署）

此节修正本文旧 AI 能力描述，原记录保留供追溯；不据旧文推断当前线上启用状态。

- 当前两个模型使用公式生成的合成标签，API 标记 `EXPERIMENTAL` / `businessValidated=false`；F 屏保留拟合分，明确尚未验证未来预测能力。风险名单仍由业务规则产生，模型只补充特征，分类与回归结果不再互相覆盖。
- 缺失/非法概率不再回填 85%/15%；成功率 0 保留；没有正向归因时返回空列表；Top 3 权重是相对占比。
- 简报按展示时区返回新鲜度；A/F 屏标记旧简报并每分钟只读刷新。LLM 输入仍为脱敏宏观数字，提示词限定摘要和待核实事项，非有限输入与异常/截断输出被拒绝。
- 摘要适配器请求前原子计数，失败也占用当日请求次数，范围明确为当前进程；不修改全局 socket 超时。该计数不能替代持久化账本或账户预算。
- 未执行部署、数据库写入、训练评分或外部模型调用。验收记录见 [KI-080](issues/KI-080-AI-OUTPUT-TRUST.md)。

## 2026-09-13 KI-081 事务性 Outbox 与投影持久化治理（DONE，已上线）

本节修正前文基于 JSONL 的当前代码描述，历史记录保留。
- 生产 MySQL（`mod`）已完成 `sim_event_outbox_state` 与 `sim_event_outbox` 表结构初始化，模拟器快业务路径已由事务性 Outbox 全面接管（`sim_event_outbox` 与业务单据/凭证在同一 DB-API 事务中原子提交/回滚），彻底杜绝无落库事件的虚假推送；
- API 服务（`LiveProjectionBroker`）已切换至基于持久游标（`outbox:<stream_id>:<sequence>`）的数据库分页读取模式，每个连接独立维护游标，支持客户端断点续传与重连去重，游标越界/失效时显式返回 reset 指令触发前端刷新权威快照；
- 实施有界保留机制（默认保留上限 150,000 条，30 天前历史自动在后续写入事务内分批前缀清理）；退役的本地 JSONL、锁文件及 `CommittedEventJournal` 实现已清理；
- 线上 API `/api/simulator/status`（`RUNNING / SUCCESS`）与 `/api/live-projection/status`（`source_available: true`, `mode: "committed_simulation"`）均已验证就绪并稳定运行。验收记录见 [KI-081](issues/KI-081-投影事件不入库与JSONL无限增长及双轨一致性根治.md)。

## 2026-09-13 A1/B1 面板全屏缩放布局循环修复（DONE）

- **问题**：在 1920×1080 分辨率全屏模式下，A1 面板（全域建设运行总览）和 B1 面板内容会逐渐下沉放大导致显示不完整。
- **根因**：A1/B1 内容容器使用固定像素高度（`h-24`/`h-20`），但 `min-h-0` 允许收缩，在 scale 缩放时 ECharts 的 `autoresize` 检测到容器尺寸变化触发重绘，导致布局重算循环。
- **修复**：
  - `CockpitTopBar.vue`（A1）：添加 `min-h-[96px] max-h-[96px] overflow-hidden`，各 section 也加 `overflow-hidden`
  - `CommandBand.vue`：添加 `min-h-[96px] max-h-[96px] overflow-hidden`
  - `OverviewBand.vue`（B1）：添加 `min-h-[80px] max-h-[80px] overflow-hidden`
- 通过同时设置 min-h 和 max-h 锁死容器高度，阻断 autoresize 与 scale 的交互循环。

## 2026-09-13 全局滚动条深色主题适配（DONE）

- 为大屏深色风格添加统一的自定义滚动条样式（6px 窄轨道 + 半透明滑块）
- 颜色 token 定义于 `theme.css`：`--color-scrollbar-thumb` / `--color-scrollbar-thumb-hover`
- 同时支持 Webkit（Chrome/Edge/Safari）和 Firefox

## 2026-09-13 CI/CD 安全加固与模拟器重启 ID 缓冲治理（KI-082 与 KI-083，DONE）

- **CI/CD SSH 严格主机校验与部署密钥治理（KI-082）**：
  - 提取 USA 生产机公钥指纹配置到 GitHub Secrets `USA_HOST_KEY`；`.github/workflows/quality.yml` 的 deploy job 在存在该 Secret 时自动写入 `~/.ssh/known_hosts` 并启用 `StrictHostKeyChecking=yes`，消除 MITM 中间人攻击隐患；
  - 增强发布健康探针：增加 `/api/dashboard/snapshot` 契约字段探测；部署成功后自动通过 `build_fallback_snapshot.py` 刷新 fallback 快照并输出至当前 release 目录（`${MOD_PROJECT_ROOT}/backend/releases/$TS/fallback-snapshot.json`），解决降级快照长期陈旧问题；
  - 治理 `scripts/project/publish.sh`：彻底移除抓取 Nginx 配置文件解析回源密钥的逻辑及所有 `# secret-scan: allow` 豁免标记，回源密钥仅从环境变量 `CLOUDFRONT_ORIGIN_SECRET` 读取，未配置时自动通过 SSH/本地直连 127.0.0.1:8100 执行探针；密钥安全扫描保持 0 告警；
  - 验收记录见 [KI-082](issues/KI-082-CICD安全加固与发布能力收敛.md)。
- **模拟器重启 ID 竞态与自愈熔断消除（KI-083）**：
  - 根因：`mod-simulator` 重启时，`IdAllocator` 读取 `MAX(id)` 与旧进程在途未提交事务存在时间窗口竞态，导致分配与已落库记录冲突并触发 `Duplicate entry`，连续 3 次失败引起 `FAIL_CLOSED_TRIPPED` 熔断；
  - 修复：在 `simulation/engine_context.py` 中引入 `DEFAULT_ID_RESTART_BUFFER = 100`，规范已上线组织基线范围（`SQL_LAUNCHED_STATUSES`），重启加载基线读取 `MAX(id)` 时自动增加缓冲，避开边界碰撞；在 `simulation/runtime_service.py` 写入异常回滚分支中重置 `_fast_baseline = None` 与 `_fast_allocator = None`，保证后续周期自愈重试时重新从数据库获取最新基线与缓冲分配器，避免死循环递增冲突；
  - 验收记录见 [KI-083](issues/KI-083-模拟器重启ID分配器竞态导致短暂熔断.md)。

## 2026-09-13 大屏顶栏实时秒级时钟与离线兜底快照更新（DONE）

- **顶栏实时时钟动态秒级跳动**：大屏头部右侧时钟由原本绑定静态快照 `meta.generatedAt` 时间戳改造为基于 `ref(new Date())` 与 1 秒定时器的动态时钟（`App.vue`），秒数持续跳动；同时在组件卸载时安全清理定时器，Tooltip 明确展示「当前时钟（实时跳动） · 快照时点：...」，并补齐单元测试。
- **离线兜底快照更新**：通过 `scripts/project/build_fallback_snapshot.py` 将前端内置兜底快照 `frontend/src/data/fallback-snapshot.json` 更新为 2026-09-13 线上最新数据，消除首屏冷启动短暂呈现历史旧日期的视觉跳变。

## 2026-09-13 彻底停用 GitHub Issues 与同名仓库纯净重建（ADR-0014，DONE）

- **彻底清除与停用 GitHub Issues**：根据用户决策与 [ADR-0014](decisions/0014-停用GitHub-Issues统一使用本地KI问题跟踪体系.md)，彻底物理删除旧 GitHub 仓库并重建同名纯净仓库（`7893/mod`），在仓库创建时显式启用 `--disable-issues` 彻底禁用 Issues 功能；移除 `.github/ISSUE_TEMPLATE/` 目录；所有问题追踪统一在本地 `docs/KNOWN-ISSUES.md` 与 `docs/issues/` 闭环。
- **仓库机密管理纪律**：在新建仓库完成初始推送后，立即通过安全通道重新注入 CI/CD 所需的 4 项部署机密（`USA_HOST`、`USA_USER`、`USA_SSH_KEY`、`USA_HOST_KEY`），严格保证生产环境自动部署流水线不中断。

## 2026-09-13 生产机 Fail2ban 防火墙加固、SSH 复用与 CHANGELOG 刷新（DONE）

- **USA 生产机 Fail2ban 加固**：排查并解封因误扫被拉黑的开发节点，在 USA `/etc/fail2ban/jail.local` 中配置 `ignoreip` 信任白名单（覆盖回环、VCN 私网网段、开发机与跳板机），并将 `mode` 从激进的 `aggressive` 调整为 `normal`，根除握手探针导致的误封问题。
- **CI/CD 连接多路复用**：在 `.github/workflows/quality.yml` 中为部署任务配置 OpenSSH `ControlMaster`（`ControlMaster=auto`, `ControlPersist=120s`），并在任务结束时安全清理控制连接，将多次短时高频 SSH 握手收敛为单条长连接多路复用。
- **CHANGELOG 全量刷新与 v0.9.0 标签发布**：使用锁定的 `git-cliff 2.13.1` 工具链，正式确立并发布项目首个语义化版本标签 `v0.9.0`，将包含六屏大屏、500 万真实凭证、SWR 异步快照及 KI-001~KI-083 全部治理提交系统化归入 `v0.9.0` 章节入册。

## 2026-09-13 生产致命缺陷与高可用短板治理（KI-084，DONE）

- **写接口只读模式拦截与防穿透（历史止血方案）**：当时针对生产 `mod_readonly` 账号为在线派单/研判增加 403 降级，避免未捕获的 500；2026-09-21 KI-092 进一步删除展示端按钮、写路由及专用服务函数，现行 API 以“不暴露写入口”取代运行时拦截。
- **SSE 连接池扩容与单飞读取合并（Single-flight）**：在 `backend/app/live_projection/outbox.py` 中将 Outbox 引擎连接池扩容（`pool_size=4, max_overflow=6, pool_timeout=5`），并在 `backend/app/live_projection/broker.py` 中引入并发游标单飞合并机制（`_inflight`），相同游标的多客户端轮询共用单个底层读任务，消除大屏多开造成的 `QueuePool limit of size 4 overflow 0 reached` 连接池溢出与 502 断流。
- **Uvicorn 多 Worker 与零停机平滑热重载**：在 `scripts/project/run_unified.py` 中为 API 统一运行时启用 Uvicorn 原生多进程支持（默认 `--workers 2`，支持 `MOD_API_WORKERS`），并在主守护器中实现 `SIGHUP` 信号监听与安全向下透传；在 `deploy/mod.service` 增加 `ExecReload=/bin/kill -HUP $MAINPID`，并在 `scripts/project/publish.sh` 中优先采用 `systemctl reload`，使部署更新通过滚动重启 Worker 实现零停机平滑过渡，消灭服务重启造成的 3~8 秒 502 Bad Gateway 窗口。
- 详细复盘与核验记录见 [KI-084](issues/KI-084-生产致命缺陷与高可用短板治理.md)。

## 2026-09-13 核心架构缺陷与数据安全治理（KI-085，部分修复）

- **Outbox 清理逻辑与业务事务解耦（#3）**：将 `backend/app/live_projection/outbox_writer.py` 中的历史事件清理从 `append_outbox` 主事务剥离，新增 `prune_outbox_deferred()` 函数在业务事务提交后异步执行，消除 DELETE 操作对核心写入路径的锁争用。
- **dual_run_result 索引优化（#5）**：新增 `scripts/project/add_dual_run_result_index.py` 迁移脚本，为 `dual_run_result` 表添加 `(check_date, check_type, result)` 联合索引，消除双轨对账聚合查询的全表扫描。
- **生命周期状态落盘优化（#7）**：在 `simulation/runtime_service.py` 中移除 `_save_evolution_state` 的 `indent=2` 格式化和同步 `os.fsync()`，文件体积从 ~2.1MB 降至 ~1.4MB，消除每周期数百毫秒的磁盘阻塞。
- **备份密钥安全警告（#9）**：（已随 [KI-095](issues/KI-095-项目级R2备份链路退役.md) 退役，项目级 R2 备份链路不再维护。）
- **AI Prompt 财经术语约束（#10）**：在 `backend/app/integrations/cloudflare_ai.py` 中新增 `FIELD_NAMES_CN` 中英文术语映射，System Prompt 注入"会计凭证严禁翻译为优惠券"约束，杜绝大模型英文直译偏差。
- **前端调态临时性提示（#12，历史方案）**：当时在 `EntityEditDrawer.vue` 中提示调态仅为临时会话；2026-09-21 KI-092 已删除该抽屉及全部调态入口，不再展示不可兑现的保存能力。
- **Nginx 静态入口防缓存策略（#13）**：在 `deploy/nginx/mod.conf.example` 中为 HTML 文件添加专项 location 块，强制 `no-cache, no-store, must-revalidate`，杜绝发版后 ChunkLoadError。
- **发布脚本依赖同步（#14）**：在 `scripts/project/publish.sh` 和 `.github/workflows/quality.yml` 中增加 `pyproject.toml`/`uv.lock` 同步及 `uv sync --frozen` 步骤，确保生产环境 Python 依赖与代码同步。
- 详细问题清单与核验标准见 [KI-085](issues/KI-085-核心架构缺陷与数据安全治理.md)。

## 2026-09-13 中度隐患与数据库性能技术债务治理（KI-086，部分修复）

- **连接池会话变量初始化优化（#3）**：将 `backend/app/db.py` 中每次连接检出时执行的 `SET time_zone` 和 `SET use_secondary_engine` 移至 SQLAlchemy `connect` 事件钩子，仅在物理连接建立时执行一次，消除每个 HTTP 请求 2 次冗余网络往返。
- **daily_stats 基线降级真实化（#4）**：移除 `simulation/simulation_writer.py` 中的硬编码假数据降级（`2000` 单位、`26713` 用户），改为从 `org_unit` 和 `sys_user` 基础表执行 `COUNT(*)` 查询获取精准事实基线。
- 详细问题清单见 [KI-086](issues/KI-086-中度隐患与数据库性能技术债务治理.md)。

## 2026-09-17 全局与组件内嵌图表字号体系优化

- **全局字体梯队放大（+2px）**：全局 CSS 变量体系（`theme.css`）与基础图表主题（`charts/*.ts`）全面上浮 2px（`xs: 13px, sm: 14px, md: 16px, lg: 18px, metric: 20px, kpi: 26px`）。
- **组件及视图内嵌图表微小字号补齐**：补齐 `CockpitTopBar.vue`（A1 面板业务单据/会计凭证/接口集成字号与数值由 9px 提升至 11px，微调 `grid` 边距防遮挡）、`ModelContractCard.vue`、`OverviewTrendChart.vue`、`ChinaMap.vue` 以及各业务视图（Construction、Insights、Issues、Rollout）中散落硬编码的微小字号（9~11px 统一定向提升 2px 至 11~13px），彻底消除 10px 及以下微小字号，保障大屏全域视觉清晰可读。
- **2026-09-20 Token 与物料化治理（DONE）**：ECharts 字号已收敛到 `charts/tokens.ts` 的 `CHART_FONT`，既有样式检查器阻断新增裸 `fontSize`；A~F 六屏图表及共享 `CompositionBar` 均已通过 `ChartCanvas` 渲染，中国地图保留专用交互外壳，统一画布补齐加载、错误、空态、autoresize 与语义点击透传。源码中仅统一画布及其适配契约测试直接依赖 `vue-echarts`；用户确认现行布局后，两档固定场景基线已更新，22 项浏览器回归全部通过，KI-099/100 关闭。
- **2026-09-20 C6 请求一致性治理（历史上线形态，读路径已被 2026-09-21 统一投影取代）**：当时为独立组织分页请求补了取消与最新响应保护；现行 C5 已不发起该列表请求。2026-09-21 KI-092 进一步删除调态编辑与展示 API 写路由。
- **2026-09-21 六屏信息架构治理（DONE）**：KI-102 允许合并没有独立决策价值的历史 Zone；A1 已改为五域导航摘要，A3/A8 收敛进省域摘要与行动队列，D1/D2 合为唯一端到端业务链路；B 屏删除同源雷达和总览/台账整页互斥，B6 台账预览常驻，完整台账进入宽抽屉；C 屏合并批次当前/历史面板，省域与联系人切到缺口视角；E1/E3 不再重复合规构成，F1 不再复制 F3 风险分布和 F4 模型评分。首轮代码随 `0e56932` 部署；用户确认现行布局后，1920×1080 / 1366×768 两档基线更新，22 项浏览器回归全部通过。
- **2026-09-21 展示 API/UI 只读收口（KI-092，DONE，已部署）**：B/C 单位台账删除调态按钮、编辑抽屉和本地伪审计；合规治理抽屉只展示状态、历史研判与流水。API 删除单位更新、在线派单、在线 AI 研判三个无鉴权写路由及专用死代码，并以安全回归测试锁定路径不存在。模拟器、治理推进器与后台 AI 回填继续由独立写进程承担。提交 `d987b35` 经 GitHub Actions 运行 `35602584742` 发布为 `20260921-125918`；生产健康、12/12 HeatWave、模拟器新鲜心跳、快照、静态资源与禁止索引响应头复验通过。
- **2026-09-21 A 屏标题与实时数字微调（已部署，人工视觉验收待完成）**：现行架构已退役 A3，第二块左栏面板编号为 A4；A2/A4 改为短标题常显、完整说明在整条标题栏悬停展示。A6 数字矩阵已居中并接入共用缓动数字；SSE 已提交事件只叠加晚于当前权威快照的单据/凭证增量，快照时间追上后自动撤销临时叠加，避免实时感缺失或重复计数。提交 `9493f48` 的质量门、生产部署、API 健康探针与快照契约探针均已通过。
- **2026-09-21 A1/A2/A6 指标职责去重（已部署）**：A6 独占今日单据、今日凭证与实时投影增量；A2 默认展示全国建设完成率、纳入单位、已上线和双轨运行，地图选省后原位切换为该省同口径汇总；A1 业务运行入口不再重复今日单据数字，只保留端到端业务语义和专业屏入口。提交 `dc55ef2` 的质量门与生产 Deploy 已成功。
- **2026-09-21 A2 六项地域摘要（本地待提交）**：A2 在既有四项上增加由纳入单位和已上线数直接推导的上线率、尚未上线，采用 3×2 居中布局；默认读取全国汇总，地图选省后六项整体切换为该省同口径数据，仍不复制 A6 的今日指标。
- **2026-09-21 面板居中与读数微调（已部署，人工视觉验收待完成）**：A1 五域、A2 指标和 D1 链路/结构指标统一按分区居中；A 左栏比例由 40:60 调为 55:45，缩减信息密度偏低的 A4；B2/C2 热力矩阵数值由图表轴字号提升为正文数字号；D7 恢复左 5 / 右 7，并将后端未返回的离线稽核结果明确显示为「未核验」，不虚报 0。最新提交 `bfa02e9` 的 GitHub Actions 质量门与 Deploy 作业均已成功；本轮历史口径见[部署收口前切片](history/2026-09-21-FRONTEND-REFACTOR-PRE-DOCUMENT-CONVERGENCE.md)。
- **2026-09-21 六屏主面板连续编号（本地待提交）**：新增 ADR-0019，仅取代 ADR-0017 的旧编号保留条款；当前主画布按每屏现有面板从 1 连续编号。A4–A7 调整为 A3–A6，C4–C6 调整为 C3–C5，D3–D7 调整为 D2–D6；B/E/F 无空号不改名。历史文档和旧 ADR 保留当时编号，现行前端测试新增连续且不重复的约束。
- **2026-09-21 A2/A4 省域联选（本地待提交）**：A4 地图改为受控选中态，普通点击单选，Ctrl/Command 点击切换多选；A2 对所选省份的纳入、上线、双轨数量求和，并按纳入单位加权建设完成率。点击“返回全国”统一清空选择，A2 恢复权威全国汇总，地图同步取消全部省份高亮。
- **2026-09-21 A5 当日指标同口径修复（已部署）**：今日单据与今日凭证统一读取同一条 `daily_stats` 业务日记录，A5 标题栏明确显示统计日期；D2 当天趋势复用该记录，避免模拟器持续写入时同一响应出现数笔漂移。省域单据增量同步改为快照业务日，不再把前一完整日单据与当日凭证并列为“今日”。提交 `11e19a6` 的质量门、生产部署及线上同日口径探针均已通过。
- **2026-09-21 审批/制证拟真链路与 D7（已部署）**：第三行把 D6 的规则区、D6 的覆盖图与 D7 流转矩阵
  作为一个整体按内容量分配；外层 D6:D7 为 9:3，D6 内部为 7:5，三块约占整行 44%/31%/25%。
  含主值、单位、合规率和异常状态的规则区获得最大面积，简值流转矩阵获得最小面积。D7 以 2×3
  事实矩阵展示新数据的待审核、待制证、今日驳回、今日已制证、平均审核/制证时长。
  新模拟单据不再同周期机械生成一张凭证，而是经过工作日/节假日容量、稳定长尾时延与金额相关驳回阀门；
  制证支持 1:1、同单位 N:1 合并和少量 1:N 拆分。新链路用 `正式业务·拟真审批链` 隔离，历史数据库
  不回填、不重算；单据/凭证/集成按各自真实发生日期更新 `daily_stats`。提交 `7601fc8` 的质量门与
  Deploy 均成功，线上已观测到单据/凭证日增分离、待审核与待制证队列推进，API 与模拟器探针健康；
  详见 [ADR-0020](decisions/0020-新业务采用分阶段审批制证链路.md)。此前 5:5 与 7:5 均为已被当前
  内容量契约取代的上线形态。
- **2026-09-21 AI 日报完整日口径修复（当前实现）**：每日 00:30 读取上一完整自然日的单据/凭证日增，
  以该日期作为 `briefing_date` 生成日报；例如 09-21 00:30 生成的是 09-20 日报。首页常显“AI 日报 · 09-20”，
  悬停再显示 09-21 00:30 的生成时点；当日实时增长仍只由权威快照与实时投影展示。历史文本不回写，读取端
  排除晚于上一完整自然日、以及生成日与统计日相同的旧口径记录。详见
  [ADR-0021](decisions/0021-AI简报与实时指标按时点分层.md)。
- **2026-09-21 关键路径性能复核（只读）**：生产机内部热快照约 8–10ms；公网热请求约 0.31–0.33s，
  但首轮 824KB JSON（gzip 约 117KB）测得 1.62s。C5 单位台账接口生产机内部五轮约 0.38–0.88s，
  经公网后默认/批次/省份/关键字场景多次超过 1s，尚不能宣称端到端全部载入均满足 `<1s`。
  当前根因是 20 行分页仍重复执行联系人窗口计算与 `dual_run_result` 全量分组，同时主快照已携带全量单位又由
  C5 二次请求。HeatWave 免费层已命中不等于单核 GROUP BY 自动低于 1s；后续应优先消除重复载入并把分组结果预聚合。
- **2026-09-21 C5 性能路径收口（已部署）**：提交 `7a5193c` 删除 C5 二次列表请求和五表重算，使单位台账读取时间由统一全景快照决定。GitHub Actions 运行 `35596006939` 的 Quality/Deploy 均成功，应用代码首次上线 release 为 `20260921-115005`。经授权的看门狗补载 `sys_user`、`data_readiness`、`daily_stats` 后，HeatWave 已由 9/12 恢复为 12/12 `HEALTHY`；生产机内部热快照实测 7.3ms，兼容单位分页接口实测 3.7ms。业务服务、模拟器、HeatWave 定时器与公网禁止索引响应头验收正常。
- **2026-09-21 存量 KI 看板重置（ADR-0023）**：项目 Owner 因不再持有历史 KI 的完整业务语境，决定终止追踪当时全部 8 个活跃条目；当前看板无 OPEN / IN-PROGRESS KI。此次 `DONE` 不代表技术验收或风险消失，后续只在同类问题以当前可复现故障、失败测试、生产或用户证据重新出现时，使用新编号登记；历史条目不重开、不据此自动施工。

## 2026-09-23 开源准备与安全治理（KI-103～105）

- **KI-103（DONE）**：当前受跟踪树已完成生产网络与云资产标识脱敏，新增扫描器进入
  pre-commit、`make doc-check` 与 CI；运维脚本不再隐式访问生产设施。经 Owner 授权的源站只读审计确认：
  回源密钥门对缺失/错误值返回 `403`、正确值健康探针返回 `200`，后端端口只监听回环，SSH 为公钥模式且
  禁止密码与 root 登录，Fail2ban 正常，敏感配置权限为 `0600`。主机没有启用 UFW 且 iptables INPUT
  默认策略并非 DROP，但未放行后端端口，回环绑定与 Nginx 回源密钥构成现行边界。可达 Git 历史只读审计
  覆盖 375 个提交和 2,361 个文本 blob，其中 130 个历史 blob 命中资产标识规则且输出未回显原值。
  Owner 已明确选择不重写既有公开历史，并接受资产标识持续可得的残余风险；若后续证明任何历史值是
  可用凭据或能绕过现有边界，仍须立即撤销、轮换或加固。
- **KI-104（DONE）**：治理文件已按“公开源码 + 审阅 Pull Request”的展示型模式收敛，Issues 与
  Discussions 保持关闭；GitHub Private Vulnerability Reporting 已经授权启用，并以未登录外部视角确认
  **Report a vulnerability** 入口可见。`main` 已启用分支保护：外部变更需经 Pull Request、1 次审批、
  最新主线同步与 GitHub Actions `check` 门禁，提交要求签名，普通贡献者不得删除或强推；管理员保留
  受控紧急绕过能力。
- **KI-105（DONE）**：公共质量入口、路径推导、生产依赖清单以及无数据库/普通 MySQL/HeatWave 模式
  已解耦并通过回归；容器文件作为非阻塞便利能力保留，当前机器无容器运行时，因此不声称已完成容器实测。

## 操作边界

2026-09-11 harness 减薄补充：/pre-flight 的注册已移到全局 Pi 扩展，MOD 旧注册块注释保留，
不再承担通用命令编排；业务专用工具和测试门禁不变。

2026-09-11 harness 会话入口补充：Pi `/pre-flight` 已改为复用公共会话检查适配器，
默认计划、显式 --run 执行；调查模式不能通过该命令启动检查。终端 make/CLI 仍是独立入口。

2026-09-11 本机 harness 接入：公共包位于 `${HOME}/local-harness/`，全局 Pi 加载公共扩展，
MOD 专属工具只由项目自动发现。当前入口改为按领域读取，旧入口完整保全；检查按计划运行并返回摘要与日志位置。
说明与限制见[本地 Harness](development/LOCAL-HARNESS.md)。该项仅变更本地开发工具，未发布生产。

2026-09-19 本机 harness 体系规范化迁移：公共包由 `${HOME}/local-harness/` 迁移至 `~/.local/share/harness/`，
遵循 Linux XDG 规范；提供系统全局命令 `harness`；项目 `scripts/project/pre_flight.sh`、`AGENTS.md` 及相关接入文档升级为直接调用全局 `harness`，
保留本地脚本容灾回退。该项仅优化开发环境基础设施与 CLI 规范，未变更生产运行逻辑。

任务范围补充：公共 harness 支持 investigate/repair/accept 及目标 KI 映射；KI-076 与 KI-079 已完成验收与关闭。

- 不运行历史协作状态机，不新增其中的任务或状态记录。
- 临时脚本必须遵守 `development/CLI-SCRIPT-POLICY.md` 的 CLI 专属目录制度。
- 实时投影的展示语义、事件链和多实例限制以 `development/LIVE-PROJECTION.md` 为准。
- 不部署历史 Cloudflare Worker。
- 不修改冻结 CSV，不重复运行历史全量导入工具。
- 数据库写入、服务启停、Nginx 和云资源操作仍需明确确认；生产发布部署默认通过 GitHub Actions CI/CD 流水线（push 至 main 分支触发 Quality gates 自动通过并部署）；本地脚本 `scripts/project/publish.sh` 保留为应急/直连备用发布通道，同样必须由项目 Owner（用户）或主控 Agent 明确授权后方可执行。
- 当前默认改进范围是本地代码、测试、文档与开发工具。
 
