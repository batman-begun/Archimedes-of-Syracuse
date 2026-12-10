# Screening Checkpoint Format

A compact, source-grounded orientation artifact for resuming a scout round after interruption or handing off to another agent. Created after screening rounds complete, before contact phase begins.

## Location

`$HERMES_HOME/goals/GOAL_1/commercial/YYYY-MM-DD-rXXX/screening-checkpoint.vi.md`

## Structure

### 1. Bối cảnh đã xác minh (Verified context)
- Prior round status (blocked, completed, waiting)
- Deal Desk inventory count (SQLite vs README)
- Fresh reply check status (done/pending, timestamp, coverage)
- Active other-owner pursuits to avoid

### 2. Screen sơ bộ từ nguồn công khai — vòng 1 (Initial screening — round 1)
Numbered list of prospects with:
- Name, rate, intake route, AI policy
- Qualification decision (qualified / not qualified / excluded)
- Source URLs

### 3. Mở rộng horizon — vòng 2 (Horizon expansion — round 2)
Numbered list continuing from round 1 with:
- Name, rate, intake route, AI policy
- **Industry mới** and **mechanism mới** explicitly labeled
- Qualification decision with reasoning
- Source URLs

### 4. Còn thiếu trước khi được tính CONTACTED (Missing before CONTACTED)
- Fresh reply check completion (if not done)
- Non-editorial horizon expansion evidence
- Per-prospect verification checklist (demand, offer, price, AI/labor, substitute, rights/cost/payment gates, invited route)
- Payload freeze, independent review, pre-submit checks, one attempt, readback, dossier creation

### 5. Trạng thái (Status)
- Current step (e.g., "Chuẩn bị payload & gửi initial contact cho ≥3 qualified prospects từ vòng 2")
- Next action with specific deliverables

## Vietnamese / English convention

Write in Vietnamese for internal checkpoint artifacts (per project convention). English for source URLs, proper names, and technical terms. This ensures the checkpoint is readable by the Vietnamese-speaking founder while preserving source fidelity.

## Usage

**On resume**: Read this checkpoint first, then the task record, then the reply check artifact. Do not re-run screening if checkpoint shows it complete and current.

## Pitfalls

- Do not treat a screening checkpoint as a substitute for the task record — they serve different purposes (substance vs. lifecycle)
- Do not create a checkpoint before screening is actually complete — it must reflect actual verified state
- Do not omit the "industry mới" / "mechanism mới" labels for round 2 prospects — these are required for SOP horizon expansion evidence
