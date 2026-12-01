# Báo cáo Lab Day 17 — Agent Knowledge Base

**Họ tên:** Vũ Duy Khánh · **MSSV:** 2A202603865 · **Model:** `LLM_PROVIDER=anthropic`, `MODEL_STRONG=claude-sonnet-5-5`, `MODEL_FAST=claude-haiku-5-5`

> Hybrid chưa chạy đủ 25 câu (thiếu q12–q25) nên không đưa vào so sánh.

## 0. Đọc repo

1. **Công bằng:** mọi hệ thống dùng chung `llm.chat()` và `generate()` (cùng prompt, model, `max_tokens`), chỉ khác context. Cache trúng vẫn cộng token và latency gốc. Token song song: `Usage` là thread-local, `imap` gộp bộ đếm của worker về thread gọi (có lock).
2. **Metadata:** `prev/next` → cạnh `NEXT`, tool `follow_links`; `links` → `LINKS_TO`; `symbols` → node `sym:`/`obj:`, cạnh `MENTIONS`, nền cho `RELATED` và seed GraphRAG.
3. **Loại câu:** single_hop 13, multi_hop 4, cross_component 3, aggregation 2, unanswerable 2, conflict 1.

## 1. Corpus

110 trang, 443 612 ký tự; 41% là Timeline (`timeline-js` 24 trang, `timeline-react` 21). Dài nhất `timeline-js-api` (41 246 ký tự), ngắn nhất `examples-teammessages` (105). 16 cặp gần trùng (Jaccard ≥ 0,5), tất cả là React ↔ JS. Chỉ 34/110 trang có symbol (266 symbol).

**Nhận xét:** bản sao React/JS chiếm chỗ trong top-k; đáp án hay nằm ở trang thứ hai (q10: chỉ trang map-mode nói `view3d` bị bỏ qua); có mâu thuẫn thật về PDF export giữa ba trang (mục 4).

## 2. Chunking

| k = 6, 23 câu có gold | `fixed` | `heading` |
|---|---|---|
| Gold-page recall | 0,92 | 0,93 |
| MRR | 0,86 | **0,95** |
| Context TB (ký tự) | 6 653 | **3 673** |

Recall gần như bằng nhau, nhưng `heading` xếp trang đúng lên đầu tốt hơn với context ngắn hơn 45%; q11 lấy đủ 3/3 trang gold (fixed 2/3). Bỏ breadcrumb không đổi recall nhưng đẩy gold xuống (q10 hạng 1 → 5). k = 10 đạt recall 0,96.

## 3. Agentic

Judge lỗi parse hoặc action lạ đều quy về `answer`. Đã sửa `_context`: bản gốc cắt phần đầu evidence (kết quả search ban đầu) mà vẫn tính các trang bị cắt vào recall; bản sửa chọn nguyên mục theo ngân sách và `pages` chỉ gồm trang thật sự có trong context.

**Số bước:** 21 câu dừng ở bước 1; q07, q13, q25 cần 2 bước; q24 cần 4 bước. Không câu nào tràn context. Trung bình **2,2 lời gọi/câu so với 1,0 của flat**.

| Câu | Số bước | Chuỗi hành động | Dừng vì |
|---|---|---|---|
| ⏳ (một câu 1 bước) | 1 | answer | sufficient |
| q07 | 2 | ⏳ | ⏳ |
| q24 | 4 | ⏳ | ⏳ |

**Nhận xét:** 2/4 câu nhiều bước là câu unanswerable (q24, q25): agent tốn bước nhiều nhất để đi tìm thông tin không tồn tại. Với 21/25 câu, agentic gần như là flat với k = 4, nên vẫn rẻ hơn flat (0,0051 so với 0,0054 USD/câu) dù gấp đôi số lời gọi, nhưng kém hơn 2 điểm %.

## 4. Wiki

16 trang React được gộp vào trang JS. `_lint.md` có **29 dòng `CONFLICT:`** (con số 32 trong `index_costs.json` tính cả các dòng "no conflicts found" nên không dùng). Chi phí index **1,05 USD**.

**Kiểm chứng mâu thuẫn PDF:**
- Dòng wiki (`_lint.md`): `- **export**: CONFLICT: PDF export requires no dependency…` ⏳ (dán nốt phần còn lại của dòng)
- `features-pdf-export`: *"None. The PDF writer is built into Nexus…"*
- `about-security`: *"Using PDF chart export requires importing PDFKit…"*

**Nhận xét:** wiki là hệ thống duy nhất đúng câu conflict (q11), nhưng có 7 câu lấy đúng trang mà vẫn sai (q04, q06, q09, q12, q14, q21, q22), vì tóm tắt làm mất chi tiết: giá trị mặc định, danh sách font, giá trị trả về. Ví dụ q14: câu trả lời thiếu ý "trang React trỏ sang Migration Guide của JS" và thêm một ý thừa.

## 5. Knowledge graph

Cạnh: deterministic 1 242, llm 872, derived 1 849. Node: 110 Page, 266 Symbol, 710 entity từ LLM (Feature 222, Option 139, Value 109, …). Chi phí index **1,44 USD**.

Triple: đề xuất 878, giữ 872. Sai ontology 0%, sai evidence 0%; loại 6 triple tự trỏ, 1 type bị đổi về `Feature`. Hai bộ lọc bắt buộc không loại được gì, nhưng điều đó không có nghĩa là không có triple sai: `evidence_ok` chỉ kiểm câu trích có trong trang, không kiểm nó có ủng hộ quan hệ không.

- 3 triple hữu ích nhất: ⏳
- 1 triple sai lọt lưới: ⏳

## 6. GraphRAG

Offline: hub cut-off giảm subgraph từ 244 xuống 116 node, đổi lại recall giảm nhẹ (0,94 → 0,91). Ban đầu các trang hub chiếm hết chỗ (recall 0,80); thêm điểm thưởng cho trang BM25 top-3 đưa recall lên 0,91.

**q11 (conflict):** graph lấy đủ 3/3 trang gold (recall 1,00) nhưng vẫn chỉ được 0,5 điểm, giống flat. So với top-6 của flat, subgraph của graph thêm `installing-graph-nexus-and-typescript` và không có `graph-nexus`. Lấy đủ cả hai phía của mâu thuẫn chưa đủ để generator nói ra mâu thuẫn.

**Kết quả thật:** graph có recall cao nhất (96%) nhưng accuracy chỉ 86%, kém flat có ý nghĩa thống kê. 6 câu lấy đúng trang mà vẫn sai (q03, q07, q11, q14, q16, q17), nên graph hỏng ở **context và khâu sinh câu trả lời**, không ở khâu tìm trang.

| | Số trang khác nhau / câu | Context TB (token) |
|---|---|---|
| flat | 3,56 | 953 |
| graph | 6 | 2 596 |

**Giả thuyết:** graph không thiếu văn bản, mà phân bổ văn bản theo chiều rộng thay vì chiều sâu. Flat lấy 6 chunk từ khoảng 3,6 trang, tức thường có vài section của cùng trang liên quan nhất. Graph lấy đúng 1 chunk cho mỗi trang trên 6 trang, cộng tới 40 dòng fact, với context dài gấp 2,7 lần. Khi đáp án cần nhiều section của trang trả lời, graph chỉ có một section của trang đó, phần còn lại của context là trang phụ và fact gây nhiễu.

Bằng chứng: 4 câu mà flat đúng (1,0), graph sai (0,5) dù graph lấy đủ trang gold (recall = 1):

| Câu | Loại | Chunk của trang gold trong top-6 flat | Graph |
|---|---|---|---|
| q03 | single_hop | 3 | 1 chunk (1 trang gold) |
| q14 | cross_component | 5 | 1 chunk mỗi trang (2 trang gold) |
| q16 | single_hop | 3 | 1 chunk (1 trang gold) |
| q17 | multi_hop | 5 | 1 chunk mỗi trang (2 trang gold) |

Ở q14 và q17, flat dành 5/6 chunk cho hai trang gold, còn graph chỉ có 2 chunk cho chúng trong context dài gấp 2,7 lần. Có thể kiểm chứng tiếp bằng cách cho graph lấy 2–3 chunk ở trang được xếp cao nhất.

## 7. Benchmark

| system | accuracy | recall | latency (s) | calls | tokens in/out | cost/q (USD) |
|---|---|---|---|---|---|---|
| closed_book | 14% | 0% | ⏳ | ⏳ | ⏳ | ⏳ |
| flat | **94%** | 93% | ⏳ | 1,0 | ⏳ | 0,0054 |
| agentic | 92% | 92% | ⏳ | 2,2 | ⏳ | **0,0051** |
| wiki | 84% | 93% | ⏳ | ⏳ | ⏳ | 0,0094 |
| graph | 86% | **96%** | ⏳ | ⏳ | ⏳ | 0,0114 |

| Loại (n) | closed | flat | agentic | wiki | graph |
|---|---|---|---|---|---|
| single_hop (13) | 15% | **100%** | 96% | 88% | 92% |
| multi_hop (4) | 0% | **88%** | **88%** | **88%** | 75% |
| cross_component (3) | 0% | **100%** | **100%** | 50% | 83% |
| conflict (1) | 0% | 50% | 50% | **100%** | 50% |
| aggregation (2) | 0% | 75% | 75% | 75% | 75% |
| unanswerable (2) | 75% | 100% | 100% | 100% | 100% |
| Nhóm bonus (8) | 0% | **88%** | **88%** | 75% | 75% |

1. **Thắng theo loại câu:** flat thắng hoặc hoà ở mọi loại trừ conflict, nơi chỉ wiki đúng.
2. **Recall có giải thích accuracy không?** Không. Recall gần như bằng nhau (92–96%) trong khi accuracy chênh 10 điểm %, và graph có recall cao nhất nhưng accuracy gần thấp nhất. Số câu recall = 1 mà sai: flat 2 (q07, q11), agentic 2 (q07, q22), wiki 7, graph 6. Khác biệt giữa các hệ thống nằm ở *những gì có trong context*: wiki có trang nhưng chi tiết đã bị tóm tắt mất; graph có trang và nhiều văn bản hơn flat, nhưng rải ra 6 trang nên chỉ có một section của trang trả lời (mục 6). Lỗi do retrieval thấy ở q18 (recall 0,5, điểm 0,5) với flat, agentic và graph; chỉ wiki lấy đủ trang và đúng câu này. Agentic còn thiếu trang ở q11 (recall 0,67).
3. **Hoà vốn:** wiki và graph đắt hơn flat mỗi câu, nên không bao giờ thu hồi được khoản index (1,05 và 1,44 USD). Với 1 000 câu: flat 5,4 USD, wiki 10,45 USD, graph 12,84 USD.
4. **Kiểm tra tay 5 câu:** đồng ý ⏳/5. Có 1 phản hồi judge không parse được, bị tính 0 điểm. Judge cùng model với generator nên có thể thiên vị văn phong của chính nó.
5. **Bootstrap 95% CI:**

| Cặp | CI | Kết luận |
|---|---|---|
| flat − agentic | [+0,00, +0,06] | sát 0 |
| flat − wiki | [−0,04, +0,24] | chứa 0 |
| flat − graph | [+0,02, +0,16] | **có ý nghĩa** |
| agentic − graph | [−0,02, +0,14] | chứa 0 |

**Giới hạn:** chỉ 25 câu, trong đó 1 câu conflict; chạy một lần; judge cùng model với generator.

## 8. Khuyến nghị

Dùng **flat RAG trên `heading_chunks` + BM25**: chính xác nhất (94%) và rẻ. Flat mất điểm ở 3 câu: q07 và q11 lấy đủ trang nhưng trả lời thiếu, q18 thiếu một trang gold (lỗi chung của mọi hệ thống trừ wiki). Agentic ngang ngửa và rẻ hơn một chút, nhưng tốn gấp đôi số lời gọi và dồn các bước thêm vào câu unanswerable. Không dùng GraphRAG: recall cao nhất nhưng kém flat có ý nghĩa và đắt gấp đôi. Recall không phải chỉ số đủ để chọn hệ thống; điều quyết định là context có đủ sâu vào trang liên quan nhất hay không. Wiki không nên dùng để trả lời câu hỏi, nhưng đáng chạy offline để **phát hiện mâu thuẫn trong tài liệu** (29 dòng `CONFLICT:`).