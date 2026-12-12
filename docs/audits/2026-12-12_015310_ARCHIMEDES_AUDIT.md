# Archimedes Architectural Distillation & Independence

Đánh giá kiến trúc và đề xuất nhiệm vụ R&D — **2026-12-12 01:53 UTC+07**.

## Kết luận và phạm vi

**Nên theo đuổi hướng này.** Dựng lại một profile Hermes và sở hữu một agent architecture có thể vận hành khi Hermes/Nous không còn tồn tại là hai tiêu chuẩn engineering khác nhau. Archimedes đã có logic riêng đáng giữ, nhưng bản phân phối hiện tại vẫn cần host Hermes để cung cấp phần lớn agent harness. Độc lập kiến trúc chưa được chứng minh.

Founder đề xuất tên nhiệm vụ và mục tiêu; báo cáo này làm rõ hiện trạng, thiết kế đích và acceptance gates để xem xét. Đây là review/proposal, chưa phải quyết định thực thi toàn bộ chương trình. Không triển khai preservation, extraction, runtime thay thế hoặc migration trong lượt này.

Baseline **FRESH**: repo `audit/architecture-2026-12-11@af12a91ff9faba644d8ad7ef6e29d54d3abd6339`; tracked files sạch trước thay đổi tài liệu, có 45 duplicate untracked được giữ nguyên. Không fetch remote: trạng thái nhánh remote/PR hiện hành **UNKNOWN**. Audit trước: [2026-12-11](2026-12-11_215058_ARCHIMEDES_AUDIT.md). Không đọc profile/process/DB đang chạy; mọi nhận định về instance ngày 11/12 chỉ là **HISTORICAL**.

Bằng chứng chi tiết nằm ngoài Git: `$HOME/.local/share/archimedes-audit/independence-20261212T015341+0700/`. Receipt giữ command/time/exit/output hashes và hashes của các source đã chọn; không thu raw chat, secret hoặc private experiment data. `FRESH` = kiểm source/check trong lượt này; `HISTORICAL` = báo cáo trước; `INFERRED` = kết luận thiết kế có giới hạn; `UNKNOWN` = chưa có bằng chứng. PASS/FAIL/NOT_RUN là kết quả từng check, không phải điểm readiness toàn hệ thống.

## 1. Định nghĩa độc lập có thể kiểm chứng

| Cấp độ | Tiêu chí | Hiện trạng |
|---|---|---|
| Tái dựng bản phân phối | Repo + dependency pins dựng lại được clean starter | M2 **HISTORICAL** cùng host; payload hash PASS **FRESH** |
| Không phụ thuộc upstream còn online | Source/build inputs được bảo toàn ngoài quyền kiểm soát upstream; restore/build khi chặn Nous/Hermes và nguồn tải gốc trong scope | **NOT_RUN**; đường fetch hiện vẫn dùng upstream |
| Không cần Hermes app/host | Archimedes có entrypoint, session loop, context, memory, tools, continuity và control của mình; không cần cài/chạy Hermes bên ngoài | **NOT_RUN**; host replacement chưa có |
| Boot trên thiết bị mới | Artifact đủ inputs, onboarding rõ, chạy workflow và recovery trên target OS/CPU mới được công bố hỗ trợ | **NOT_RUN**; “anyone” không thể hiểu là mọi OS/phần cứng/model đều được hỗ trợ |

Hai phép thử quyết định khác nhau: **upstream biến mất** và **Hermes không được cài**. Fork/vendor nguyên Hermes có thể đạt phép thử đầu sau khi bảo toàn đủ dependency closure, nhưng tự nó chưa đạt phép thử thứ hai. Đổi model endpoint cũng chưa thay thế agent harness.

Độc lập không đòi xóa nguồn gốc Hermes hoặc viết lại mọi dòng. Có thể giữ implementation tốt dưới dạng module do Archimedes quản lý, với dependency graph, interface, test, license và trách nhiệm bảo trì rõ. Mục tiêu là không cần Hermes như một sản phẩm/runtime bên ngoài. Standard libraries, model provider, OS và optional tools vẫn là dependency được công khai và có hợp đồng riêng.

Clean boot và chuyển một working agent là hai sản phẩm khác nhau. Clean starter không mang lịch sử, learned memory, task hoặc quyền cũ. Migration cần export/import có version, snapshot nhất quán và reconciliation riêng.

## 2. Những gì source hiện tại cho thấy

**FRESH — source preservation gap.** [Lockfile](../../dependencies.lock.json) pin Hermes `a428f5344f777ccafe389c79d5b09384abef1437` và HeartBeat `0203250ece2a9c6e0ce0a7cbd5a4448f29800a49`. [Bootstrap](../../bootstrap.py) `fetch_dependencies()` fetch trực tiếp repository URL ở lockfile. `dependency_payload()` nhận checkout đúng commit, đọc exact Git objects, đưa selected skills/HeartBeat vào profile; Hermes host vẫn chạy từ checkout riêng theo [deployment](../DEPLOYMENT.md). Vì vậy có thể dùng checkout đã giữ sẵn, nhưng documented fresh-download path vẫn phụ thuộc source origin khả dụng. Không thấy tracked bundle/archive, submodule hoặc cây vendor tại các vị trí đã truy vấn. Đây không phải disk-wide backup audit; các checkout/archive riêng từng được báo cáo là **HISTORICAL**, khả năng restore hiện tại **UNKNOWN**.

**FRESH — phần Archimedes đã sở hữu.** Goals/INDEX, work records, Deal Desk, offline SQLite controller, behavioral-memory experiments, metering storage và bootstrap là nền tảng có thật. [CLI](../../archimedes/cli.py) hiện dùng [ModelDouble](../../archimedes/model.py) và [FixtureTool](../../archimedes/tool.py); chưa phải general-purpose independent agent loop. Đường mặc định của CLI còn nằm dưới `.hermes`. Fixture chạy được không có host không chứng minh agent đầy đủ chạy được không có host.

**FRESH — host contracts còn cụ thể.** [Goal context](../../integrations/hermes-goal-context/__init__.py) dùng `get_hermes_home` và `register_system_prompt_section`; [meter](../../integrations/archimedes-resource-meter/__init__.py) nhận hook từ Hermes. [Model transport](../../mechanisms/behavioral-memory/model_transport.py) dùng auxiliary client/provider routing của Hermes. [Gmail](../../tools/deal_desk/gmail_adapter.py), [outbound](../../tools/deal_desk/outbound.py), [scheduled](../../tools/deal_desk/scheduled.py) và [cron receipts](../../tools/deal_desk/runtime.py) dựa vào config/session/cron contracts của host. [Awareness keeper](../../mechanisms/awareness/keep_pilot_attached.py) gọi `hermes gateway attach`. Lazy imports trì hoãn dependency, không loại bỏ nó.

Đường tiêu biểu hiện nay: Hermes entry/session → plugin context → host memory/skills/model/tool dispatch → adapter → receipt/checkpoint. Controller riêng có lifecycle semantics nhưng [capability map](../CAPABILITY_MAP.md) nói rõ nó chưa đứng trước mọi Hermes inference/effect. Không được mang khoảng trống này sang runtime mới rồi gọi là parity thành công.

## 3. Bản đồ coupling và tổn thất cần tránh

| Capability / phần sở hữu | Dependency hiện tại | Seam và công việc đề xuất | Tổn thất / bằng chứng cần có |
|---|---|---|---|
| Persona, goals, INDEX, knowledge | File/path conventions | **DATA_PORTABLE**: versioned intent + resolver | Missing/hash mismatch phải visible; actual context delivery, bounded reads |
| Context assembly | Hermes callbacks, prompt/session lifecycle | **ADAPTER_REQUIRED**: ContextBuilder + Session contract | Mất goal, sai precedence/truncation, cached prompt; startup và resumed-session tests |
| Work store, controller, Deal Desk state | SQLite, filesystem locks; một số `.hermes` defaults | **DATA_PORTABLE + ADAPTER_REQUIRED**: State/Checkpoint + explicit instance root | Version races, pending/unknown mất dấu; replay/recovery và target lock tests |
| Memory, retrieval, compression | Hermes stores/search/context management | **HARNESS_REPLACEMENT_REQUIRED**: MemoryStore/Retriever + compression policy | Quên provenance, sai recall, summary mất dữ kiện; retrieval/continuity cases và held-out tasks |
| Skills, review, promotion | Hermes discovery/ledger/write approval/curator | **HARNESS_REPLACEMENT_REQUIRED**: SkillRegistry + reviewed Promotion contract | Nạp thiếu skills hoặc tự nhận quyền từ memory; discovery, rejection, rollback tests |
| Agent loop, model, child lifecycle | Hermes provider/session/tool loop và handoff | **HARNESS_REPLACEMENT_REQUIRED**: ModelPort + bounded SessionRunner | Tool-call IDs/streaming/cancellation/usage sai, child mất goal/stop; deterministic protocol cases rồi bounded runtime study |
| Tool/MCP/connector execution | Hermes registry, config, gateway, credential resolution | **ADAPTER_REQUIRED** và host dispatch extraction | Sai principal/account, bypass gate, duplicate effects; exact-intent receipts, revoke và uncertain-outcome tests |
| Wakes, roles, protected own time | HeartBeat + Hermes sessions/cron/gateway | **HARNESS_REPLACEMENT_REQUIRED**: durable Event/Scheduler port + resource admission | Lặp wake, hồi sinh stopped lane, own-time mất scope; restart/duplicate/expiry/stop tests |
| Metering/observability | Hermes request/auxiliary hooks | **ADAPTER_REQUIRED**: attempt/effect/usage events do runtime sở hữu | Bỏ sót retry/review/child calls; correlation, unknown usage, independent reconciliation |
| Install/update/rollback | Own bootstrap + upstream source/environment + POSIX assumptions | **ADAPTER_REQUIRED**: owned artifact/build/instance layout | Cache máy cũ, thiếu native/wheel/assets, overwrite user state; restore/build/update/rollback ở đích |

Phân loại dựa trên source repo và capability map; chưa khảo sát mới từng file của toàn bộ upstream. Coupling ẩn trong optional plugins, native tools và transitive dependencies còn **UNKNOWN**. Cần inventory thực tế trước khi ước lượng effort hay cam kết feature parity.

## 4. Kiến trúc đích đề xuất

```mermaid
flowchart TD
  O[Operator: start, stop, grants, budgets] --> C[Archimedes control plane]
  E[CLI / optional UI / durable events] --> C
  C --> R[Archimedes session runner]
  R --> I[Versioned intent and context builder]
  R --> M[Memory, retrieval, skills and checkpoints]
  R --> P[Model port]
  R --> G[Tool and effect admission]
  C --> G
  G --> A[Local tools / MCP / connector adapters]
  R --> V[Attempt, usage and outcome observatory]
  A --> V
  V --> M
  S[Durable scheduler] --> C
  H[Optional Hermes compatibility adapter] --> C
```

Đây là thiết kế đề xuất, chưa implemented. Core sở hữu session/event identities, context precedence, durable state và mọi điểm admission. Scheduler/UI/compatibility adapter đi qua cùng control plane; memory/model text không thể cấp quyền. Stop từ chối admission mới, hủy công việc đang chạy khi transport hỗ trợ, và ghi UNKNOWN cho request/effect không biết kết quả; không hứa hoàn tác tác động đã được nhận trước stop.

Không cần bắt đầu bằng microservices, framework lớn hoặc runtime vendor thứ hai. Một process, storage local và CLI nhỏ có thể đủ cho lát cắt đầu. Từng interface được rút từ mechanism và caller thực, thay vì thiết kế một abstraction “universal agent” trước khi hiểu Hermes. Hermes có thể tiếp tục là compatibility adapter trong quá trình chuyển tiếp; không nằm trong dependency path của standalone target.

## 5. Chương trình R&D và acceptance gates

### P0 — Preserve and recover

Giữ immutable source snapshot/Git objects của đúng hai commit đã pin; ghi rõ phạm vi history, patches/local deltas và upstream docs/tests cần thiết. Kiểm tra submodule/LFS/generated assets/release binaries nếu có, không giả định `git bundle` bao hết. Bundle có thể shallow: phải ghi rõ và verify không thiếu prerequisite. Giữ license/NOTICE và source-to-derived provenance. Không lưu credential, session, instance DB hoặc private chat vào archive public.

Lập build-input inventory: Python/toolchain, `uv`/package locks, transitive source hoặc wheel theo target, optional native/JS dependencies/assets thuộc capability đã chọn. Lockfile không tự chứa bytes của package. Chọn nơi lưu/mirror do project kiểm soát, có bản dự phòng và restore drill; GitHub fork duy nhất không phải toàn bộ preservation strategy.

**Gate P0:** restore đúng source/hash và dựng dependency environment cho target scope từ artifact đã giữ, với source origins bị chặn và cache gốc vắng mặt. Ghi rõ source-only hay build-complete; chưa gọi preservation hoàn chỉnh nếu mới giữ repo. Phase này có thể vẫn chạy Hermes đã bảo toàn và chỉ chứng minh upstream survivability.

### P1 — Mechanism atlas and characterization

Truy từng cơ chế: entry/callers → input/state → transitions/side effects → output/receipt → recovery. Inventory cả import, path/env, DB schema, callback, prompt precedence, thread/async/process, provider error/retry/cancellation, secret source và OS assumptions. Mỗi mechanism có owner, dependency list, license, upstream source pin, proposed seam và downstream consumers.

**Gate P1:** chọn một minimum capability set, lập bảng **PRESERVE / INTENTIONALLY_CHANGE / DEFER**, frozen synthetic fixtures và behavioral contracts trước extraction. Không lấy mọi lỗi cũ làm hành vi phải sao chép; mọi khác biệt về authority, stop hoặc outcome cần ghi rõ. Ngoài scope không được biến mất âm thầm.

### P2 — First independent vertical slice

Boot từ instance root riêng → kiểm/nạp canonical goal → bounded context + scoped memory/skill → scripted model turn → một local fixture tool → durable receipt/checkpoint → restart → resume hoặc stop theo operator state. Không yêu cầu external connector, UI hoặc child process để chứng minh lát cắt này.

Trích xuất implementation tốt của Hermes cùng các dependency nội bộ cần thiết; giữ shim tương thích để đối chiếu. Viết lại phần cần thay đổi có lý do. Biến controller prototype thành cơ sở admission nếu contracts phù hợp, không giả định hiện nó đã là full agent kernel. Runtime target có entrypoint/package của Archimedes; không shell-out, import hay dùng registry/service từ một bản Hermes cài ngoài.

**Gate P2:** fresh environment chỉ có artifact và prerequisites đã khai báo; chặn truy cập original roots và kiểm process/import/file/network dependencies; lát cắt chạy mà không có Hermes installation. Scripted model PASS chỉ là offline protocol proof. Một bounded model run vẫn cần provider/model/budget được chốt riêng và không thể được suy ra từ fixture.

### P3 — Equivalent contracts and measured behavior

Chạy cùng fixture qua Hermes reference adapter và extracted implementation. So context selection, source identity, schemas/state transitions, tool arguments/outcomes, checkpoint/replay, ordering cần thiết, stop/revoke/expiry, unknown usage/effects và bounded resources. Test missing/tampered source, duplicate event, concurrent writers, crash sau effect trước receipt, provider/tool timeout và stale authority. Không replay live traces chứa dữ liệu riêng hoặc gọi external side effects để làm characterization.

Deterministic contracts cần kết quả xác định. Với LLM, “tương đương” là performance trong sai số/tolerance định trước trên nhiều novel cases và repeated runs, với model/version, tools, retrieval inputs, budget và rubric cố định; không đòi cùng wording/token. Đo correctness, completion, source support, abstention, intervention, failure rate và tổng cost gồm review/retrieval/retries. Model availability/price UNKNOWN phải được giữ nguyên. Không tái tạo hidden chain-of-thought.

**Gate P3:** bắt buộc control invariants pass; behavior đạt ngưỡng đã chốt trước, regression/capability loss được giải trình. Chỉ bỏ dependency của từng mechanism sau gate tương ứng, có rollback. Một suite xanh không chứng minh mọi Hermes capability được thay thế.

### P4 — Expand the kernel and prove clean-device boot

Mở rộng theo dependency order thực tế: memory/compression, skill learning/promotion, delegation/handoff, scheduling/own-time, tool/MCP/connectors và surfaces cần cho minimum capability set. Có thể đổi thứ tự sau atlas. Phần defer được công bố; không phải mọi connector Hermes đều là điều kiện của v1 độc lập.

**Gate P4:** trên clean device/VM được mô tả chính xác, không cài Hermes, không original roots/caches, không dependency vào Nous services hoặc repositories: install → doctor → chosen workflow → interruption/recovery → stop → update/rollback, bảo toàn synthetic user state. Boot/fixture có thể offline; live inference dùng endpoint được operator chọn, không gọi đó là full offline intelligence. Chỉ công bố supported OS/CPU đã chạy thực; VM/container không được ghi thành second physical device.

Một working-agent migration là acceptance track riêng: export approved state có schema/provenance, quiesce hoặc consistent snapshot, reconcile pending UNKNOWN, destination lifecycle INERT, provision identity/secrets lại. Cài clean template không chuyển được toàn bộ “con người đang làm việc” của instance.

## 6. Findings ưu tiên trong scope independence

| ID / loại / mức | Trigger → tác động | Evidence / confidence | Đề xuất và acceptance |
|---|---|---|---|
| I-01 · availability gap · **High cho upstream-loss target** | Upstream hoặc package origin biến mất trước fresh build → không đủ input tải lại | **FRESH** fetch/lock/deployment + limited tracked-artifact query; high cho documented flow, backup toàn máy UNKNOWN | P0 preservation + origins-blocked restore/build; giữ scope source/build rõ |
| I-02 · architecture gap · **High cho no-Hermes target** | Không có Hermes host → mất session/context/tool/memory/scheduler harness | **FRESH** concrete contracts + capability map; high | P1/P2 seam và standalone vertical slice, sau đó expand; no hidden host delegation |
| I-03 · validation gap · **High cho parity claim** | Chỉ chuyển prompt hoặc chạy fixture controller rồi gọi tương đương agent → mất behavior/control mà không phát hiện | **FRESH** ModelDouble/FixtureTool, **INFERRED** migration risk; high | Reference characterization + declared capability set + P3 protocol/behavior gates |
| I-04 · maintenance risk · **Medium** | Chép upstream thành fork lớn nhưng không có module ownership/provenance/test → giữ được bytes nhưng khó sửa/bảo mật | **INFERRED**, chưa extraction; medium | Per-mechanism ownership, license, patch history, compatibility tests và update policy trước dependency removal |

Không có vulnerability/exploit mới được tái tạo trong review này. Independence không tự sửa efficacy, economic behavior hoặc universal effect-gating gaps.

## 7. Maturity, usefulness và destination readiness

Mức M0 = specified; M1 = implemented; M2 = locally verified; M3 = actual bounded runtime demonstrated; M4 = repeated operational validation. Không tính trung bình readiness.

| Dimension | Kết luận trong scope này | Freshness và giới hạn |
|---|---|---|
| Intent/context | M1 inspected; M2 historical host-interface | Chưa actual independent session/child delivery |
| Memory/retrieval | M1 owned experiments/data; M2 historical fixture structure | Native host services chưa được distill; recall quality UNKNOWN |
| Skills/tool integration | M1 inspected seams; M2 historical synthetic adapters | Optional tool closure và target execution UNKNOWN |
| Learning/promotion | M2 historical mechanism; efficacy UNKNOWN | Procedural artifact changes không là weight learning; chưa matched holdout |
| Continuity/recovery | M1 inspected store/control; M2 historical | Standalone session/scheduler recovery NOT_RUN |
| Lifecycle/control | M1 inspected; M2 historical bounded controller | Universal admission chưa implemented trên host; independent kernel M0 proposal |
| Observability/provenance | M1 inspected; M2 fresh payload integrity | All-call/billing reconciliation UNKNOWN; meter không phải hard cap |
| Packaging/operations | M2 fresh byte verification + historical scratch reconstruction | Upstream-loss recovery và clean-device boot NOT_RUN |
| Measured workflow efficacy | UNKNOWN | Không chạy model/workflow study trong review này |

Hiện có thể dùng source để nghiên cứu mechanism, chạy offline fixtures đã tài liệu hóa và chuẩn bị supervised artifact-only workflow sau khi provision đúng. Enterprise use có thể lấy một workflow nghiên cứu nội bộ làm target, nhưng tenant/access isolation, secrets, support và delivery quality phải được kiểm riêng. Profile không phải OS sandbox; độc lập vendor không tự tạo enterprise readiness.

| Destination | Artifact / prerequisites | Evidence và blocker | Smallest acceptance |
|---|---|---|---|
| Root riêng cùng host, Hermes target | Current starter + pinned checkouts | **HISTORICAL PASS** offline reconstruction; fresh chỉ verify 193 files | Confined reinstall khi được commission; chưa cần lặp cho review tài liệu này |
| Clean device cùng macOS target | Complete artifact + Python/toolchain/provider onboarding | **NOT_RUN**; no source-cache-free runtime receipt | Install + fresh context/tool/workflow/recovery/stop |
| OS/CPU khác | Target lock/build inputs + filesystem/native adapters | **NOT_RUN**; `fcntl`/host/native compatibility | Chạy target build, workflow, locks và update/rollback |
| Runtime Archimedes không Hermes | Extracted kernel + declared ports + fixtures | **NOT_RUN**; replacement chưa implemented | P2 lát cắt không host, P3 parity, P4 target boot |
| Upstream unavailable | Independently retained source/build closure | **NOT_RUN**; pins chưa là retention guarantee | P0 restore/build với origins bị chặn |

## 8. Delta và verification ledger

Audit 11/12 đã chỉ rõ Hermes replacement là harness work. Review này xác nhận thêm bằng source CLI, import/callback/cron contracts và fresh-download path, rồi biến portability concern thành chương trình R&D có gates. Không có finding cũ được đánh dấu FIXED nhờ đề xuất.

| Prior finding | Status trong round này |
|---|---|
| A-21 exact-effect review / admission | **OPEN**; historical finding, không runtime recheck/repair; target kernel cần tránh kế thừa gap |
| A-22 learning efficacy | **OPEN**; model/holdout NOT_RUN; P3 đề xuất cách đo parity, không phải kết quả learning |
| A-23 working-agent portability | **OPEN**; bổ sung I-01/I-02, phân biệt preservation/architecture/migration |
| A-24 manifest builder hygiene | **OPEN**; duplicate files vẫn có, không chạy builder hoặc sửa selection |
| A-25 checkpoint/source availability | **OPEN**; scope mới đề xuất preservation, chưa backup/restore |

| Check / method | Result, freshness | Artifact và limits |
|---|---|---|
| Branch/HEAD/status trước writes | **PASS · FRESH** | `af12a91f`, tracked sạch, 45 duplicates không sửa; không fetch remote |
| Source contracts đọc/`rg` | **PASS · FRESH** scoped inspection | Bootstrap, lock, CLI/model/tool, plugins, transports/cron/keeper; chưa exhaustive upstream atlas |
| Tracked recovery candidates `git ls-files` | **PASS · FRESH** query, zero matches | `.bundle/.tar/.tar.gz/.zip`, `.gitmodules`, `vendor/upstream/third_party`; không suy mọi private backup đều thiếu |
| `python3 -B bootstrap.py verify` | **PASS · FRESH — 193 files** | Đã inspect verify path; read-only manifest/hashes, không host/model/install |
| Final documentation links / whitespace / changed-path scope | **PASS · FRESH** | Relative links resolve, `git diff --check` pass, chỉ report mới + STATE; 45 duplicate files được giữ nguyên |
| Full offline suites | **NOT_RUN** fresh; 348 PASS **HISTORICAL** | Review chỉ đổi docs/STATE, không mượn count cũ thành fresh runtime proof |
| Preservation/restore/build/parity | **NOT_RUN** | Chương trình đề xuất; không source fetch hoặc build mới |
| Profile/model/connector/schedule/alternate runtime | **NOT_RUN** | Không action hoặc live state inspection |

Một query ban đầu dùng tên keeper không tồn tại; file discovery xác định `keep_pilot_attached.py` và inspection sau đó dùng file đúng. Không coi query lỗi là missing implementation. Receipt riêng giữ coverage và hashes. Report là interpretation/proposal, không phải installed runtime state.

## 9. Bước tiếp theo ưu tiên

**P0: source-and-build preservation pilot cho đúng hai dependency pins và target ban đầu, với restore drill khi origins bị chặn.** Deliverable cần là artifact phục hồi được + inventory/provenance/license + receipt kiểm hash/build + danh sách input còn thiếu. Source-only retention được báo đúng là source-only nếu dependency closure chưa hoàn tất. Dùng scratch roots; không đụng live profile hoặc copy private instance state.

Sau P0, commission P1 atlas và một P2 slice nhỏ trước khi ước lượng phần còn lại. Không cam kết deadline hoặc chi phí extraction khi chưa biết dependency closure. P0 dự kiến không cần model calls; archive/build cần disk/time và nguồn tải công khai, footprint còn UNKNOWN. Live provider/parity/clean-device study chỉ chạy sau khi exact artifact/target/model/budget được chốt. Current review đã hoàn tất proposal; không bắt đầu các phase đó, commit/push hoặc release từ câu hỏi định hướng này.
