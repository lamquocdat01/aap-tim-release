# ĐĂNG KÝ TRƯỚC — SITE 2 · ADDENDUM 1 (đính chính và measurand phụ)

> **Có hiệu lực từ lúc băm.** Soạn ngày 2026-11-29 chiều; tác giả duyệt tối 2026-11-29 với hai chỉnh (câu cận FAR intrusion ở (iii); quy tắc dedup của mẫu FN ở (i)). Giá trị sha256 của chính file này không ghi được trong file: nó nằm ở `PREREG_SITE2_ADDENDUM1.sha256` (laptop, `00_Plan\`) và ở một dòng của `logs/prereg.log` trên Orin.
>
> Addendum này **không sửa** `PREREG_SITE2_FINAL.md` (sha256 `cf978cdee85228181cdd7bac37b794f935dff2fe5e7441a8aa9b5f859e7b07a4`, có hiệu lực từ D0). Nó chỉ thêm đính chính và quy tắc phân tích. Mọi mục không nhắc tới ở đây giữ nguyên như FINAL: κ′, ngưỡng, kênh, khung giờ, quy tắc loại (mục 4), bơm clip (mục 6), quy tắc đóng (mục 8), gán nhãn (mục 10).

## 0. Thời điểm và cơ sở quyết định

- **Quyết định sau D0** (2026-11-29 12:00 +07) **và trước khi đóng corpus.** Corpus đang chạy, `CORPUS_CLOSED` chưa có.
- **Chỉ dựa trên dữ liệu site 1 và code:**
  - code engine `33ebefb` (`B5_COOLDOWN_33ebefb.md`);
  - replay `runs/m1` và chỉ mục alert live tới 02-09 của site 1 (`analysis/g4_episode_gap.json`);
  - mô phỏng độ phủ hiệu chỉnh theo site 1 (`C2_C3_REPORT.md`).
- **Không dựa trên số đếm hay FAR nào của site 2.** Ngoại lệ duy nhất là sự cố đã khai ở mục (iv): phiên phân tích đã thấy số alert theo kênh của 19 phút đầu. Không quyết định nào ở (i)–(iii) dùng các số đó:
  - (i) là đọc code;
  - (ii) chọn g bằng một quy tắc trên khoảng cách giữa các alert ở site 1;
  - (iii) chọn phương pháp khoảng từ mô phỏng hiệu chỉnh theo site 1.
- **Tỷ số live/replay trên lưới g ở site 1 đã được biết trước** (B4, sáng 29-11). Quy tắc chọn g ở (ii) không dùng các tỷ số này.

## (i) Đính chính cooldown

**FINAL mục 1** ghi "fall `confidence > 0,45` (confirm 4 frame, cooldown 30 s)". Câu này đúng cho fall và giữ nguyên. Phần sau bổ sung cho các kênh còn lại, theo code `33ebefb` (file:dòng ở `07_Resubmit3\B5_COOLDOWN_33ebefb.md`):

| Kênh | Live (site 1 và site 2) | Replay (harness `aap_offline_runner.py`) |
|---|---|---|
| intrusion | **Một alert cho mỗi track ID** trong suốt đời track. Không có cooldown theo thời gian. Bật lại khi có ID mới, khi track vắng > 10 s, hoặc khi engine khởi động lại (`stream_manager.py:147`, `ai_pipeline.py:376, 625–642`) | 30 s mỗi track, tính theo giờ video; do harness đặt |
| helmet (chế độ chuẩn) | Như intrusion. Trước đó phải có 5 frame cờ liên tiếp | 30 s mỗi track (harness) |
| fall | Khoá 30 s mỗi track của module fall. Bật lại khi thấy người không ngã, hoặc khi đổi ID | Giống hệt live |
| smoke/fire | **Không dedup:** mỗi lượt `process_frame` ra một alert khi phiếu bầu còn đạt (`smoke_fire_check.py:49, 389–392`) | Giống hệt live |

- Biến môi trường `ALERT_COOLDOWN=30` **không được code nào đọc**. Cột `cooldown_seconds` của `ai_module_global_configs` (60/120/30 s) cũng không có hiệu lực ở live. Hai chỗ này được ghi thành SM9, SM10 và phần mở rộng của SM8 trong bảng declared-vs-observed.
- **Tử số FAR lấy từ bảng `ai_events`, không đếm từ file snapshot.** `ai_events` được ghi trước mọi lớp thông báo và không bị dedup thêm. Tên file snapshot chỉ phân giải tới 1 giây, nên với smoke/fire hai alert cùng khoá trong cùng một giây sẽ ghi đè nhau.
- **Mẫu FN (FINAL mục 10), làm rõ (tác giả duyệt):** một phút không có alert, mà người trong khung đã được báo trước đó trên **cùng track ID**, thì ghi là "đã báo (dedup)", không tính là sót. Quy tắc này suy ra từ định nghĩa sự kiện đã đóng băng (một người = một sự kiện); nó không phải ngưỡng mới.
  - **"Cùng track ID" lấy từ ID đã ghi trong dữ liệu của engine** (ID của alert trước đó và ID ghi cho người đó trong phút đang chấm). Người chấm **không** phán đoán từ hình rằng hai lần xuất hiện là cùng một người.
  - **Không có ID ghi trong dữ liệu** cho phút đang chấm, hoặc không nối được với alert trước: ghi **"không xác định"**.
  - **Báo cả hai cách tính** cho mọi tỷ lệ FN có phút "không xác định": (1) "không xác định" tính là sót; (2) "không xác định" tính là đã báo. Không chọn một trong hai sau khi thấy số.

## (ii) Measurand phụ: FAR theo episode

- **Định nghĩa episode.** Episode là chuỗi cực đại các alert live của camera 1, cùng kênh, có khoảng cách giữa hai alert liên tiếp ≤ g.
  - Chỉ tính trên các alert còn lại sau quy tắc loại của FINAL mục 4: segment không hợp lệ, phút bơm, thời gian trước NTP.
  - Episode không nối qua một khoảng bị loại.
  - Mỗi episode được tính cho segment và ngày chứa alert đầu tiên của nó.
- **g = 300 s, cố định, không ước lại trên site 2.** Quy tắc G4 (`analysis/g4_episode_gap.py`):
  1. Với mỗi luồng alert của site 1, lấy khoảng cách giữa các alert liên tiếp trong cùng segment.
  2. Fit hỗn hợp hai phân phối mũ bằng hợp lý cực đại (Langton, Collett & Sibly 1995).
  3. Lấy khoảng chia bout (bout criterion interval), là điểm làm số khoảng bị xếp nhầm nhỏ nhất (Slater & Lester 1982; Sibly, Nott & Fletcher 1990).
  4. Lấy giá trị lớn nhất qua bốn luồng: intrusion live 23,8 s; intrusion replay 65,3 s; helmet replay 119,6 s; fall replay 269,0 s.
  5. Làm tròn lên giá trị gần nhất trong lưới {30, 60, 120, 300, 600} s, với điều kiện ≥ 2 × 30 s để các lần nhắc lại do cooldown replay không mở episode mới.
  6. Kết quả: **g = 300 s**.
- **Báo cáo:**
  - tốc độ episode theo kênh (h⁻¹), với khoảng của mục (iii);
  - với intrusion: FAR_ep = tốc độ episode × tỷ lệ false ở mức episode. Tỷ lệ này lấy từ nhãn của FINAL mục 10: mỗi alert trong mẫu mang trọng số 1/m_e, với m_e là số alert của episode chứa nó (`c4_labeling/PLAN_C4.md` §12);
  - lưới g ∈ {30, 60, 120, 300, 600} s là phân tích độ nhạy. g = 30 s trùng cooldown replay, nên chỉ để tham khảo.
- **So sánh live–replay** (A0 slack, FINAL mục 5, sau khi replay):
  - tỷ số episode live/replay ở g = 300 s là kết quả chính, kèm lưới;
  - phép thử cặp số 0 (C1) ở mức episode dùng cùng g. Mức episode là phân tích độ nhạy, xem mục (iii).
- **FAR theo alert vẫn là measurand chính,** đúng như FINAL mục 4. FAR theo episode là measurand phụ.

## (iii) Khoảng theo cụm ngày là chính

- **Áp cho:** mọi tốc độ (theo alert và theo episode, từng kênh) và mọi tỷ số live/replay.
- **Phương pháp:** khoảng tỷ số cụm theo ngày lịch (cluster-robust, hệ số CR1 = G/(G − 1)), tính trên thang log, giá trị tới hạn t_{G−1}.
  - G là số ngày có thời lượng hợp lệ > 0.
  - Khung 12:00–24:00 nằm trọn trong một ngày lịch.
- **Cách ghi:** "danh định 95 %, độ phủ mô phỏng a–b", **không** ghi "95 %" trơn.
  - Mô phỏng trên lưới site 2 (14 ngày × 24 segment, hiệu chỉnh theo site 1, `C2_C3_REPORT.md` C2.3): 0,91–0,94 dưới phụ thuộc ngắn hạn (kịch bản ZC S0, S2); 0,58–0,76 dưới phụ thuộc dài (ARFIMA d = 0,4).
  - Số in vào bài lấy từ lần chạy mô phỏng sau khi đóng corpus, trên đúng layout ngày của site 2.
- **FAR intrusion:** cùng một cách dựng và cùng mức danh định với Prop. 1(c) và chú thích Table I của bài, tức Prop. 1(c) với α = 0,025.
  - **Số chính:** cận trên = U_r × U_f.
    - U_r là đầu trên của khoảng tốc độ cụm ngày hai phía 97,5 %, tức một cận một phía 98,75 %.
    - U_f là cận trên Wilson của tỷ lệ false với z = Φ⁻¹(0,9875), tức một cận một phía 98,75 % (phân tầng, n hiệu dụng Kish).
    - **Danh định chung 97,5 %** theo bất đẳng thức hợp. In kèm **độ phủ chung mô phỏng**: độ phủ mô phỏng của U_r cộng độ phủ chính xác một phía của U_f (infimum trên f ≤ 0,5) trừ 1. Không gọi "95 %".
  - **Chỉ trong supplement:** tích hai cận một phía 97,5 % (Prop. 1(c) với α = 0,05; đầu trên của hai khoảng hai phía 95 %), danh định chung 95 %, kèm độ phủ chung mô phỏng theo cùng cách.
  - Site 1 theo cách này: 17,07 h⁻¹ (số chính, mô phỏng ≥ 0,87) và 11,11 h⁻¹ (supplement, mô phỏng ≥ 0,80).
- **Phép thử cặp số 0 (C1)** cho kênh có số đếm live bằng 0:
  - mức ngày là mức chính, α = 0,025 một phía;
  - mức segment và mức episode là độ nhạy;
  - với kênh có alert live, báo k̂ mức ngày (tỷ lệ ngày dương ở replay cũng dương ở live) cạnh k\*.
- **Khoảng bootstrap i.i.d. theo segment** (cách của bản α) chỉ in trong supplement, để đối chiếu.
- **Kiểm sau khi đóng:** chạy `c2_dependence.py` trên site 2. Nếu tự tương quan ở 24 h hoặc độ dài khối Politis–White cho thấy phụ thuộc kéo dài hơn một ngày, ghi khoảng là cận dưới của độ bất định.

## (iv) Sự cố 12:19 (đã khai)

- **Thời điểm:** 2026-11-29 12:19:26 +07.
- **Nguyên nhân:** script kiểm khởi động `chk_d0.sh`, viết lúc 11:21, trước khi có luật mù kết quả, đã in số alert của camera 1 theo kênh trong khoảng 12:00–12:19, tức 19 phút đầu của corpus.
- **Phạm vi lộ:** số đếm của hai loại sự kiện (intrusion, no_helmet). Không có FAR, không có khung hình.
- **Xử lý:**
  - truy vấn đã được gỡ khỏi `chk_d0.sh`;
  - sự cố đã ghi vào `logs/prereg.log` trên Orin lúc 12:19:42 và vào `07_Resubmit3\BLINDING_DEVIATIONS.md`.
- **Từ đó tới lúc viết addendum,** không có số đếm hay FAR nào khác của site 2 được đọc. Các phép kiểm chỉ đụng tới chỉ số vận hành. Riêng việc tìm ảnh snapshot site 1 trên Orin dùng **đúng tên file** của site 1, không liệt kê thư mục.
- **Báo cáo:** sự cố được nêu trong Response và trong supplement như một lệch đã khai.

## Ký

- Soạn: phiên phân tích, 2026-11-29.
- Duyệt: Dat Lam Quoc, 2026-11-29
- sha256: ghi ở `PREREG_SITE2_ADDENDUM1.sha256` và `logs/prereg.log` trên Orin (không ghi được trong chính file này).
