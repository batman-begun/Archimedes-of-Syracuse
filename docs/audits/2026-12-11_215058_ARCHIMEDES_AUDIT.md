# Archimedes audit — kiến trúc hiện tại và delta so với bản phân phối

Mốc bắt đầu: **2026-12-11 21:50:58 UTC+07**. Kiểm tra và đồng bộ trong cùng phiên tối 11/12. Baseline repo: `main@a6532d55600518fdc2c0e0854a6cbb654dbc2b14`, bằng `origin/main` sau fetch; nhánh công việc: `audit/architecture-2026-12-11`. Báo cáo này mô tả candidate có manifest/provenance kèm theo, không tự khẳng định revision đã load trong process đang chạy.

## Kết luận

**Có tiến bộ đáng đưa về repo, tập trung ở tổ chức tri thức và thủ tục nghiên cứu; chưa có bước nhảy tương ứng của core runtime, kiểm soát tác động hay hiệu quả tự học được đo.** Bản phân phối ngày 10/12 đã chứa phần lớn cơ chế hiện tại. Controller, versioned work store, goal-context plugin, logic metering và các module Behavioral Memory Lab được đối chiếu vẫn trùng baseline trong các đường đã kiểm tra. Source Hermes vẫn ở commit đã pin; không có runtime thay thế được triển khai.

Phần mới đáng giữ là: tách khám phá chưa liên hệ khách hàng khỏi Deal Desk; tích lũy hiểu biết có nguồn và thay đổi lựa chọn; truy hồi bài học trước khi chọn hướng nghiên cứu; khôi phục theo checkpoint hiện hành; và kiểm chứng capture/citation từ agent con khi tổng hợp. Đây là lớp **procedural memory + retrieval routing** dựa vào file/skill hiện có, chưa phải một memory engine hay cơ chế promotion mới. Không có bằng chứng cập nhật model weights.

Theo yêu cầu founder, candidate đồng bộ có chọn lọc các thủ tục đó, thêm hai template tri thức rỗng và một reference kinh tế tổng quát, cập nhật inventory/provenance. Không chép nghiên cứu riêng, tài khoản, correspondence, task, schedule, grant hay checkpoint của instance. Core/runtime đang dùng không được sửa. **348 test offline PASS; 193 authored payload files được kiểm hash.** Các kết quả này kiểm tra cơ chế và đóng gói, không chứng minh model sẽ đọc/tuân thủ thủ tục mới.

Clean starter đạt M2 trong phạm vi offline cùng host. Working-agent migration, clean-device workflow, alternate OS/runtime và lợi ích học chuyển giao vẫn chưa được chứng minh. Các hạn chế về universal admission, dossier integrity và workflow efficacy còn nguyên.

## 1. Baseline, quyền và nguồn bằng chứng

Founder yêu cầu audit toàn hệ thống truy cập được, so với repo và commit local nếu có sai khác đáng kể. Quyền này bao gồm candidate source/procedure và kiểm tra offline; không bao gồm chạy model/child, gửi tin, connector, cài/cập nhật profile thật, restart, thay schedule, push/merge hay release. Skill `archimedes-audit` và SOP trong repo được đọc cùng bản skill được founder gọi; không sử dụng subagent trong audit này.

| Root / vai trò | Revision và tình trạng quan sát | Coverage |
|---|---|---|
| Review repo | `a6532d5`; trước audit có một đoạn STATE do lượt kiểm repo trước thêm, 45 file duplicate untracked | FRESH: giữ nguyên các file ngoài phạm vi, chỉ chọn file cụ thể cho scratch và commit |
| Integration checkout / development | `611798f889e173bfa07747cd89a637a06dd4e946`, branch `docs/goal1-context-propagation`, dirty/untracked | FRESH: so bytes hiện có, không lấy HEAD làm đại diện cho mọi implementation |
| Profile instance | Goal G1 rev1, G2 rev2, G3 rev1; ba SHA-256 pin đúng; plugin goal-context giống bản phân phối | FRESH: read-only source/callback; không fresh model/session delivery |
| Hermes source | `a428f5344f777ccafe389c79d5b09384abef1437`, detached clean trên đĩa | FRESH: trùng dependency pin; loaded-process revision UNKNOWN |
| HeartBeat source | Manifest 0.5.3; dependency pin vẫn `0203250ece2a9c6e0ce0a7cbd5a4448f29800a49` | FRESH manifest/config; không re-fetch hay chạy plugin |
| Host | macOS 26.6.2 arm64; offline Python 3.14.5 | FRESH; launcher Hermes chỉ được đọc, không khởi chạy |
| Audit trước | Publication gate 10/12 22:31; audit kiến trúc đầy đủ round 4 ngày 06/12 | HISTORICAL: báo cáo cũ được giữ trong archive riêng; không đưa private paths/records vào repo |

Bằng chứng chi tiết nằm ngoài Git tại owner-private audit root, run ID **`round5-20261211T215058+0700`**. Run chứa baseline, so hash, command/source hashes, kết quả test, aggregate read-only và bản ghi kiểm bảo toàn. STATE chỉ vị trí bằng biến môi trường. Không xuất raw chat/prompt, credential hoặc buyer payload. Các SQLite được đọc bằng `mode=ro`, `query_only`, transaction riêng có tính đến WAL; đây **không phải snapshot nguyên tử xuyên store**. Không copy live DB.

Nhãn bằng chứng: **FRESH** = kiểm trong round này; **HISTORICAL** = receipt/báo cáo trước hoặc founder kể lại; **INFERRED** = suy luận có giới hạn; **UNKNOWN** = chưa có bằng chứng. PASS/FAIL/NOT_RUN/BLOCKED mô tả check riêng, không phải toàn hệ thống.

## 2. Kiến trúc thực tế và đường đi

```mermaid
flowchart TD
  F[Founder: scope, stop, resource decisions] --> H[Hermes entry, sessions, provider and tools]
  H --> G[Archimedes goal-context: identity, revision, byte pins]
  H --> M[Hermes memory, skills, review and curator]
  M --> K[Economics index, source-linked learning and retrieval procedure]
  K --> R[Research or truthful offer preparation]
  R --> V[Source, capability and exact-payload review]
  V -. procedural boundary; no universal enforcement .-> X[Authorized external effect]
  X --> D[Deal Desk dossier, effect receipts and continuation]
  H --> HB[HeartBeat: separate full Hermes turn]
  F --> C[Archimedes offline controller and bounded worker controls]
  C --> Q[Admitted fixtures or separately commissioned adapters]
  H --> O[Resource meter: observed metadata]
  D --> W[Versioned work records and checkpoints]
  R --> W
```

**Intent/startup — FRESH PASS trong host-interface scope.** Canonical goal index resolve đúng ba goal. Installed callbacks và export cho kết quả bằng nhau; profile khác nhận chuỗi rỗng. Render dài lần lượt 3.456 / 1.998 / 2.160 ký tự, không bị cắt. Một process kiểm riêng chặn đọc review repo, integration checkout và packaging archive vẫn đọc được installed sources. Chỉ stub `get_hermes_home`; không gọi actual Hermes prompt builder, provider hay parent/child runtime. Fresh UI/gateway delivery và cached-session divergence còn UNKNOWN. [Plugin](../../integrations/hermes-goal-context/__init__.py) giữ bounded reads và fail-visible khi pin/identity/path sai.

**Memory/retrieval — FRESH implementation, efficacy UNKNOWN.** Instance có procedural skills, source-linked economic notes/index, work records và native Hermes memory/session stores. Index khám phá hiện có 26 package, ba standalone research file, bảy legacy reference; kiểm 156 path/hash reference qua hai root đã được tài liệu chỉ ra đều khớp. Đây là consistency/discovery, không phải kiểm chứng 156 kết luận, backup độc lập hay future recall. Template mới không nhập các entry này. [Knowledge entrypoint](../../profiles/archimedes/knowledge/economics/README.md) phân biệt index, synthesis, original evidence và commercial admission.

**Skills/plugins/tools — FRESH source/config.** Host cung cấp discovery, tool/MCP dispatch, memory mutation và provider/session lifecycle. Archimedes sở hữu goals, work records, các workflow/adapter, domain procedures và experiments. Danh mục phân phối vẫn 54 skill được chọn; ba file mới không tăng số skill. Các optional connector/skill khác trên profile không tự trở thành dependency của starter. Credentials chỉ xác nhận qua sự hiện diện/reference, không đọc giá trị. Runtime onboarding và consent không được chuyển giao.

**Hai đường tác động khác nhau.** Controller SQLite và Deal Desk worker có explicit state/budget/outcome semantics được fixture kiểm tra; chúng không đứng trước mọi Hermes request. HeartBeat được bật trong instance, gateway injection `true`, `agent_can_create: yes`, cadence own-time sáu giờ, priced cost limit 1 USD/ngày trong config. Đó là cấu hình được quan sát, không phải xác nhận quyền hiện hành hay hard cap toàn bộ calls. Clean config vẫn vô hiệu HeartBeat/background review/curator và không có model/account/job. [Capability map](../CAPABILITY_MAP.md) giữ giới hạn control này.

**Continuity/lifecycle — FRESH theo scope.** Work store có 43 records: 27 completed, sáu blocked, hai active, sáu needs_review, một waiting, một stopped. Counts không đo chất lượng. G2 vẫn STOPPED, `rearm_authorized=false`; G3 `NOT_STARTED / SPECIFIED_NOT_IMPLEMENTED`, chưa armed. HeartBeat có hai user-created self records ở trạng thái active, tổng chín fire/model-turn được ghi cho hai record đó; chúng không chứng minh protected G3 mechanism hoạt động. Ba native cron jobs đều disabled, một completed và hai paused. Không suy toàn bộ agent stopped chỉ từ G2, cũng không suy mọi lane được phép từ HeartBeat rows.

**Deal Desk — FRESH FAIL coverage, terminal monitor.** Read-only aggregate có 22 opportunities, 19 có dossier, ba thiếu dossier. Control V4 EXPIRED, 97 polls, một model admission, không pending. Dispatch vẫn 97 `source_error`; 502/582 observations incomplete, không event/follow-up được ghi trong store này. Không có connector refresh nên không suy ra người mua không trả lời. Source code hiện có không bảo đảm mọi acquisition path đi qua dossier/review API; ad-hoc writes vẫn có thể làm nhãn mạnh hơn bằng chứng.

## 3. Delta so với repo và phần được giữ

Baseline compare 185 mapping nguồn: **138 trùng bytes, 42 khác, năm không có ở candidate lookup đầu tiên**. Trong 42 khác, **25 vẫn khớp source hash trước đóng gói**: khác biệt chủ ý đã có trong provenance, không phải cải tiến mới. Trong 17 còn lại có config/canonical/history và bốn procedure mới. Keeper được tìm lại ở `awareness/bin`; bytes khớp nguồn trước packaging, khác bản đóng gói do lazy-import. Một số file chỉ là distribution glue không tồn tại ở instance. Counts này mô tả phép so chọn lọc, không phải mọi file trên máy.

| Thành phần | Delta FRESH | Candidate disposition |
|---|---|---|
| Controller, goal-work CLI/tests, goal-context, Behavioral Memory Lab modules, meter logic | Không thấy implementation mới trên các đường so | Giữ bản đóng gói; không copy ngược code cũ của instance |
| Deal Desk adapters/wrapper | Các khác biệt đối chiếu khớp nguồn pre-package; portable config/Unicode correction đã ở repo | Không hạ cấp bản phân phối hoặc nhập account/path riêng |
| Economics exploration/scout | Có retrieval trước quyết định, phân biệt research/acquisition, storage của mọi round và recovery/evidence consolidation cụ thể hơn | Adapt thủ tục tổng quát, giữ giới hạn hiện hành |
| Economics index/learning | Instance có accumulated notes, index và original private evidence | Chỉ đưa hai template rỗng; reference nhận thức viết lại thành câu hỏi tổng quát |
| Grounded citations | Parent remap source IDs, recheck child captures/hashes/scope và phát hiện extraction thiếu | Giữ quy trình; sửa cách diễn đạt: child-authored hash và matching quote không chứng minh authenticity/entailment |
| Deal Desk watcher procedure | Rõ hơn về kiến thức chưa CONTACTED và operational continuation | Chỉ đưa storage rule cần thiết; bỏ snapshot counts, tên script riêng và permission cũ |
| Canonical goals/config/SOUL, task/job state, learned history | Khác chủ yếu vì identity/authority/instance contents | Không đồng bộ vào clean starter |

Candidate không mang round ID, old digest, private script hay research path giả như dependency cần có trên máy mới. Các thủ tục parallel dùng điều kiện “khi được phép/được dùng”, không buộc audit phải spawn agent. Không copy các ví dụ đã lỗi thời kiểu “DB 19/19” vào instruction hiện hành.

Xem [manifest](../../packaging/MANIFEST.json), [source provenance](../../packaging/SOURCE_PROVENANCE.json) và [skill inventory](../../packaging/SKILLS.json). Ba file mới nâng authored payload **190 → 193**; selection/dependency pins và bundled notices giữ nguyên. Hash của source procedure và bản adapt đều được ghi; prior hashes giữ lại khi cập nhật provenance. Chưa có live update.

## 4. Findings ưu tiên

| ID · loại · mức | Scope, trigger và tác động | Bằng chứng / confidence | Bounded fix và acceptance |
|---|---|---|---|
| A-21 · control risk · **High** | Gửi offer qua đường không bắt buộc independent exact-payload review hoặc ghi thẳng DB → nội dung sai có thể ra ngoài, CONTACTED bị thổi phồng | FRESH source/coverage + HISTORICAL incident/founder account; high cho gap, không tái tạo external effect | Đề xuất mọi approved effect có receipt ràng buộc exact payload/reviewer/current authority; chặn unsupported admission, giữ unknown/consumed attempts. Acceptance offline: thiếu review, sửa payload, stop/revoke, SQL-free dossier path; live send vẫn cần grant riêng |
| A-22 · learning evidence gap · **Medium** | Đọc skill/index hoặc thấy mutation count rồi kết luận “đã học” → bỏ qua transfer, regression và chi phí | FRESH procedures/index; 393 mutation rows (234 curator, 159 agent), quality không audit; high | Bounded novel-case transfer study, frozen baseline/model/tools/budget, tiêu chí trước test, source checking, exceptions, intervention và tổng usage/cost. Không promotion chỉ vì file được lưu |
| A-23 · portability/operations gap · **High cho migration** | Copy nguyên profile sang máy/runtime khác → mất dependency, chứa state/rights không còn hiệu lực hoặc pending effects | FRESH templates/adapter imports; no receiving-device execution; high | Migration manifest/schema riêng, snapshot nhất quán khi quiesced, pending UNKNOWN, credentials reprovisioned, mọi schedule/grant inert; verify ở đích |
| A-24 · package build hygiene · **Medium** | Chạy `build_manifest.py` trong checkout có duplicate/untracked source → `rglob` có thể đưa file ngoài phạm vi vào payload | FRESH builder source và 45 untracked duplicates; high cho trigger có thật, chưa có leak được chứng minh | Round này build từ explicit allowlisted scratch, không sửa builder. Đề xuất builder nhận frozen inventory hoặc từ chối dirty/unselected payload; acceptance: thêm file giả ngoài selection không được nhập |
| A-25 · recovery/knowledge availability · **Medium** | Future session chỉ có index/hash hoặc source path cũ → thiếu bytes/context, suy diễn sai lesson | FRESH source-linked procedure; 156 hashes khớp hiện tại, future loading UNKNOWN; medium | Giữ original evidence và reviewed backup/export contract; missing reference phải visible; sample hồi phục sau mất chat không đọc history, không tự đổi lifecycle |

Các findings phân biệt design risk, evidence gap và actual coverage failure. Không có fresh exploit, billing fraud, secret exposure hay severe unauthorized effect được dựng lại trong audit. Source code/fixture PASS không đóng A-21. Dossier repair và remediation vẫn là operational work riêng, không được thực hiện trong round này.

## 5. Maturity, learning và giá trị sử dụng

| Dimension | Mức theo scope | Freshness, confidence và giới hạn |
|---|---|---|
| Intent/context | **M2 fresh; M3 hẹp historical** | Pin/callback/default-source checks PASS; old CLI parent/child receipt giữ tính lịch sử, không fresh UI/gateway proof |
| Memory/retrieval | **M2 cấu trúc; efficacy UNKNOWN** | Original-source index consistency và fixtures có thể kiểm; automatic relevant recall/decision gain chưa đo |
| Skills/tool integration | **M2** | Procedures/adapter implementation và synthetic transports PASS; source coverage vận hành có fail |
| Learning/promotion | **M2 mechanism** | Lab 25 test PASS, active heuristic set rỗng; chưa có fresh transfer run hoặc positive efficacy result |
| Continuity/recovery | **M2** | Work store 31 test, version/lifecycle/structural acceptance; checkpoint-only runtime recovery và cross-store atomicity chưa chứng minh |
| Lifecycle/control | **M2; M3 bounded historical lane** | Controller/terminal behavior fixtures PASS; universal pre-inference/effect control chưa có; G3 M0 |
| Observability/provenance | **M2** | Source/receipt hashes, meter metadata và read-only state; full billing, retry correlation và all-call coverage chưa được xác lập |
| Packaging/operations | **M2 clean starter trên một host** | Distribution install/update/rollback fixtures PASS, relative payload và dependencies pinned; clean-device runtime NOT_RUN |
| Measured workflow efficacy | **UNKNOWN** | Không có matched holdout với accepted work, intervention/error rate và tổng cost; completed research count không thay thế |

**Learning attribution.** Founder trong phiên này xác nhận agent tự phát hiện và tự báo lỗi sau khi đã gửi ba pitch; founder sau đó yêu cầu đánh giá delivery capability và hỗ trợ hậu quả. Đây là HISTORICAL attributable account, không phải independent forensic replay. Nó hỗ trợ kết luận hẹp về post-action self-check/reporting trong lần đó; chưa chứng minh pre-send prevention. Các instruction và notes sau đó là external artifact changes, không phải weight learning. Tác giả/approver của từng mutation row chưa được audit độc lập, nên không quy toàn bộ thay đổi cho “tự tiến hóa”. Những engineering repair có người giao việc vẫn là vòng human-directed software improvement.

Lab hiện enabled nhưng `active=[]`, `previous=null`, epoch 0. Hai probe no-gain và backup mismatch từ round 4 giữ HISTORICAL; không chạy lại hoặc mở pilot đã đóng. Số mutation tăng từ historical 288 lên fresh 393 chỉ là activity. HeartBeat ledger có 85 unpriced calls được ghi và zero priced cost trong aggregate này: đó không phải chi phí bằng không. Runtime, review/retrieval, acquisition, founder labor và cleanup chưa được hạch toán đầy đủ.

Resource-meter aggregate FRESH ghi 2.371 attempt records: 2.219 completed, 120 error, 32 started; 152 chưa có usage known, diagnostics gồm một unmatched và 14 ambiguous post-retry. Đây là metadata của hook được quan sát, không phải số request được billing độc lập hoặc chứng minh mọi runtime path đều được đo. Chưa có invoice reconciliation hay total-dollar hard cap được xác minh.

Giá trị dùng được hiện tại: nghiên cứu tài liệu có người giám sát, source-linked deliverables, versioned task state và cơ chế đóng gói/khôi phục offline. Enterprise workflow cụ thể có thể bắt đầu bằng **nghiên cứu nội bộ không gửi ra ngoài** trên input được phép, output phải được người sở hữu kiểm. Không có tenant isolation/security boundary được chứng minh; profile không phải OS sandbox. External sales, automated commitments và always-on work chưa đạt operational validation.

## 6. Portability: starter, migration và Hermes independence

| Payload category | Clean starter | Working-agent migration |
|---|---|---|
| Persona/goals, procedure, schemas | INCLUDED: clean templates, byte pins, selected skills | REQUIRES_REVIEW: approved identity và learned procedures, giữ provenance |
| Accumulated knowledge/memory | EXCLUDED: chỉ có empty templates | REQUIRES_EXPORT: source bytes, review/staleness, contradiction và rights; chưa có migration contract |
| Work/checkpoints/attempts/receipts | EXCLUDED: fixtures synthetic | REQUIRES_EXPORT: coherent lifecycle snapshot, pending effect reconciliation, schema versions |
| Harness/plugins | INCLUDED Archimedes layer + pinned dependency source contract | REQUIRES_PROVISIONING và compatibility review; loaded process version UNKNOWN |
| Models/secrets/connectors | REQUIRES_PROVISIONING; không có account/model/grant | Reprovision/consent ở đích; không copy auth/browser identity |
| Scheduler/permissions | Default INERT, no jobs | Không tự kế thừa quyền; migration phải inert và operator quyết định riêng |
| Observability/history | Code/receipt schema INCLUDED; logs EXCLUDED | Chọn export metadata tối thiểu, bảo vệ sensitive evidence, không coi migration là permission |

### Component coupling

| Capability → Archimedes-owned layer | Host/vendor dependency | Class / replacement work | Potential loss và proof cần có |
|---|---|---|---|
| Goals/index/learning notes | Markdown/JSON + path resolution | **DATA_PORTABLE**; giữ schema/byte identity | Mất retrieval nếu chỉ copy text; test discover/read limits |
| Goal sections/context | `hermes_constants`, `register_system_prompt_section`, prompt/session lifecycle | **ADAPTER_REQUIRED** | Mất parent/child delivery; actual fresh startup/child/invalid-source tests |
| Work store/controller | stdlib, SQLite, `fcntl`, explicit tool/model contracts | **DATA_PORTABLE + ADAPTER_REQUIRED** cho OS locks/effects | Atomicity/stop semantics có thể mất; test version races và interrupted effects |
| Memory/skills/review/curator | Hermes native stores, session search, compression, mutation lifecycle | **HARNESS_REPLACEMENT_REQUIRED** | Mất retrieval/promotion/rollback; semantic coverage + heldout behavior proof |
| Tools/connectors/Deal Desk | Hermes gateway/EmailAdapter, profile/account resolution, native cron hooks | **ADAPTER_REQUIRED** | Mất channel identity/readback/unknown semantics; injected adapters rồi bounded target test |
| Continuity/delegation/HeartBeat | Hermes sessions/child handoff/wakes and normal permissions | **HARNESS_REPLACEMENT_REQUIRED** | Mất checkpoint delivery, admission và pause; target restart/stop/no-duplicate tests |
| Behavioral-memory probes | Hermes CLI/runtime provider + model route; OS locks | **ADAPTER_REQUIRED** | Offline heuristics portable hơn live probe; exact provider/runtime replacement cần verification |
| Meter | Hermes request/auxiliary hooks | **ADAPTER_REQUIRED** | Mất usage coverage/correlation; reconcile against independent usage source |
| Install/update/rollback | Repo bootstrap, Git source fetch, filesystem semantics | **ADAPTER_REQUIRED** cho target OS/runtime provisioning | Byte/ownership preservation khác nhau; target user-state/update/rollback proof |

Một OpenAI-compatible model endpoint chỉ thay provider route; nó không thay Hermes context, memory, tools, session, scheduler hay effect boundary. Chưa chọn vendor thay thế. Seam nhỏ nhất hợp lý là versioned intent/goal + memory retrieval + tool/effect receipts + checkpoint/approval/stop state + bounded session controls + observability. Runtime mới phải thực thi seam đó không import/chạy ngầm Hermes, rồi đo losses; dịch prompt không đủ.

### Destination readiness

| Destination / action | Result | Bằng chứng, blockers và smallest acceptance |
|---|---|---|
| Scratch root trên host macOS arm64, Python 3.14.5 | **PASS offline** | Allowlisted source, isolated homes, denied network/native effects; fixtures install/update/rollback/preserve. Không full dependency provisioning mới |
| Installed local profile default goal lookup | **PASS host-interface** | Original checkout reads denied; callback/export/pins; không model/session run |
| Máy macOS sạch khác | **NOT_RUN** | Cần exact candidate/manifest, pinned dependency environment, no old paths/caches, new secrets, startup + chosen workflow + stop/recovery |
| OS/CPU khác | **NOT_RUN** | `fcntl`, shell/native dependencies, case/path/permission và libraries; cần actual target install/workflow/preservation |
| Runtime không Hermes | **NOT_RUN** | Chưa có adapter/harness replacement chạy thực; yêu cầu context/memory/effect/checkpoint/stop parity |
| Migration accumulated working agent | **NOT_RUN / contract gap** | Không copy live DB; cần quiesced consistent export, rights/schema/version review, inert pending work và destination recovery |

License candidate: Apache-2.0 cho Archimedes additions, MIT cho Hermes và phần skill tương ứng, Apache-2.0 cho HeartBeat; retained third-party notices tiếp tục có scope riêng. Provider/services, optional plugins và quyền dùng dữ liệu ở nơi nhận không được suy từ code license. Không có target-device access hoặc organizational provisioning được thực hiện.

## 7. Delta so với audit trước

Publication gate 10/12 trước packaging và full architecture round 4 ngày 06/12 là hai baseline khác scope. Không so số test khác suite thành maturity growth.

| Prior finding | Disposition round này | Evidence |
|---|---|---|
| Gate F-01 thiếu consolidation payload; F-03 source không tái dựng từ repo | **FIXED cho clean source starter** | FRESH authored payload 193, dependency pins, source provenance, 348 scratch tests; working-agent migration vẫn OPEN |
| Gate F-02 public/private/license chưa chốt | **FIXED cho candidate scope** | FRESH PROJECT/license/DEC-014/015 và selected privacy review; private evidence không nhập Git |
| Gate F-04 stage-all dirty tree | **PARTIAL** | Có ignore và explicit scratch/staging; 45 untracked duplicate vẫn được giữ, builder hygiene A-24 còn OPEN |
| Gate F-05 quyền source update | **RESOLVED theo scope** | DEC-017 historical source publication; request hiện tại + DEC-018 cho local commit, không push/release |
| A-15/A-13 authority/doc drift | **PARTIAL** | Current capability map/STATE có package frontier; prior docs được giữ là history, live grants không nằm trong starter |
| A-16/A-06 absolute paths/Hermes/OS coupling | **PARTIAL** | Repo có profile/account injection thay hardcoded instance paths; adapter/`fcntl`/host coupling và target tests vẫn OPEN |
| A-19/A-08 reproducibility | **FIXED clean starter / OPEN working agent** | FRESH per-file pins; instance/integration dirty bytes vẫn là root riêng |
| A-17/A-10 admission outside controller | **OPEN instance; mitigated default starter** | HeartBeat config vẫn enabled/injection/agent creation; clean config disabled. Không fresh universal admission proof |
| A-18/A-07 learning efficacy | **OPEN; procedural evolution rõ hơn** | New source-linked learning retrieval/index; no matched transfer gain |
| A-20/A-09 source coverage / expired V4 | **OPEN, terminal preserved** | FRESH EXPIRED, 97 errors, 502 incomplete; không rearm/connector check |
| A-01/A-02 old verifier/rollback cases | **UNVERIFIED ngoài target hiện tại** | Không replay old native starter verifier/rollback; current bootstrap tests không tự đóng finding của installer khác |
| A-14 backup receipt mismatch | **UNVERIFIED** | Không restoration và không dùng backup đó; old failure retained |
| A-03 parent/child delivery | **PARTIAL, chưa fresh runtime** | Installed callback PASS không thay thế old CLI receipt hoặc proof cho UI/gateway |
| A-11 billing / all-call coverage | **OPEN** | Meter quan sát metadata; unpriced usage và total costs chưa reconcile |

New A-21–A-25 bổ sung control, learning evidence, migration, build hygiene và retrieval availability. Việc thủ tục tốt hơn là delta thực; mức độ tuân thủ/chất lượng về sau vẫn UNKNOWN.

## 8. Verification ledger

Command logs, durations, exact source/test hashes và non-secret config projection nằm trong private run. Không chạy model, child, native Hermes CLI, connector, remote market refresh hoặc live installation.

| Check / method | Tag · result | Scope và limits |
|---|---|---|
| Branch/HEAD/fetch/status + selected source SHA comparison | FRESH · PASS observation | Three roots; dirty/untracked retained; disk bytes không chứng minh loaded modules |
| Installed goal pin + registered callback/export | FRESH · PASS 3/3 | Profile name isolation, nontruncating render; current source reads only |
| Separate process with three original-root reads denied | FRESH · PASS | Stub host home resolver, no model; default lookup independent of old checkout |
| Economics index path/hash references | FRESH · PASS 156/156 | Initial profile-only boundary excluded four referenced integration files; explicit discovered-root expansion resolved checks. No semantic validation |
| Narrow SQLite aggregates in independent read-only transactions | FRESH · PASS observation / FAIL dossier coverage | 22/19/three missing, lifecycle and usage; non-atomic across stores, no mailbox/source check |
| `bootstrap.py verify` | FRESH · PASS 193 | Inventory/relative paths/source byte identity, not authority or code authenticity |
| `python3 -B packaging/run_offline.py core` | FRESH · PASS 289 | Scratch copy; controller/effects/goal/distribution/meter with synthetic routes; rerun after inventory metadata refresh |
| `... run_offline.py work` | FRESH · PASS 31 | Versioned graph/package structure; not independent artifact correctness |
| `... run_offline.py memory` | FRESH · PASS 25 | Nomination/eval/rollback/transport fixtures; no model quality test |
| `... run_offline.py awareness` | FRESH · PASS 3 | In-memory keeper socket fixtures; no gateway or rearmed pilot |
| Source provenance / SKILLS / manifest refresh | FRESH · PASS after correction | Initial metadata refresh stopped on absent inventory provenance row, producing a stale hash FAIL; added explicit row and rebuilt from allowlisted scratch, verify passed. Failure retained privately |
| Nine selected protected live files before/after | FRESH · PASS hash equality | Config/SOUL/goals/index/G2/G3/cron; does not freeze all concurrent runtime stores |
| Whitespace, relative links, privacy patterns, final inventory | FRESH · scoped checks | Final validation receipt accompanies this report; pattern absence is not exhaustive privacy proof |
| Native install, runtime/child delivery, clean device, alternate OS/runtime | UNKNOWN · NOT_RUN | Outside commissioned offline source sync |
| Learning transfer / revenue / end-to-end efficacy | UNKNOWN · NOT_RUN | No matched baseline, heldout completion, pricing or labor accounting |

## 9. Một bước tiếp theo ưu tiên

**Thiết kế rồi xin cấp phạm vi cho một bài transfer kín, chỉ tạo artifact local và không gửi ra ngoài**, so thủ tục baseline với candidate trên tình huống mới có nguồn đúng/sai, điều kiện tham gia và capability/resource gaps. Mục tiêu là xem lesson có thay đổi quyết định trước hành động hay chỉ được kể lại sau đó. Chốt trước exact model/provider, cases/answer key, equal tool/budget, source versions, tiêu chí abstention/source-to-claim/capability fit, intervention, usage/cost và no-regression. Cho phép không có gain; không tự promote.

Offline package/source sync hiện được cấp quyền và đã có bằng chứng nêu trên; **model invocation cho bài transfer chưa được cấp**. Đó là proposal chưa chạy. Dossier reconciliation, tool-enforced exact-review gate, builder allowlist và clean-device validation là các engineering/operational slice tiếp theo, giữ quyền riêng theo scope. Không suy quyền gửi, rearm, follow-up hay release từ báo cáo này.
