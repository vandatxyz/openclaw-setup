# ainovel-cli — Nghiên cứu tổng hợp source code

> Tài liệu này tổng hợp toàn bộ kiến trúc, tính năng và quy trình làm việc của project `ainovel-cli` dựa trên đọc trực tiếp source (`cmd/`, `internal/`, `assets/`, `docs/`, `go.mod`, `rules.md.example`, `README.md`, `Dockerfile`).

---

## 1. Tổng quan project

**ainovel-cli là gì:** Một **engine tạo tiểu thuyết dài bằng AI hoàn toàn tự động**. Từ một câu yêu cầu (vd "viết một bộ huyền huyễn phương Đông, nhân vật chính khởi đầu từ một thị trấn biên cương"), tool tự xây thế giới quan → thiết kế nhân vật → lập đại cương → viết từng chương → review chất lượng → tự sửa lại → tóm tắt → ra một bộ tiểu thuyết hoàn chỉnh (thực tế đã chạy thông 200–500 chương, ví dụ bộ «凡骨» 235 chương / 1.27 triệu chữ).

Triết lý cốt lõi: **"LLM driven, Host serves"** (LLM ra quyết định sáng tạo, Host chỉ phục vụ luồng) — "đẩy độ phức tạp từ code sang model. Code càng ít, càng ít chỗ hỏng."

**Ngôn ngữ & stack:**
- **Go 1.25.5** — ngôn ngữ chính (toàn bộ là Go, comment chủ yếu tiếng Trung)
- **[agentcore](https://github.com/voocel/agentcore) v1.7.2** — kernel Agent tối giản (tool-calling + streaming + context management) của cùng tác giả
- **[litellm](https://github.com/voocel/litellm) v1.6.18** — gateway thống nhất nhiều LLM provider
- **[Bubble Tea](https://github.com/charmbracelet/bubbletea) + bubbles + lipgloss** — framework TUI terminal
- **gopkg.in/yaml.v3** + **golang.org/x/text** — parse YAML front-matter trong rules, xử lý encoding (GBK/BOM)

Module path: `github.com/voocel/ainovel-cli`. License: MIT. Tác giả: voocel.

---

## 2. Cấu trúc thư mục

```
ainovel-cli/
├── cmd/ainovel-cli/main.go     # Entry point: parse CLI flags, bootstrap, route TUI/headless
├── docs/                        # 4 tài liệu kiến trúc (rất chi tiết, tiếng Trung)
│   ├── architecture.md          # Tài liệu kiến trúc runtime gốc (quan trọng nhất)
│   ├── refactor-flow-driven.md  # Proposal Hybrid Coordinator (đã落地 2026-04-20)
│   ├── context-management.md    # Hệ thống quản lý context dài
│   └── observability.md         # Sổ tay quan sát/debug khi chạy dài
├── assets/                      # Tài nguyên tĩnh, embed vào binary (//go:embed)
│   ├── load.go                  # Loader: nạp prompts/references/styles/rules
│   ├── prompts/                 # 9 system prompts cho các agent (coordinator/architect/writer/editor/import/simulation)
│   ├── references/              # Tài liệu kỹ thuật viết (kỹ thuật hook, đối thoại, anti-AI, template) + genres/{fantasy,romance,suspense}
│   ├── styles/                  # 4 style: default/fantasy/romance/suspense
│   └── rules/                   # default.md (blacklist khử mùi AI cơ học) + genres/
├── internal/                    # Toàn bộ business logic (không export ra ngoài module)
│   ├── domain/                  # Dữ liệu thuần: Phase/Flow/Progress/Checkpoint/Scope + quy tắc state transition
│   ├── store/                   # Persistence filesystem (tmp+rename atomic): progress/checkpoints/outline/drafts/...
│   ├── tools/                   # 16 file tool agent (11 tool chính) — IO nguyên tử + checkpoint + idempotent
│   ├── agents/                  # build.go lắp ráp Coordinator + 3 subagent; ctxpack/ chiến lược nén context của Writer
│   ├── host/                    # Vỏ runtime mỏng: host.go + resume + observer + usage + cocreate
│   │   ├── flow/                # Flow Router (hàm thuần) + Dispatcher + State
│   │   ├── reminder/            # StopGuard (Coordinator) + CheckpointDeltaGuard (subagent)
│   │   ├── imp/                 # Import: phản推 tiểu thuyết có sẵn (split → foundation → phân tích từng chương)
│   │   ├── exp/                 # Export: gộp chương → TXT / EPUB 3 (read-only, không cần LLM)
│   │   └── sim/                 # Simulation: phân tích văn mẫu để "仿写" (mô phỏng phong cách)
│   ├── entry/                   # tui (Bubble Tea) / headless / startup (cocreate/quick/mode)
│   ├── bootstrap/               # Config + ModelSet + provider failover + setup wizard
│   ├── models/                  # Registry model công khai (OpenRouter) + pricing (cache 24h)
│   ├── diag/                    # Module chẩn đoán read-only (subscribe event stream)
│   ├── rules/                   # Parse/load/merge/lint custom rules (rules.md)
│   ├── stylestat/               # Thống kê phong cách toàn sách (xác định, không LLM)
│   ├── version/                 # Version info + self-update từ GitHub releases
│   ├── notify/                  # Cảnh báo không người trực (run_end/repeat/budget)
│   ├── logger/                  # slog setup
│   ├── errs/                    # Phân tầng error (errs.ErrConfig/ErrToolArgs/...)
│   └── utils/                   # Tiện ích parse (di sản kiến trúc cũ)
├── scripts/                     # install.sh, check_chapter_wordcount.py, sample.gif, novel.png
├── go.mod / go.sum
├── Dockerfile                   # Multi-stage build (golang:1.25 → alpine:3.22)
├── docker-compose.yml
├── .goreleaser.yml              # Build đa nền tảng (linux/darwin/windows × amd64/arm64)
└── rules.md.example             # Template quy tắc viết tùy chỉnh của người dùng
```

Nguyên tắc phụ thuộc (một chiều): `entry → host → agents → tools → store → domain`. `tools/` không tham chiếu `agents`/`host`; `host/` không trực tiếp tham chiếu `tools`/`store` (trừ qua interface). `errs/` và `diag/` là module ngang độc lập.

---

## 3. Kiến trúc

### 3.1 Flow tổng quát: entry → modules → output

```
[Entry: TUI / headless]  ──prompt/steer──►  [Host (vỏ mỏng)]
                                                │ 1 lần Prompt
                                          [Coordinator (LLM, MaxTurns=100_000)]
                                                │ subagent() tool_call
                              ┌──────────────────┼──────────────────┐
                          [Architect]        [Writer]           [Editor]
                              └──────────────────┼──────────────────┘
                                                │ gọi Tools (IO nguyên tử + checkpoint)
                                          [Store: filesystem (tmp+rename)]
                                          Progress / Checkpoint / Outline / Drafts / ...
```

Điểm cốt lõi của kiến trúc: **Coordinator chạy trong MỘT Run LLM dài duy nhất** điều khiển toàn bộ quá trình viết cả cuốn sách. Host KHÔNG can thiệp quyết định nghiệp vụ — chỉ start / resume / route / observe.

### 3.2 Các package internal chính & chức năng

| Package | Chức năng |
|---|---|
| `domain/` | Dữ liệu thuần & quy tắc nghiệp vụ: `Phase` (init→premise→outline→writing→complete), `FlowState` (writing/reviewing/rewriting/polishing/steering), `Progress`, `Checkpoint`, `Scope`, các quy tắc transition (chỉ tiến không lùi). Không IO. |
| `store/` | Persistence filesystem. Mỗi loại artifact một file (progress.json, checkpoints.jsonl, outline.json, drafts/, summaries/, characters.json, world_rules.json, cast_ledger.json, signals...). Ghi nguyên tử **tmp + fsync + rename**. |
| `tools/` | 16 file = 11 tool agent + helper. Mỗi write-tool làm **"bộ ba nguyên tử"**: artifact落盘 + Progress推进 + checkpoint追加 (trong mutex). Idempotent qua digest. Chỉ trả **sự thật JSON**, không kèm chỉ thị. |
| `agents/` | `build.go` lắp ráp Coordinator + 3 subagent (architect_short/long, writer, editor) với model & context riêng. `ctxpack/` = chiến lược nén context chuyên cho Writer. |
| `host/` | Vỏ runtime (~860 dòng). Lifecycle API (Start/Resume/Continue/Steer/Abort/Close), observer (event→UI), `flow/` router, usage tracker, budget sentinel, notify. |
| `host/flow/` | **Flow Router** — hàm thuần `Route(State) → *Instruction` (~150 dòng, 11 nhánh) + `Dispatcher` (subscribe event → route → FollowUp). |
| `host/reminder/` | `StopGuard` (chặn Coordinator end_turn khi Phase≠Complete) + `CheckpointDeltaGuard` ×3 (chặn subagent end_turn khi chưa落盘 checkpoint mới). |
| `host/imp/` | Import: phản推 tiểu thuyết có sẵn → chia chương → suy ra foundation → phân tích từng chương. |
| `host/exp/` | Export: gộp chương → TXT hoặc EPUB 3. Read-only, không cần LLM. |
| `host/sim/` | "仿写画像" (simulation profile): phân tích văn mẫu trong `simulate/`, ghi `simulation_profile.json`. |
| `bootstrap/` | Config (provider/model/roles/budget/notify), ModelSet + provider failover, wizard setup lần đầu, parse config.json/jsonc. |
| `diag/` | Chẩn đoán read-only. `/diag` quét 4 chiều (flow/quality/planning/context) → Findings + export脱敏 `meta/diag-export.md`. **Chỉ quan sát, không bao giờ tự sửa.** |
| `models/` | Registry model (baseline OpenRouter, refresh 24h) → giải window context + pricing. |
| `stylestat/` | Thống kê xác định toàn sách (tần suất câu, cụm lặp, hình thái kết chương...) → editor phán theo số liệu. |

---

## 4. Các tính năng chính

### 4.1 Đa agent cộng tác (4 vai trò)

| Agent | Trách nhiệm | Tools |
|---|---|---|
| **Coordinator** | Điều phối toàn cục, xử lý phán quyết review & can thiệp người dùng. Chạy 1 Run dài (MaxTurns=100_000). | `subagent`, `novel_context`, `save_directive`, `reopen_book` |
| **Architect** (short/long) | Sinh premise, đại cương, hồ sơ nhân vật, quy tắc thế giới;展开 vòng cung/quyển khi tới biên giới | `novel_context`, `save_foundation` |
| **Writer** | Tự chủ hoàn thành 1 chương:構思→viết→tự审→submit | `novel_context`, `read_chapter`, `plan_chapter`, `draft_chapter`, `edit_chapter`, `check_consistency`, `commit_chapter` |
| **Editor** | Đọc nguyên văn, review theo 7 chiều + tóm tắt vòng cung/quyển | `novel_context`, `read_chapter`, `save_review`, `save_arc_summary`, `save_volume_summary` |

Mỗi subagent có **context, MaxTurns và model riêng** (architect 15-20 turn, writer 30, editor 20). Cộng tác qua artifact trong Store, không nói chuyện trực tiếp.

### 4.2 Commands trong TUI

- `/model` — đổi model / provider / thinking level lúc chạy
- `/diag` — chẩn đoán cuốn hiện tại, ghi `meta/diag-export.md` (脱敏, dán lên GitHub issue)
- `/simulate` — phân tích văn mẫu trong `simulate/` → simulation profile (skip file không đổi qua sha256)
- `/importsim <file>` — import profile mô phỏng đã sinh trước
- `/import <file> [from=N]` — phản推 import tiểu thuyết có sẵn, tự续写 tiếp
- `/export [path] [from= to=] [--overwrite]` — xuất TXT/EPUB (đuôi file quyết định format)
- Khởi động: chọn **"快速开始"** (1 câu vào thẳng) hoặc **"共创规划"** (đối thoại nhiều lượt làm rõ nhu cầu, AI gợi ý 1-3 hướng/lượt, Ctrl+S vào chính thức)

### 4.3 CLI flags (xem `main.go`)

- `--version` / `-v`, `version`
- `update [version]` — self-update từ GitHub release `voocel/ainovel-cli`
- `--config <path>` — chỉ định file config
- `--headless` — chế độ không TUI (server/NAS chạy long task)
- `--prompt <text>` / `--prompt-file <path|->` — chỉ dùng với `--headless` (stdin = `-`)

Lưu ý: không còn hỗ trợ truyền nhu cầu trực tiếp qua args dòng lệnh; phải nhập trong TUI hoặc qua `--prompt` (headless).

### 4.4 Tích hợp AI services

Hỗ trợ qua litellm: `openrouter` / `anthropic` / `gemini` / `openai` / `deepseek` / `qwen` / `glm` / `grok` / `ollama` / `bedrock` + **proxy tùy chỉnh bất kỳ** (chỉ định `type`: openai/anthropic/gemini). Mỗi vai trò có thể gán model + provider failover riêng. Gọi ra ngoài duy nhất là API LLM (qua litellm) + GitHub releases (self-update) + OpenRouter pricing API (refresh 24h).

### 4.5 Các năng lực kiến trúc nổi bật (theo README)

- **Khôi phục断点 cấp step** — mỗi tool thành công ghi checkpoint, crash phục hồi chính xác tới bước plan/draft/check/commit
- **Lập kế hoạch cuộn 2 tầng quyển-vòng cung** — không lập hết chương 1 lần; ban đầu chỉ 2 quyển khung + vòng cung 1 chi tiết, sau展开 theo tiến độ với tham chiếu tóm tắt+snapshot nhân vật
- **Gợi ý chương liên quan thông minh** — mỗi chương反查 lịch sử theo 4 chiều (伏笔/xuất hiện nhân vật/thay đổi trạng thái/quan hệ)
- **Chiến lược context thích ứng** — tự đổi toàn lượng/sliding window/tóm tắt phân tầng theo tổng số chương
- **Review 7 chiều** — consistency/character/pacing/continuity/foreshadow/hook/aesthetic (chiều thẩm mỹ chia 5 mục con, phải trích nguyên văn làm chứng)
- **Can thiệp real-time (Steer)** — gõ ý kiến sửa vào ô input bất cứ lúc nào, không cần pause
- **Đa LLM + model dị构** — mỗi vai trò một model

---

## 5. Quy trình làm việc (workflow): Sinh 1 chương như thế nào

### 5.1 Flow tổng cả cuốn

```
Nhu cầu → Architect lập khung + chương vòng cung đầu → Writer viết từng chương → Editor review cấp vòng cung
                                                          ↑                          │
                                                          ├── viết lại/đánh bóng ◄────┘
                                                          │
                                                   Architect展开 vòng cung/quyển kế (tham chiếu tóm tắt+snapshot)
```

### 5.2 Writer sinh 1 chương — thứ tự tool CỐ ĐỊNH (nội dung sáng tạo tự chủ, nhưng trình tự gọi tool nghiêm ngặt):

1. **`novel_context(chapter=N)`** — nạp context: tóm tắt前情, 伏笔, trạng thái nhân vật, style rules, gợi ý chương liên quan, dự báo chương kế. Trả về 4 nhóm: `working_memory` / `episodic_memory` / `reference_pack` / `selected_memory`.
2. **`read_chapter`** — đọc lại kết chương trước để tìm lại giọng văn & nhịp; đọc thêm `related_chapters` nếu được gợi ý.
3. **`plan_chapter`** — lưu构思 (mục tiêu, xung đột, đường cong cảm xúc). Nếu context đã có `chapter_plan` thì không lập lại.
4. **`draft_chapter(mode="write")`** — viết toàn bộ nguyên văn (PHẢI trước check_consistency).
5. **`read_chapter(source="draft")`** — đọc lại bản nháp.
6. **`check_consistency`** — đối chiếu setup/trạng thái nhân vật/timeline/伏笔/hợp đồng chương.
7. Nếu có lỗi cứng → `draft_chapter(mode="write")` ghi đè rồi tự审 lại.
8. **`commit_chapter`** — submit bản终. Trả **~19 trường sự thật**: `next_chapter` / `review_required` / `arc_end` / `volume_end` / `needs_expansion` / `needs_new_volume` / `book_complete` / `flow` (+ `rule_violations` nếu bật kiểm tra cơ học).

Sau `commit_chapter`, Writer dừng (StopAfterTools). Bước tiếp theo do **Flow Router** tính từ sự thật rồi下达 `[Host 下达指令]` cho Coordinator.

### 5.3 Vòng đời chỉ thị (prompt → LLM → xử lý → output)

```
Tool chỉ trả sự thật (commit_chapter → arc_end_reached, next_chapter, ...)
        │
Host (flow.Dispatcher) subscribe EventToolExecEnd (tool=subagent/reopen_book)
        │ Route(state) hàm thuần
[Host 下达指令] qua coordinator.FollowUp  ──►  Coordinator LLM sinh subagent tool_call kế tiếp
        │
Subagent (writer/editor/architect) thực thi → gọi tool → 落盘 → checkpoint
```

**Reminder驱动 mỗi lượt:** trước mỗi LLM call, Host đọc tầng sự thật, chạy generator hàm thuần sinh `<system-reminder>` inject vào — chỉ thị KHÔNG vào lịch sử bền vững, mỗi lượt tính lại từ sự thật.

---

## 6. Điểm thú vị / đáng chú ý về kiến trúc & design pattern

### 6.1 "LLM driven, Host serves" + Hybrid Coordinator

Bản refactor 2026-04-20 (`docs/refactor-flow-driven.md`) chia quyết định thành 2 loại:
- **Sáng tạo & phán quyết** (ngữ nghĩa/chất lượng/ý định) → LLM. Hưởng lợi tuyến tính khi model nâng cấp.
- **Định tuyến luồng** (đọc sự thật, tra bảng) → code. `flow.Router` là hàm thuần + unit test, tỉ lệ lỗi ≈ 0.

Họ đã cân nhắc & **bác bỏ phương án triệt để** (xóa hẳn Coordinator, Host gọi thẳng subagent) vì mất khả năng打断 (responsiveness), mất "góc nhìn cả cuốn", và InterventionAgent enum phân loại quá cứng. Phụ lục A của doc giữ lại để "tránh đi lại đường vòng".

### 6.2 "Ba铁律" (3 luật sắt)

1. **Tool chỉ trả sự thật, không trả chỉ thị điều phối** (`commit_chapter` trả `arc_end_reached`, không kèm chuỗi `[系统]...`). Trường `next_step` nội tuyến là gợi ý sự thật, không vi phạm.
2. **Định tuyến do Flow Router** — `Route(state)→*Instruction` thuần; trả `nil` = "để LLM tự phán". Kênh chỉ thị **không im lặng**: chỉ thị lặp lần N được gửi lại kèm sự thật "lần thứ N" (không threshold, không cầu chì).
3. **Coordinator KHÔNG thể vật lý `end_turn` trừ khi Phase=Complete** — `StopGuard` chặn ở tầng agentcore, 5 lần liên tiếp không cản được mới升级 terminate.

### 6.3 4 tầng ràng buộc flow subagent "không dựa nạng prompt"

Bài học rút ra: ràng buộc流程 bằng prompt không ổn định (model "sáng tạo" không nghe lời). Thay bằng 4 tầng code đồng thời:
- `StopAfterTools` / `StopAfterToolResult` (writer `commit_chapter` xong là dừng)
- `CheckpointDeltaGuard` (phải có checkpoint mới trước khi end_turn; 3 lần không có→terminate)
- `next_step` nội tuyến trong return value tool
- Kiểm tra归属/前置 trong tool (edit_chapter từ chối sửa chương không trong PendingRewrites; commit_chapter từ chối submit rỗng)

### 6.4 Sự thật & chỉ thị tách rời (decoupling)

Tool chỉ ghi sự thật; chỉ thị do Reminder tính lại mỗi lượt từ sự thật. "Sửa bug chỉ cần thêm 1 generator + 1 test". Chỉ thị không vào lịch sử, không bị nén, không trôi.

### 6.5 Quan sát chỉ quan sát (observer discipline)

`diag` đọc xuyên gần hết artifact + session + log nhưng **không bao giờ tự sửa/续跑/đổi luồng** — kỷ luật bất di. Đã từng có "idleResume" / "StallDetector" tự续跑, bị xóa vì che giấu nguyên nhân thật (thinking-only stop message vào lịch sử).

### 6.6 Lập kế hoạch cuộn (la bàn + tầm nhìn)

Mô phỏng tác giả网文 thật: **Compass** (hướng kết cục + đường dài hoạt động + ước lượng quy mô) cập nhật ở biên quyển; vòng cung **khung** (chỉ goal + ước số chương) → tới nơi mới展开 chi tiết. Khử "đại cương rỗng" ở chương 300+.

### 6.7 Quản lý context dài 4 tầng nén (`docs/context-management.md`)

Theo chi phí thấp→cao: `ToolResultMicrocompact` → `LightTrim` → `StoreSummaryCompact` (zero-LLM, thay tin nhắn cũ bằng tóm tắt store) → `FullSummary` (LLM兜底, prompt chuyên cho叙事). Có **Circuit Breaker** (3 lần fail→skip, half-open) và **ước lượng token CJK** (中文 `runes×1.5` thay vì `bytes/4` để không trễ nén). Writer có thêm `writerRestorePack` (inject restore sau FullSummary chống "mất trí nhớ").

### 6.8 Idempotency + atomic recovery

Mỗi write-tool kiểm checkpoint trước: nếu `Scope+Step+Digest` trùng → trả artifact cũ (skip). Ghi file `tmp + fsync + rename` → mất điện giữa chừng không hỏng data. LLM retry an toàn, không tạo chương trùng.

### 6.9 Chống livelock终态 (bài học «凡骨» ch204..347)

`commit_chapter.applyCompletion` có兜底 xác định: khi sách đã thỏa điều kiện hoàn thành khách quan (`layeredBookComplete`: queue rỗng + không vòng cung khung chờ展开 + chương展开 viết hết + 伏笔归零 + compass open_threads rỗng) thì tự MarkComplete — chống "writer viết越界 → guard chặn → retry vô hạn".

---

## 7. Cách chạy / build

### 7.1 Cài đặt nhanh (macOS/Linux, không cần Go)
```bash
curl -fsSL https://raw.githubusercontent.com/voocel/ainovel-cli/main/scripts/install.sh | sh
curl -fsSL .../install.sh | sh -s -- v1.2.3        # version cụ thể
go install github.com/voocel/ainovel-cli/cmd/ainovel-cli@latest   # qua Go
ainovel-cli --version   # / ainovel-cli update
```
Lần đầu chạy `ainovel-cli` → tự vào wizard引导 (chọn Provider → API Key → Base URL → model).

### 7.2 Build từ source (Dockerfile)
Multi-stage: `golang:1.25` (build `CGO_ENABLED=0 GOWORK=off`, `-trimpath -ldflags="-s -w"`) → `alpine:3.22` (chỉ ca-certificates + tzdata). ENTRYPOINT = `ainovel-cli`.

```bash
mkdir -p config workspace
# TUI
docker run --rm -it -v "$PWD/config:/root/.ainovel" -v "$PWD/workspace:/workspace" ghcr.io/voocel/ainovel-cli:latest
# Headless
docker run --rm -v "$PWD/config:/root/.ainovel" -v "$PWD/workspace:/workspace" \
  ghcr.io/voocel/ainovel-cli:latest --headless --prompt "viết bộ huyền huyễn dài"
# Compose
docker compose run --rm ainovel
```

`.goreleaser.yml`: build linux/darwin/windows × amd64/arm64, inject `main.version/commit/date` qua ldflags.

### 7.3 Config (`~/.ainovel/config.json`)

Thứ tự tìm (sau ghi đè trước): `~/.ainovel/config.json` (global) → `./.ainovel/config.json` (project) → `--config path`. `provider` là **key trong map `providers`** (con trỏ, không phải tên giao thức).

```jsonc
{
  "provider": "openrouter",
  "model": "google/gemini-2.5-flash",
  "providers": {
    "openrouter": { "api_key": "sk-or-v1-xxx", "base_url": "https://openrouter.ai/api/v1",
                    "models": ["google/gemini-2.5-flash", "google/gemini-2.5-pro"] }
  },
  "roles": {                          // model riêng từng vai trò (tùy chọn)
    "writer": { "provider": "anthropic", "model": "claude-sonnet-4" }
  },
  "style": "default"                   // default/suspense/fantasy/romance
}
```
Trường tùy chọn: `context_window` (ép window nén), `thinking` (off/minimal/low/medium/high/xhigh), `budget` (book_usd/warn_ratio/hard_stop), `notify` (run_end/repeat/budget), `providers.<n>.extra` (headers/user_agent/anthropic_beta), `providers.<n>.extra_body` (temperature/top_p...). `ollama`/`bedrock`/proxy có `type` được phép bỏ `api_key`.

### 7.4 Output structure
Mỗi cuốn bind vào thư mục khởi động, sản phẩm rơi vào `{cwd}/output/novel/`:
```
output/{novel_name}/
├── chapters/01.md ...          # bản终 Markdown
├── summaries/  drafts/  reviews/
└── meta/
    ├── premise.md  outline.json  layered_outline.json  compass.json
    ├── characters.json  world_rules.json  progress.json  timeline.json
    ├── foreshadow.json  state_changes.json  style_rules.json  cast_ledger.json
    ├── snapshots/  checkpoints.jsonl  user_directives.json
    ├── sessions/coordinator.jsonl  sessions/agents/writer-*.jsonl   # log mỗi agent
    └── diag-export.md  simulation_profile.json
```
Chạy lại cùng thư mục = tự resume từ checkpoint gần nhất. Xóa `output/` = viết lại từ đầu.

---

## 8. Dependencies chính (go.mod)

**Direct:**
- `github.com/voocel/agentcore v1.7.2` — kernel Agent (tool-calling, streaming, context engine, StopGuard, ToolGate, SubAgentConfig)
- `github.com/voocel/litellm v1.6.18` — gateway LLM thống nhất
- `github.com/charmbracelet/bubbletea v1.3.10` + `bubbles v1.0.0` + `lipgloss v1.1.0` + `x/ansi` — TUI
- `golang.org/x/text v0.38.0` — encoding (GBK/BOM khi import)
- `gopkg.in/yaml.v3 v3.0.1` — parse front-matter rules

**Indirect đáng chú ý:** `atotto/clipboard` (copy), `mattn/go-runewidth` + `rivo/uniseg` + `clipperhouse/uax29` (đo độ rộng ký tự CJK trong TUI), `muesli/termenv`, `golang.org/x/image` (EPUB cover?).

Lưu ý: `agentcore` và `litellm` là thư viện của cùng tác giả (voocel), liên kết qua `go.work` (thư mục anh em `../agentcore`, `../litellm`) khi dev. Dockerfile build với `GOWORK=off` (dùng version pinned trong go.mod).

---

## 9. Nội dung `rules.md.example`

Đây là **template quy tắc viết tùy chỉnh** cho người dùng — cơ chế "khử mùi AI & tùy chỉnh" không cần sửa source. Cấu trúc 2 lớp:

### 9.1 Lớp đơn giản (mặc định)
Chỉ cần viết **văn xuôi Markdown** bằng tiếng人话 (vd "主角别写成圣母", "多用身体感知") — editor审 theo ngữ nghĩa, zero format zero YAML. Các section ví dụ: `# 风格`, `# 角色`, `# 设定`, `# 偏好正文的语义提示`.

Độ nghiêm theo từ khóa: **严禁/不准/绝不** → editor xếp critical → rewrite; **避免/不要** → error/warning; **尽量/最好** → tham khảo.

### 9.2 Lớp nâng cao tùy chọn (front-matter YAML)
Chỉ thêm khi cần kiểm tra cơ học cứng (字数/禁词):
```yaml
genre: xianxia                 # tag题材, truyền vào working_memory.user_rules.structured.genre
chapter_words: 3000-6000       # lệch <20% warning, ≥20% error
forbidden_chars: ["——"]       # xuất hiện ≥1 lần → error
forbidden_phrases: ["某种程度上", "值得注意的是"]   # khớp子串 literal, không wildcard
fatigue_words: { 不禁: 1, 竟然: 1, 仿佛: 2 }       # quá N lần/chương → warning
```
Front-matter do `commit_chapter` kiểm cơ học → `rule_violations`; văn xuôi Markdown do editor LLM phán → map vào 7 chiều review.

### 9.3 Thứ tự nạp (cao → thấp, hợp nhất theo字典序 tên file)
1. `./.ainovel/rules/*.md` — quy tắc cuốn này (bind cwd)
2. `~/.ainovel/rules/*.md` — sở thích global (dùng chung mọi cuốn)
3. `assets/rules/default.md` — baseline nội tại (blacklist khử AI cơ học; baseline ngữ nghĩa ở `assets/references/anti-ai-tone.md`)

Cùng trường khai nhiều nơi giá trị khác → **gần ưu tiên**; `fatigue_words` hợp nhất theo từ. Xung đột ghi vào diag nội bộ (không vào LLM context), không chặn nạp. File đặt sai path bị loader bỏ qua âm thầm → `build.go::logRulesLoaded` in log khởi động cho thấy nguồn thực đọc + giá trị字数 (để debug).

---

## 10. Tóm tắt nhanh (TL;DR)

`ainovel-cli` là **engine viết tiểu thuyết dài tự động bằng Go**, kiến trúc "LLM driven, Host serves": một Coordinator LLM chạy 1 Run dài (100k turn) điều phối 3 subagent (Architect/Writer/Editor, mỗi cái context+model riêng) cộng tác qua Store (filesystem nguyên tử). Host chỉ start/resume/route/observe — định tuyến luồng do **Flow Router hàm thuần** (~150 dòng) còn quyết định sáng tạo/phán quyết để cho LLM. Tools chỉ trả sự thật JSON + ghi checkpoint cấp step (phục hồi crash chính xác). Hỗ trợ kế hoạch cuộn 2 tầng cho 500+ chương, quản lý context 4 tầng nén, review 7 chiều, can thiệp real-time, import/export (TXT/EPUB), 仿写画像, đa LLM provider qua litellm. Triết lý xuyên suốt: **"đẩy độ phức tạp từ code sang model — code càng ít càng ít chỗ hỏng, để kiến trúc tự tốt lên mỗi khi model nâng cấp"**.
```
