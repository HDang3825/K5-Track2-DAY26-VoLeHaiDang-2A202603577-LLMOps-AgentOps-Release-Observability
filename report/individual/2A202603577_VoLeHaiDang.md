# Báo cáo cá nhân · Day26 Release gate — VoLeHaiDang-2A202603577

## 1. Thông tin

- **Họ tên:** Võ Lê Hải Đăng
- **MSSV (trùng `student.yaml`):** `2A202603577`
- **Email:** `910volehaidang2019@gmail.com`
- **Link repository:** `https://github.com/HDang3825/K5-Track2-DAY26-VoLeHaiDang-2A202603577-LLMOps-AgentOps-Release-Observability.git`
- **Dataset version:** `ds-74e6db187b` (20 ticket chuẩn) và `ds-397e290a73` (20 ticket mùa cao điểm - B2)
- **Hệ điều hành / Python:** Windows / Python 3.11.4

---

## 2. CP1 — Trace agent ADK

- **Kết quả chạy `src/part1_adk_tracing.py`:**
  - **Example 1 (`hello_agent` + tool `say_hello`):** Agent đã gọi tool `say_hello` và trả lời `"Hello! How can I help you today?"`
  - **Example 2 (`hello-agent-request`):** Trace được gắn `trace_name="hello-agent-request"`, `tags=["google-adk", "cookbook"]`, `metadata={"example": "named-trace"}`
  - **Example 3 (`research-pipeline`):** Pipeline `researcher -> writer` chạy tuần tự qua `Workflow`, truyền kết quả qua session state `research_notes`
  - **Example 4 (`adk-request` + score):** `Scored trace_id: 2b78e2e6f1eb8c31eb99d1d814d4346b` (đã gắn score `user-feedback = 1`, `NUMERIC`, comment `"The answer was helpful."`).
- **Vì sao Example 2 phải dùng `run_async()`:**
  - `propagate_attributes(...)` của Langfuse sử dụng OpenTelemetry context (async/contextvar). Khi dùng `runner.run()` (hàm đồng bộ tự tạo event loop hoặc chạy thread riêng), context hiện tại không tự động truyền vào các span con bên trong Google ADK, nên `trace_name`, `tags`, `metadata` sẽ bị mất. Dùng `runner.run_async()` giữ nguyên OTel context xuyên suốt quá trình thực thi.

---

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a` (`release/bundles/v1.yaml`).
- **Trường nào nằm trong digest, trường nào không, vì sao:**
  - **Nằm trong digest (`PINNED_FIELDS`):** `model`, `params`, `prompt`, `tools` — đây là các trường trực tiếp quyết định hành vi và chất lượng đầu ra của LLM.
  - **Không nằm trong digest:** `name`, `description`, `commit_message` — đây là metadata mô tả cho con người đọc, thay đổi chúng không làm thay đổi hành vi của model nên không cần tạo digest mới.
- **Metric baseline v1 (`submission/reports/eval-v1-417e8368.json`):**
  - `n = 20` (chấm 20, `judge_coverage = 100.0%`)
  - `score = 75.0%` (`category: 95.0%`, `priority: 70.0%`, `escalate: 60.0%`)
  - `json_valid_rate = 95.0%`, `tool_error_rate = 0.0%`
  - `p95_latency_ms = 1047 ms`, `cost_per_item_usd = $0.000065`
- **Field yếu nhất và 2 trace minh họa:**
  - Field yếu nhất là **`escalate` (60.0%)**, tiếp theo là `priority` (70.0%).
  - 2 trace minh họa lỗi `escalate` trên v1:
    1. Ticket `T004` — `trace_id`: `bb70d4f023eaa8588bdb57b4d7488e2d` (`category: True, priority: True, escalate: False`)
    2. Ticket `T008` — `trace_id`: `5b40f8061b7f7112fb6c96be505a1c82` (`category: True, priority: True, escalate: False`)
- **Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:**
  - Khi sửa `v1.yaml` (thay đổi trường pinned) rồi chạy `eval --label production`, CLI báo lỗi digest không khớp với `registry.json` và từ chối chạy. Điều này đúng với nguyên tắc **version bất biến (immutable version)**: một khi đã đăng ký, không được sửa đè lên artifact cũ mà phải tạo bundle mới (ví dụ `v2.yaml`) để đảm bảo khả năng truy vết và rollback chính xác.

---

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE:**
  - **Lệnh:** `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate scratch/eval-v1-limit10.json` (log lưu tại `submission/evidence/cp3-gate-inconclusive.txt`).
  - **Kết quả:** `GATE (gate-v1): INCONCLUSIVE` — lý do: `candidate thiếu mẫu: n=10 < 15`.
- **Lần thử với bundle `scratch/v1-temp.yaml` (tăng `temperature: 0.9`):**
  - **Lệnh:** `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-a20cae0b.json` (log lưu tại `submission/evidence/cp3-gate-temp.txt`).
  - **Kết quả:** `GATE (gate-v1): FAIL` — `score` tụt từ `75.0%` xuống `66.7%` (`score_drop = 0.0833 > 0.02`), các check còn lại (`json_valid_rate = 0.95`, `tool_error_rate = 0.0`, `p95_latency_ratio = 1.0`, `cost_ratio = 1.0`) đều đạt.
- **INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS:**
  - `FAIL` nghĩa là đã có đủ bằng chứng (đủ mẫu, đủ judge coverage) và ít nhất 1 check chất lượng không đạt.
  - `INCONCLUSIVE` nghĩa là **chưa đủ bằng chứng** để kết luận (thiếu mẫu hoặc judge chưa chấm đủ). Nếu coi `INCONCLUSIVE` là `PASS` thì một bản lỗi có thể lọt qua chỉ vì chạy thiếu test hoặc judge bị timeout.
- **Vì sao `score_drop` so với baseline:**
  - Để bắt được trường hợp "tụt vài điểm nhưng vẫn trên ngưỡng tuyệt đối" (regression âm thầm), đảm bảo bản mới không làm giảm chất lượng so với bản đang chạy ổn định trên production.

---

## 5. CP4 — Candidate và phát hành

- **Thay đổi trong `release/bundles/v2.yaml`:**
  - Giữ nguyên model `logix-mini`, giảm `temperature` từ `0.2` xuống `0.1`, và bổ sung hướng dẫn rõ ràng trong `prompt` về tiêu chí phân loại `priority` (P1/P2/P3) và điều kiện `escalate` (true khi P1 hoặc khách hàng khiếu nại gay gắt / dọa hủy đơn / yêu cầu gặp quản lý).
- **Metric v1 → v2:**

| Metric | v1 (`sha256:417e8368e80dc27a`) | v2 (`sha256:7c20e6b2aa415afd`) |
|---|---|---|
| `score` | 75.0% | **91.7%** |
| `category / priority / escalate` | 95.0% / 70.0% / 60.0% | **95.0% / 90.0% / 90.0%** |
| `p95 latency` | 1047 ms | 1086 ms (`ratio = 1.0374 <= 1.3`) |
| `cost / item` | $0.000065 | $0.000080 (`ratio = 1.2308 <= 2.0`) |

- **Đánh đổi cost/latency so với giới hạn trong policy:**
  - Prompt dài hơn làm `cost/item` tăng 23.08% (từ `$0.000065` lên `$0.000080`) và `p95 latency` tăng 3.74% (từ `1047 ms` lên `1086 ms`). Cả hai đều nằm rất an toàn dưới ngưỡng cho phép của policy (`cost_ratio <= 2.0`, `p95_latency_ratio <= 1.3`), đổi lại `score` tăng mạnh +16.7 điểm phần trăm (`priority` +20%, `escalate` +30%).
- **Release `paused` và `promoted`:**
  - `PAUSED` (`--judge-timeout 0.3`): `release_id = rel-07c3ab899d`, `judge_coverage = 0.6 < 0.9`, production giữ nguyên `v1`. Evidence: `submission/reports/rel-07c3ab899d-*.json`.
  - `PROMOTED`: `release_id = rel-8a049744f9`, `GATE: PASS`, production chuyển sang `v2`. Evidence: `submission/reports/rel-8a049744f9-*.json`.
- **Link PR có check `eval-gate` xanh:** 
- **So sánh trace v1 và v2 trên cùng ticket:** 

---

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline (UTC, từ `release/audit_log.jsonl`):**
  - `2026-12-12T09:13:00+00:00` — `rel-6684399cf8`: Chạy gate cho `v3-hotfix.yaml` → **BLOCKED** (`FAIL`), production giữ nguyên `v2`.
  - `2026-12-12T09:13:28+00:00` — `rel-f4a16673a6`: Sales ép đẩy gấp → **OVERRIDE-PROMOTED** (`emergency-promotion-v1`, ticket `INC-20261212`), production chuyển sang `v3`.
  - `2026-12-12T09:13:52+00:00` — `rel-060ead20c3`: Chạy `eval --label production` xác nhận regression → **ROLLBACK** về `v2` (`rolled-back`), production khôi phục về `v2`.
- **Thay đổi trong hotfix (`diff` với v2):**
  - Trường pinned khác nhau: `['params']` — `temperature` bị tăng từ `0.1` lên `1.3` (commit message: `"Tăng độ sáng tạo cho phần summary gửi khách"`).
- **Nguyên nhân gốc và chuỗi bằng chứng:**
  - Tăng `temperature` lên `1.3` làm model sinh output thiếu ổn định, không tuân thủ định dạng JSON.
  - **Biểu hiện trong trace (`submission/reports/eval-v3-hotfix-b3444210.json`):**
    1. Ticket `T008` — `trace_id`: `fd91ed79974e385acc1b4e713284eba9` (`json_valid = False`)
    2. Ticket `T030` — `trace_id`: `eb71bc32475ba6e6a475e1241e2d1bdf` (`json_valid = False`)
  - **Check gate hỏng:**
    - `json_valid_rate`: `0.8500 < 0.95` (FAIL)
    - `score_drop`: `0.2667 > 0.02` (FAIL, score tụt từ `91.7%` xuống `65.0%`)
- **Nếu policy chỉ có ngưỡng tuyệt đối:**
  - Nếu không có ngưỡng tuyệt đối `json_valid_rate >= 0.95` mà chỉ đặt ngưỡng `score` tuyệt đối (ví dụ `score >= 60%`), lỗi này có thể lọt qua vì `score = 65.0%` vẫn trên `60%`. Nhờ `score_drop <= 0.02` so với baseline (`91.7%`), gate bắt được ngay mức tụt `26.7%`.
- **Override:**
  - `reason`: `"Sales yeu cau day hotfix gap trong dem"`, `ticket`: `"INC-20261212"`.
  - Kiểm soát override: chỉ cho phép tên override nằm trong `allowed_overrides`, bắt buộc có `reason` + `ticket` sự cố, ghi audit trail đầy đủ, và nên giới hạn thời gian (auto-rollback hoặc cảnh báo nếu không có người duyệt cấp cao).
- **Rollback:**
  - **Lệnh:** `python src/run.py rollback --to-version 2 --reason "Regression nghiem trong: json_valid 85%, score tut 26.7%" --ticket INC-20261212`
  - Thực hiện tức thì (< 1 giây) bằng cách **dời nhãn `production` về `v2`** trong `registry.json` (không cần build/deploy lại code).
- **Phòng ngừa:**
  - Không cho phép chỉnh `temperature > 0.5` cho các tác vụ trích xuất JSON có cấu trúc; bắt buộc mọi hotfix phải qua PR + `eval-gate` xanh trước khi merge.
- **Link PR có check `eval-gate` đỏ:** 

---

## 7. Bonus

- **B1 — Canary (`src/lab/canary.py`, `tests/test_my_canary.py`):**
  - Đã cài `assign` và `abort` trong `StickyRouter` và viết 2 unit test kiểm tra: (1) session đã gán `stable` ở mức 5% không bị đổi sang `canary` khi tăng tỉ lệ lên 50%; (2) `abort()` đưa `canary_percent` về 0, trả về danh sách session `canary` cần drain, giữ nguyên session `canary` cũ và điều hướng session mới về `stable`.
  - Hash ổn định theo `session_id` vẫn chưa đủ vì nếu mỗi lượt lại so sánh `bucket(session_id) < canary_percent` hiện tại, một session có `bucket = 20` sẽ đang ở `stable` lúc 5% và bị nhảy sang `canary` giữa chừng khi tăng lên 25%.
- **B2 — Drift (`src/lab/drift.py`):**
  - Chạy `python src/run.py drift` (log tại `submission/evidence/b2-drift.txt`): **`PSI = 1.8813 -> drift`** (tỉ lệ `giao_tre` tăng từ `20.0%` lên `57.5%`, `hang_hong` giảm từ `40.0%` xuống `5.0%`).
  - Chạy `eval --label production --dataset peak` (`submission/reports/eval-v2-7c20e6b2.json`): dù bundle `v2` không đổi, `score` giảm nhẹ từ `91.7%` xuống **`88.3%`** (`cat: 75.0%, pri: 95.0%, esc: 95.0%`).
  - Đề xuất cảnh báo: đặt ngưỡng `watch` khi `0.1 <= PSI <= 0.2` và `alert` khi `PSI > 0.2` kết hợp cửa sổ trượt (sliding window) tối thiểu 100–200 ticket để tránh báo động giả.

---

## 8. Khó khăn và cách xử lý

- Trong môi trường sandbox ban đầu không có kết nối mạng nên `part1_adk_tracing.py` và các lệnh gửi trace lên Langfuse gặp `getaddrinfo failed`. Đã xử lý bằng cách chạy các lệnh cần gửi trace ở chế độ có mạng và kiểm tra lại toàn bộ báo cáo JSON/audit log.

---

## 9. Tự đánh giá

- Đã hoàn thành đầy đủ CP0–CP5 và cả 2 phần Bonus B1, B2; `pytest -q` pass 11/11 test.
- Còn cần bổ sung: chụp ảnh trace Langfuse và tạo 2 PR trên GitHub Actions (`v2.yaml` xanh và `v3-hotfix.yaml` đỏ) trước khi nộp link repo lên LMS.

---

## 10. Tài liệu tham khảo

- Tài liệu bài giảng Day26 (LLMOps & AgentOps — Release & Observability), `README.md`, `CHECKPOINTS.md`, `RULES.md`.
- Công cụ AI đã dùng: Trợ lý AI hỗ trợ viết code các hàm TODO (`part1_adk_tracing.py`, `bundle.py`, `gate.py`, `release.py`, `canary.py`, `drift.py`), chạy CLI kiểm chứng và tổng hợp số liệu báo cáo.
