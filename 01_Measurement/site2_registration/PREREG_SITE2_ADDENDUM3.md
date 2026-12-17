# ĐĂNG KÝ TRƯỚC — SITE 2 · ADDENDUM 3 (BẢN CUỐI — ĐÃ DUYỆT; CÓ HIỆU LỰC TỪ LÚC BĂM)

> **Trạng thái:** bản cuối, soạn 2026-12-13 khoảng 21:00–22:00 +07, sau `CORPUS_CLOSED` (recorder dừng 20:41:44) và trước khi mở bất kỳ kết quả site 2 nào. Bản cuối lần 3: 13-12 khoảng 21:00; lần 2: 06-12 khoảng 11:00; lần 1: 04-12 21:45.
> - Lần 3 thêm: kết quả O1 (§7), ngưỡng §7 trên corpus đã đóng, D8/D9 (§0), manifest corpus vào danh sách đông cứng (§1), sửa câu nhãn AUC trong §7 cho khớp script.
> - Bản cuối (quyết định của tác giả 13-12 21:06) thêm: biên corpus 12:30 theo nhánh thời gian (D9, §1); **D10 và §8**, đo lường thay thế cho gán nhãn tay FINAL §10 (bỏ gán nhãn tay, bỏ Cohen κ ở §2, bỏ gán 64 alert site 1); detector tham chiếu và script `ref_agree_site2.py` vào danh sách đông cứng.
> - Bản nháp đầu viết lúc 19:40 ngày 04-12 theo `PROMPT_AAP_R3_Q1HARDEN_20261204.md` mục C. Tác giả duyệt ba điểm lúc 04-12 tối: (a) viết c6 trước khi băm; (b) thêm quy tắc §5; (c) giữ seed và điều kiện gán lại ≥ 7 ngày. Bản lần 1 đưa ba điểm đó vào và thêm §6 (tỷ lệ xử lý thấp).
> - Quyết định 06-12 của tác giả, đã đưa vào bản này: (1a) viết c7 cho K1–K4 và K6, chạy khô, thêm vào danh sách đông cứng; (1b) c5 trừ phút bơm của mọi khối có `BLOCK START` (DEVIATIONS D7); (1c) guard `CORPUS_ARMED` cho 4 script h26 (DEVIATIONS D4); (2) thêm §7, tách theo mức xử lý; (4) kiểm giả thuyết "mức hoạt động trong cảnh" cho O1 bằng thống kê không dùng detection.
> - Mục tiêu băm ban đầu: trước 10-12, hạn cứng trước `CORPUS_CLOSED`. Hạn này bị lỡ: băm sau khi đóng, trước khi mở kết quả (DEVIATIONS D8, §0).
> - **Tác giả duyệt trước nội dung bản cuối (13-12 21:06) và cho băm ngay.** Tệp này là `PREREG_SITE2_ADDENDUM3.md`; sha256 của nó ở `PREREG_SITE2_ADDENDUM3.sha256`, danh sách đông cứng ở `PREREG_SITE2_ADDENDUM3_FREEZE.sha256`, và một dòng ở `logs/prereg.log` trên Orin.
>
> Addendum này **không sửa** FINAL (`cf978cde…7b07a4`), ADDENDUM1 (`fb97590d…c9200b2`) hay ADDENDUM2 (`6c425b8c…71044205f`); cả ba đã kiểm sha256 lúc 2026-12-04 19:30, đều khớp. Nó chỉ thêm các phần sau: đông cứng mã, bảng tuân thủ, ma trận độ nhạy, quy tắc loại khoảng nạp lại sau restart, ghi nhận tỷ lệ xử lý thấp, tách theo mức xử lý, và (§8, D10) thay người chấm của FINAL §10 bằng detector tham chiếu, giữ nguyên thiết kế rút mẫu. §8 là thay đổi duy nhất đối với một kết quả đã đăng ký của FINAL; nó được khai là lệch D10.

## 0. Thời điểm và cơ sở quyết định
- **D8: băm sau `CORPUS_CLOSED`, trước khi mở bất kỳ kết quả site 2 nào.** Bản nháp soạn 04–06-12, trước khi đóng. Recorder dừng lúc 2026-12-13 20:41:44; biên corpus là 13-12 12:30 (DEVIATIONS D9). Bản cuối soạn sau khi đóng và băm ngay sau khi tác giả duyệt (13-12 21:06).
  - Từ lúc đóng tới lúc băm không ai đọc alert live, kết quả replay niêm phong, kết quả bơm hay nhãn site 2, và c6/c7 không chạy trên site 2.
  - Bằng chứng: `logs/blind_stat_20261213.txt` (sha256 `23c8f7db…45dc`, chỉ `stat`). 712/714 tệp kết quả (140 segment replay niêm phong, 11 dump `ai_events`) có atime cách mtime ≤ 120 s. 2 ngoại lệ là đọc máy: `scp` sao lưu 09-12 21:33, và dump thử trước D0 lúc sự cố D4. Chi tiết ở DEVIATIONS D8.
- Replay site 2 chạy đêm từ 05-12 (DEVIATIONS D3); kết quả niêm phong, chỉ có sha256.
- Không dựa trên số đếm, FAR hay kết quả bơm/replay nào của site 2. Chỉ dựa trên:
  - chỉ số vận hành: giờ hợp lệ, watchdog, `metrics_minute`, `ratio_proc_per_frame` của manifest, ps/top;
  - mã nguồn;
  - dữ liệu site 1.
- **Mọi thứ đã thấy trước khi băm:**
  - **D1:** số alert 19 phút đầu (29-11).
  - **D6:** dòng kết quả pha dương của 7 khối bơm, camera 900 (06-12).
  - **O1:** chỉ số vận hành. Gồm `ratio_proc_per_frame` từng segment, hai mức xử lý (§6, §7), thống kê cảnh và tương quan của chúng với tỷ lệ (§7). Không có detection.
  - **Vận hành khác:** giờ hợp lệ, segment bị loại, khối bơm bắt đầu/hoàn tất (không có kết quả), watchdog, nhiệt, ổ đĩa, số segment replay xong (ops_daily, `c5 --ops-only`), và số tệp/thời gian tạo của kết quả niêm phong (D8).
  - Không điều nào trong addendum này dựa trên D1 hay D6. O1 chỉ quyết định có in biến mô tả hay không (§7), và kết quả là không in.
- **D10 (quyết định 13-12 21:06):** không gán nhãn tay theo FINAL §10. Thay vào đó là đo lường ở §8, quyết định trước khi mở bất kỳ kết quả site 2 nào, chỉ vì khối lượng và thời gian gán tay. Detector tham chiếu, ngưỡng, quy tắc frame và mẫu kiểm 50 đoạn đều cố định ở §8 và trong `ref_agree_site2.py` trước khi rút mẫu.

## 1. Đông cứng mã phân tích
1. **Danh sách đông cứng:** 35 tệp (30 trên laptop, 4 trên Orin, 1 trọng số model). sha256 ở `PREREG_SITE2_ADDENDUM3_FREEZE.sha256`, kiểm lại 13-12: 32 mã không đổi so với 06-12; thêm manifest corpus, `ref_agree_site2.py` và trọng số detector tham chiếu.
   - **Đầu vào corpus (mới 13-12, D9):** `footage/site2/manifest_site2_corpus.csv` (Orin), tức các dòng của manifest tới `H2_20261213_1200` (biên 12:30, D9), sha256 `89a38522…227183`. Mọi lần chạy c5/c6/c7/ref_agree trên site 2 dùng tệp này, không dùng `manifest_site2.csv` (tệp đó còn 17 segment ghi sau biên).
   - **Đồng thuận với detector tham chiếu (§8, D10):** `analysis/ref_agree_site2.py` và trọng số `fasterrcnn_resnet50_fpn_v2_coco-dd69338a.pth` (torchvision, sha256 `dd69338a…06bf`).
   - **Mẫu số, loại, đếm:** `analysis/c5_site2_pipeline.py`. Bản 04-12 có thêm vế `restarts > 0` của FINAL §4.1 (DEVIATIONS D5). Bản 06-12 trừ phút bơm của mọi khối có `BLOCK START` và có chế độ `--ops-only` (D7). Trên Orin: `seg_close.py` (manifest).
   - **C1 site 2, U′⁺, lưới τ, §5, §6 (hàng K5):** `analysis/c6_site2_analysis.py` (xem điểm 2).
   - **Hàng K1–K4, K6 và §7:** `analysis/c7_site2_rates.py` (mới 06-12, xem điểm 2b).
   - **O1, thống kê cảnh (§7):** `analysis/o1_scene_correlate.py` (laptop) và `o1/o1_scene_stats.py` (Orin).
   - **Replay:** `aap_offline_runner_m2.py` (Orin). Chỉ đưa vào danh sách khi phép kiểm harness site 1 (pilot đêm 05-12, DEVIATIONS D3) đã PASS. So live–replay: `b4_a0_slack.py`.
   - **Episode:** `g4_episode_gap.py` (g cố định 300 s).
   - **C1 site 1:** `c1_paired_zero.py`, `c1_make_macros.py`, `c1_sensitivity_fig.py`.
   - **Khoảng, độ phủ:** `c2_coverage_sim.py`, `c2_dependence.py`, `c2_make_macros.py`, `a2p_rebuild.py`, `a2p_coverage_sim.py`, `a2p_make_macros.py`, `c3_design_effect.py`.
   - **P7:** `p7_a2p.py`, `scripts/theory_checks/p7_decision_map.py`, `p1_table1_rebuild.py`, `make_theory_numbers.py`, `_common.py`.
   - **Gán nhãn:** `c4_labeling/draw_sample.py`, `make_report_key.py`, `orin_extract_c4_frames.py`, `label_tool_c4.html`.
   - **Hình, build:** `fig3_onecol.py`, `fig4_a2p.py`, `src/build.py`, `src/mark_changes.py`.
2. **`c6_site2_analysis.py`, đã viết và chạy khô (04-12 tối):**
   - **Đầu vào:**
     - file alert, file `<seg>_tracks.csv` (`first_t_video` của mọi track) và meta (khoá `first_seen`) do harness M2 ghi;
     - bảng segment của c5: hợp lệ theo FINAL §4.1, `ratio_proc_per_frame`;
     - các log `inject.log`, `watchdog.log`, `metrics_minute.csv`. Khoảng bơm lấy bằng chính hàm `c5.injection_blocks()`, không chép lại.
   - **Đầu ra:**
     - n và k* trên U⁺; n′ và k′* trên U′⁺;
     - ở ba mức: ngày, segment, episode (g);
     - các cột của §4 cho hàng K5.
   - **Chạy khô 1, tự kiểm trên dữ liệu giả có cấu trúc site 2** (`--selftest`). Dữ liệu giả có 3 ngày, 6 segment, 1 khối bơm, 1 restart kèm khoảng nạp lại, 1 segment tỷ lệ thấp, 1 kênh không có track. 20/20 giá trị khớp với số tính tay: **PASS**.
   - **Chạy khô 2, site 1 M1** (175 segment, không có file track). U⁺ tái tạo đúng từng số của `c1_paired_zero.json`:
     - helmet: ngày/segment/episode = 5/57/94; lưới g {30…600} = 442/269/168/94/62;
     - fall: 4/17/23; 78/47/31/23/19.
     - U′⁺ của mọi kênh in đúng "không tính (giới hạn)", như ADDENDUM2 (ii) yêu cầu.
   - **Chạy khô 3, dữ liệu pilot site 1 đêm 05-12** (`runs/m2_harness_test`, 2 segment, 469 alert, 1 026 track): **PASS**, chạy lúc 05-12 khoảng 02:00.
     - Mọi alert nối được với file track: 0 alert không phân loại; 0 alert có `first_t_video` muộn hơn `t_alert`.
     - Bộ lọc τ hoạt động ở mức alert. Số alert của track mang sang (`first_t_video` ≤ τ): 0/5/5/5 ở segment 1600 và 0/25/28/31 ở segment 2107, ứng với τ = 0/10/30/60.
     - Ở mức đơn vị, n′ = n ở mọi τ: mỗi segment và mỗi episode của hai segment bận rộn này đều còn alert của track mới. Ví dụ intrusion: n = n′ = ngày 1 / segment 2 / episode 2.
     - Ghi chú: với τ = 0, track thấy ở frame đầu (`first_t_video` = 0,135 s) vẫn tính là mới, vì quy tắc là "> τ". Đây là đúng nghĩa ADDENDUM2 (ii); τ = 0 chỉ là cột độ nhạy.
   - **Phạm vi:** c6 chỉ tính C1 (hàng K5). Các hàng còn lại do c7 tính (điểm 2b).
2b. **`c7_site2_rates.py`, đã viết và chạy khô (06-12).** Mọi khoảng và ước lượng gọi hàm đã đông cứng, không viết lại:
   - dayCR-t-log: `a2p_rebuild.daycr_log()`; ở 95 % nó chính là `c2_dependence.day_cr()`, và c7 kiểm điều này bit theo bit ở mỗi ô;
   - A2 (bootstrap i.i.d. theo segment): `c2_dependence.idx_iid/ratio_from_idx/pct`, B = 10 000, seed **20261208**;
   - Wilson: `_common.wilson`; độ phủ chính xác một phía của Wilson: `a2p_rebuild.wilson_upper_coverage`;
   - loại: `c5.injection_blocks()`, `c6.reload_intervals()`; replay: `c6.find_segments/read_alerts`; episode: `c6.episodes`;
   - ước lượng phân tầng tỷ lệ false: chép đúng công thức `stratProp`/`stratEpisode` của `label_tool_c4.html` (Cochran có FPC, n hiệu dụng Kish).
   - **Định nghĩa từng hàng:**
     - **K1:** FAR intrusion = R × f.
       - f = FP / (TP + FP + DUP) theo FINAL §10. UNSURE ra khỏi mẫu số, kèm hai cận (UNSURE đều false / đều true); SKIP bỏ.
       - Cận chính U_r × U_f theo ADD1 (iii); bản 95 % chỉ ở Supp.
       - Độ phủ chung mô phỏng = độ phủ mô phỏng của U_r (từ lần mô phỏng trên layout ngày site 2, sau khi đóng) + độ phủ chính xác một phía của U_f (inf trên f ≤ 0,5) − 1.
       - FAR_ep = tốc độ episode (g) × tỷ lệ false trọng số 1/m_e.
     - **K2:** tốc độ alert live từng kênh (camera 1, `ai_events`; ánh xạ `intrusion`, `no_helmet`, `fall_detected`, `smoke`/`fire`/`smoke_fire` → bốn kênh live của FINAL §1).
     - **K3:** tốc độ episode live theo ADD1 (ii): episode không bắc qua thời gian bị loại, và thuộc về segment/ngày của alert đầu.
     - **K4:** trên các segment hợp lệ đã replay, cùng giờ, bỏ alert trong phút bơm ở cả hai phía. Gồm: tỷ số theo alert (helmet chỉ mô tả); tỷ số theo episode trong segment ở cả hai phía (như `b4_a0_slack.py`); k̂ mức ngày. Cờ: khoảng có chứa 1 hay không.
     - **K6:** tỷ lệ phút không alert bị chấm "sót", phân tầng theo số phút, Wilson với n hiệu dụng Kish. Báo cả hai cách: "không xác định" tính là sót, và tính là đã báo.
   - **Rút cửa sổ FN (FINAL §10)** cũng nằm trong c7 (`--draw-fn`), chạy một lần sau khi đóng rồi niêm phong bằng sha256.
     - Tầng = ngày d × khối 3 h. Ứng viên = các phút nguyên nằm trọn trong phơi nhiễm giữ lại, không có alert intrusion live.
     - Rút 5 cửa sổ: `random.Random(20261129 + 100·d + khối + 1).sample` trên danh sách ứng viên đã sắp xếp.
   - **Chạy khô 1, tự kiểm** (`--selftest`): 3 ngày, 6 segment, 1 khối bơm, 1 restart (§5), 2 segment tỷ lệ thấp, 2 tầng nhãn, 2 tầng FN, rút FN. **37/37** giá trị khớp số tính tay: **PASS**. Một kỳ vọng ban đầu bị tính tay sai (giờ của 4 segment thay vì 5); đã sửa kỳ vọng, mã không đổi.
   - **Chạy khô 2, site 1** (`--segments-csv a2p_site1_segments.csv --fp-fixed 0 100`): **PASS**. Tái tạo `a2p_rebuild.json`:
     - tốc độ deployed 134,0716 h⁻¹; khoảng 95 % [59,8389; 300,3931] và 97,5 % [50,3820; 356,7784];
     - khoảng Table I (A2′) của intrusion/helmet/fall replay;
     - FAR chính **17,0667 h⁻¹** và bản Supp **11,1126 h⁻¹**;
     - U_f 0,04784 / 0,03699 và độ phủ chính xác Wilson 0,98422 khớp tuyệt đối.
     - Sai khác tương đối lớn nhất 1,6·10⁻⁷, vì cột giờ trong CSV làm tròn 6 số lẻ.
   - **Không chạy trên site 2.** Mọi đầu vào site 2 của c7 (alert live, replay, nhãn) đều là kết quả, nên c7 chỉ chạy sau khi đóng corpus. Ngoại lệ là quy tắc §7: nó chỉ dùng tỷ lệ xử lý, một chỉ số vận hành (§7).
3. **Luật:** sau khi băm, không sửa tệp nào trong danh sách cho tới khi mở kết quả. Sửa sau khi mở kết quả, kể cả sửa lỗi, là **phân tích ngoài đăng ký**: ghi sha trước và sau, lý do, và in cả hai kết quả nếu chúng khác nhau.

## 2. Độ tin cậy gán nhãn (intrusion, site 2): BỎ (D10)
- Không có gán nhãn tay theo FINAL §10, nên không có gán lại 10 %, không có Cohen κ và không có người gán thứ hai. Các seed 20261204–20261207 không dùng.
- Thay vào đó, độ tin cậy của người chấm máy được đo bằng đồng thuận người–máy trên 50 đoạn (§8, H) và bằng kiểm chứng trên tập công khai (§8, V).

## 3. Bảng tuân thủ đăng ký (cột vị trí điền khi viết bài)
| # | Kết quả đã đăng ký | Nguồn | Vị trí dự kiến |
|---|---|---|---|
| 1 | FAR theo alert từng kênh (camera 1, mẫu số §4.4), measurand chính | FINAL §4 | Bài, bảng kết quả site 2 |
| 2 | Số giờ hợp lệ, segment bị loại kèm lý do (FINAL §4.1 và §5 của addendum này), phút bơm bị trừ | FINAL §4, §8; ADD3 §5 | Bài (một câu) + Supp |
| 3 | SM1 site 2: số lần, tổng thời lượng, độ trễ phát hiện của `/health` | FINAL §4b | Supp (bảng khai trước – quan sát) |
| 4 | Tỷ lệ lượt xử lý/frame theo segment (trung vị, p5, p95) cạnh FAR; ghi rõ hai mức của §6 | FINAL §5; ADD3 §6 | Bài + Supp |
| 5 | Bơm fall: số khối chạy/PASS, độ trễ alert đầu, pha âm; số ngày có bơm thực tế | FINAL §6, D2 | Bài (một câu) + Supp |
| 6 | Lần ngắt thật đầu tiên trong cửa sổ, dùng làm phép kiểm watchdog v2 sau sự kiện. Ngày 03-12, ngoài khung: stack bị `docker stop` lúc 10:28:23 (D4); watchdog ghi STALL lúc 10:29:12 và restart lúc 10:32:11; rx (5 s) thấy −1 từ 10:28:27 | FINAL §7, D4 | Supp |
| 7 | Mode nguồn 15W suốt cửa sổ | FINAL §9 | Supp |
| 8 | Thay bằng §8 (D10): A_alert, A_window phân tầng + Wilson; H (đồng thuận người–máy, 50 đoạn) + Wilson; V (kiểm chứng COCO) | FINAL §10, ADD1 (i), ADD3 §8 | Bài + Supp |
| 9 | Tốc độ episode từng kênh (g = 300 s) + lưới g; FAR_ep intrusion | ADD1 (ii) | Bài (chính) + Supp (lưới) |
| 10 | Tỷ số episode live/replay ở g = 300 s + lưới | ADD1 (ii) | Bài + Supp |
| 11 | Khoảng cụm ngày cho mọi tốc độ và tỷ số, ghi "danh định 95 %, độ phủ mô phỏng a–b" | ADD1 (iii) | Bài |
| 12 | FAR intrusion: **không nhận diện được nếu thiếu nhãn người** (D10). Báo tốc độ alert và episode intrusion (hàng 1, 9) | ADD1 (iii), ADD3 §8 | Bài (một câu) |
| 13 | C1 mức ngày (α = 0,025); mức segment và episode là độ nhạy; k̂ cạnh k* | ADD1 (iii) | Bài + Supp |
| 14 | Bootstrap i.i.d. theo segment để đối chiếu; kiểm `c2_dependence.py` | ADD1 (iii) | Supp |
| 15 | Sự cố 12:19 (D1) | ADD1 (iv) | Response + Supp |
| 16 | n, k* trên U⁺ và n′, k′* trên U′⁺, ba mức; τ = 30 s là chính, lưới τ ở Supp | ADD2 (ii) | Bài + Supp |
| 17 | Helmet: tỷ số live/replay ở mức episode và ngày; tỷ số theo alert chỉ để mô tả, kèm câu cảnh báo | ADD2 (iii) | Bài + Supp |
| 18 | Bỏ (D10): không có κ. Độ tin cậy của người chấm máy = H và V của §8 | ADD3 §2, §8 | Supp |
| 19 | Ma trận độ nhạy | ADD3 §4 | Supp |
| 20 | Mọi lệch D1–D10 (+ lệch mới nếu có) và ghi chú vận hành O1 | DEVIATIONS | Response + Supp S9 |
| 21 | Số segment, giờ và khoảng thời gian bị loại theo §5 (kể cả "0 khoảng") | ADD3 §5 | Supp |
| 22 | Hai mức xử lý (§6): số segment và số giờ dưới 0,60; nguyên nhân "chưa giải thích" hoặc kết quả kiểm sau | ADD3 §6 | Bài (một câu) + Supp |
| 23 | Tách theo mức xử lý (§7): ngưỡng theo quy tắc, D của Ashman; tốc độ alert, tỷ số live/replay, k̂ của từng mức cạnh kết quả gộp | ADD3 §7 | Supp (bảng) + Bài (một câu nếu hai mức khác kết luận) |
| 24 | O1: tương quan của bitrate và năng lượng sai khác frame với tỷ lệ xử lý; nếu "rõ" thì thêm hai chỉ số này làm biến mô tả trong §7 | ADD3 §7, DEVIATIONS O1 | Supp |
| 25 | Khối bơm: số khối bắt đầu / hoàn tất; khối bị kill và cận trên giờ kill (D7) | FINAL §4.2, D7 | Supp |

Kết quả nào không báo thì phải ghi lý do ở cột vị trí, ví dụ "kênh smoke_fire: 0 alert, giới hạn đã đo theo FINAL §6".

## 4. Ma trận độ nhạy (định nghĩa bây giờ, điền sau khi mở kết quả)
- **Hàng: các kết luận chính.**
  - K1: FAR intrusion: không nhận diện được (D10); hàng giữ để in "không nhận diện".
  - K2: tốc độ alert từng kênh.
  - K3: tốc độ episode từng kênh.
  - K4: tỷ số live/replay (helmet ở mức episode/ngày).
  - K5: C1, k′* trên U′⁺, mức ngày.
  - K6: thay bằng A_window của §8 (tỷ lệ cửa sổ không alert mà detector tham chiếu thấy người). Cột: chỉ đặc tả chính.
  - K7 (mới, §8): A_alert. Cột: chỉ đặc tả chính.
- **Đặc tả chính:**
  - τ = 30 s, g = 300 s, mức ngày;
  - khoảng A2′ (cụm ngày, CR1, t, log);
  - bỏ phút bơm;
  - loại theo FINAL §4.1 **và** §5;
  - giữ mọi segment hợp lệ, kể cả segment tỷ lệ thấp.
- **Cột: mỗi lần chỉ đổi một yếu tố so với đặc tả chính.**
  - τ ∈ {0, 10, **30**, 60} s (chỉ K5);
  - g ∈ {30, 60, 120, **300**, 600} s (K3; K4 và K5 ở mức episode);
  - mức ∈ {**ngày**, segment, episode} (K4, K5);
  - **A2′** đối với A2 (bootstrap i.i.d. theo segment) (khoảng của K1–K4);
  - phút bơm: **bỏ** / giữ (K1–K5);
  - quy tắc loại: **FINAL §4.1 + §5** / chỉ FINAL §4.1 (K1–K5);
  - segment tỷ lệ thấp (§6): **giữ** / bỏ (K1–K5);
  - mức xử lý (§7): **gộp** / mức thấp / mức cao (K2, K4 và k̂; chỉ in khi quy tắc §7 cho hai mức).
- **Mã:** hàng K1–K4 và K6 do `c7_site2_rates.py` tính, hàng K5 do `c6_site2_analysis.py`. Cột A2 không áp cho K5 và K6; cột bơm, §5 và tỷ lệ thấp không áp cho K6 (cửa sổ FN rút từ phơi nhiễm của đặc tả chính).
- **Ô:** ước lượng điểm và khoảng (hoặc n, k*), cộng cờ "kết luận giữ". Cờ dùng đúng quy tắc quyết định đã đăng ký của hàng:
  - K5: bác bỏ / không bác bỏ ở α = 0,025;
  - K4: khoảng có chứa 1 hay không;
  - K1–K3, K6: không có ngưỡng đăng ký, nên chỉ in thay đổi tương đối so với đặc tả chính, không gắn cờ.
- Cột không có dữ liệu (ví dụ không có restart nào trong khung) vẫn được in, ghi "không áp dụng (0 khoảng)".

## 5. Loại khoảng nạp lại sau restart (đã duyệt)
- **Lý do:** kẽ hở ghi ở `SITE2_OPS_CHECK_WD_20261204.md` §1.
  - Sau một restart, rx có thể trở lại trước khi suy luận chạy lại (03-12: khoảng 10 s).
  - Nếu restart rơi sát ranh giới :00/:30, khoảng "có rx nhưng chưa suy luận" nằm ở segment sau. Segment đó không có dòng RESTART và không có rx < 8 KB/s, nên FINAL §4.1 không loại nó.
- **Quy tắc.** Với mỗi dòng `RESTART aicamera` trong `watchdog.log` (cùng mẫu dòng như FINAL §4.1):
  - khoảng nạp lại = [thời điểm dòng RESTART, `ts` của dòng `metrics_minute` đầu tiên sau đó có `d_frame_count` > 0];
  - `ts` là cuối cửa sổ đo của dòng đó, nên khoảng đóng muộn, tức về phía thận trọng;
  - nếu không có dòng nào như vậy, khoảng để mở tới hết corpus;
  - mọi segment chạm khoảng nạp lại (khe 30 phút [t0, t0 + 1 800 s]) bị loại thêm vào FINAL §4.1, và giờ bị loại được bù theo FINAL §4.3.
- **Cài đặt:** trong `c6` (`reload_intervals()`), không cài vào `seg_close.py` đang chạy.
  - Manifest trên Orin vẫn theo FINAL §4.1.
  - Mẫu số cuối = FINAL §4.1 + §5; c6 in danh sách segment bị loại thêm.
- **Bằng chứng tới 04-12 21:30:** khung đo chưa có restart nào. Nên quy tắc này hiện không đổi mẫu số; nó chỉ có tác dụng nếu có restart trong khung từ giờ tới lúc đóng.

## 6. Tỷ lệ xử lý thấp từng đoạn từ 03-12, đã thấy trong chỉ số vận hành trước khi băm
- **Đã thấy gì, lúc nào:** thấy và ghi trước khi băm, chỉ từ chỉ số vận hành (DEVIATIONS O1; `SITE2_OPS_CHECK_FPS_20261204.md`). Cập nhật 06-12: hiện tượng còn tiếp diễn. Trên 166 segment hợp lệ tới hết 05-12, trung vị 0,759, p5 0,504, p95 0,791, và có **36** segment dưới 0,60 (03-12: 9; 04-12: 15; 05-12: 12).
  - Tốc độ xử lý live có hai mức: khoảng 11 lượt/s và khoảng 7,5 lượt/s. Bước chuyển diễn ra trong khoảng 1 phút: 03-12 18:39 tụt; 04-12 hồi dần, xong khoảng 12:02; 04-12 14:19 tụt lại.
  - Tỷ lệ lượt xử lý/frame theo segment (137 segment hợp lệ, D0 → 04-12 20:30): trung vị 0,766, p5 0,504, p95 0,794. Có **22** segment dưới 0,60: 03-12 từ 18:30 tới 22:30, và 04-12 từ 14:30 tới 20:30. Phân phối có hai đỉnh: 0,48–0,54 và 0,66–0,82.
- **Trên corpus đã đóng (13-12, chỉ số vận hành, 336 segment hợp lệ):** 82 segment dưới 0,60.
- **Kết quả kiểm nguyên nhân (quyết định 04-12, mục 1):** **không tìm thấy nguyên nhân ngoài AAP**, nên ghi là **chưa giải thích**.
  - Không có tiến trình, cron, timer, đăng nhập hay sudo nào trùng bước chuyển; không có tiến trình nào của #26/#30/#31/#22.
  - 15W, xung CPU/GPU, nhiệt, RAM bình thường. Camera vẫn khoảng 15 fps, bitrate không đổi ở bước chuyển.
  - Nút cổ chai là CPU trong ai_engine (khoảng 480 %, 5 luồng worker mỗi luồng khoảng 85 %).
  - Khả năng do nội dung cảnh (cổng thích ứng) chưa kiểm, vì kiểm cần đọc detection.
- **Quy tắc:**
  - không loại segment nào vì tỷ lệ thấp, và κ′ không đổi;
  - segment có `ratio_proc_per_frame` < **0,60** được đánh dấu "thấp". Ngưỡng 0,60 nằm ở khe giữa hai đỉnh và được chọn chỉ từ chỉ số vận hành;
  - ma trận §4 có cột "bỏ segment thấp";
  - FINAL §5 vẫn áp dụng (báo phân phối tỷ lệ cạnh FAR); bài ghi rõ giá trị khai trước 0,76–0,78 chỉ đúng cho đỉnh trên;
  - nếu sau này tìm ra nguyên nhân bằng chỉ số vận hành, kết quả được ghi vào DEVIATIONS kèm thời điểm. Định nghĩa "thấp" không đổi.

## 7. Tách theo mức xử lý của segment (quyết định 06-12, mục 2)
- **Mục đích:** O1 cho thấy segment rơi vào hai mức xử lý. Tỷ số live/replay và k̂ có thể khác giữa hai mức: live xử lý ít frame hơn thì có thể bỏ sót nhiều hơn. Vì vậy chúng được báo theo từng mức, cạnh kết quả gộp. Kết quả gộp vẫn là kết quả chính.
- **Quy tắc phân mức** (chỉ dựa trên chỉ số vận hành; không dùng alert, detection hay replay):
  - biến = `ratio_proc_per_frame` của segment, tức tốc độ xử lý của segment chia cho số frame camera giao (FINAL §5);
  - tập = các segment của đặc tả chính (hợp lệ theo FINAL §4.1 và §5) trên corpus đã đóng;
  - ngưỡng = **ngưỡng Otsu**: điểm cắt làm phương sai giữa hai lớp lớn nhất, xét các điểm giữa của hai giá trị kế nhau;
  - hai mức chỉ được công nhận khi **D của Ashman ≥ 2** và lớp nhỏ có **≥ 5 %** số segment. Nếu không, in "một mức" và không tách;
  - cài trong `c7.otsu_levels()`.
- **Tham khảo (chỉ số vận hành, 166 segment tới hết 05-12, chạy 06-12):** ngưỡng Otsu 0,6455; D = 6,84; lớp thấp 40 segment (24,1 %), trung bình 0,530, so với lớp cao 0,760.
- **Ngưỡng cuối trên corpus đã đóng** (13-12, `c7.otsu_levels()` trên 336 segment hợp lệ của `manifest_site2_corpus.csv` biên 12:30; không có restart trong khung, nên §5 không loại thêm):
  - ngưỡng Otsu **0,64365**; D của Ashman **5,40**; lớp thấp **98** segment (29,2 %), trung bình 0,539, so với lớp cao 238 segment, trung bình 0,747 (biên 1230 cho cùng ngưỡng);
  - **hai mức được công nhận**, nên §7 được báo.
  - Nhãn §6 (ngưỡng cố định 0,60, cột độ nhạy "bỏ segment thấp") và nhãn §7 (ngưỡng Otsu) khác nhau ở **16** segment chuyển tiếp. Hai nhãn phục vụ hai mục đích, và cả hai được giữ như định nghĩa.
- **Báo cáo** (mỗi mức, cạnh kết quả gộp):
  - K2: tốc độ alert từng kênh;
  - K4: tỷ số live/replay theo alert và theo episode (g = 300 s), kèm khoảng dayCR-t-log;
  - k̂ mức ngày (ngày của một mức = các segment của mức đó trong ngày);
  - số segment, số ngày.
  - Mức nào có ít hơn 2 ngày có alert replay thì in số, không in khoảng.
- **Biến mô tả O1** (quyết định 06-12, mục 4): bitrate trung bình và năng lượng sai khác giữa các frame liền nhau (lấy mẫu 1 frame/s), tính trên Orin bằng `o1_scene_stats.py`, không dùng detection.
  - Tiêu chí "tương quan rõ" cố định trước khi đọc số, trong `o1_scene_correlate.py`: |ρ Spearman với tỷ lệ| ≥ 0,5 và p hoán vị < 0,01, **hoặc** AUC với nhãn thấp của §6 (tỷ lệ < 0,60) ≥ 0,80 hoặc ≤ 0,20. Bản lần 2 viết "nhãn hai mức"; script cố định 06-12 dùng nhãn < 0,60, và script là chuẩn. Với nhãn Otsu, kết luận cũng không đổi (DEVIATIONS O1).
  - Nếu một trong hai chỉ số chính đạt tiêu chí, trung vị của nó theo mức được in trong §7 như biến mô tả (`c7 --o1`). Nó không phải biến hiệu chỉnh và không đổi ước lượng nào.
  - **Kết quả (13-12, n = 334 segment hợp lệ có thống kê, 81 thấp): không có tương quan rõ.**
    - bitrate: ρ = −0,321, AUC = 0,767; e_mse: ρ = −0,433, AUC = 0,667 (p hoán vị 0,0001 cả hai).
    - Trong 18–24 h, ρ chỉ còn −0,07 … −0,15; mọi biến đều tương quan với giờ trong ngày.
    - **Vì vậy §7 không in biến mô tả O1.** Nguyên nhân hai mức vẫn là "chưa giải thích" (§6). Bảng đủ ở DEVIATIONS O1 và `07_Resubmit3/o1_correlate_20261213.json`.

## 8. Intrusion: đồng thuận với detector tham chiếu, thay gán nhãn tay FINAL §10 (D10, quyết định 13-12 21:06)
- **Lý do:** gán tay toàn bộ mẫu FINAL §10 (≤ 10 alert + 5 cửa sổ mỗi tầng, 57 tầng) không làm được trong thời hạn nộp lại. Quyết định đưa ra trước khi mở bất kỳ kết quả site 2 nào và không dựa trên số nào của site 2.
- **Giữ nguyên thiết kế rút mẫu FINAL §10:** tầng = ngày d × khối 3 h; mẫu alert = mọi alert intrusion nếu ≤ 10, ngược lại rút 10 bằng `random.Random(20261129 + 100·d + khối)`; mẫu cửa sổ = 5 phút không alert mỗi tầng bằng `c7 --draw-fn` (seed + 1). Alert và phút đều lấy trong phơi nhiễm giữ lại của đặc tả chính (biên 12:30, trừ phút bơm). Danh sách được băm ngay sau khi rút và trước khi cắt hay xem bất kỳ đoạn nào.
- **Chỉ đổi người chấm.** Detector tham chiếu độc lập với pipeline AAP (AAP dùng engine YOLO26 trên Orin):
  - torchvision 0.29 `fasterrcnn_resnet50_fpn_v2`, trọng số COCO_V1 (`fasterrcnn_resnet50_fpn_v2_coco-dd69338a.pth`, sha256 `dd69338a24b8d7381807e247652bdc356325bcbaf1cd3e092e00e0a1a58706bf`, kiểm khi nạp);
  - `min_size` 480, `max_size` 864; CPU laptop, một worker; dừng nếu RAM trống < 6 GB quá 30 phút;
  - frame dương = có hộp `person` (nhãn COCO 1) với điểm ≥ **0,70**; mục "có người" = ≥ **2** frame dương;
  - đoạn alert: frame tại t − 2, −1, 0, +1, +2 s (t = giờ alert live); clip [t − 2, t + 2] s;
  - cửa sổ không alert: 12 frame tại m + 2,5, m + 7,5, …, m + 57,5 s; clip [m, m + 60) s;
  - giờ được kẹp vào trong segment; mục không giải mã được frame nào là "unreadable" và ra khỏi ước lượng.
- **Đo lường thay thế** (`ref_agree_site2.py score`):
  - **A_alert** = tỷ lệ phân tầng (trọng số N_h, Cochran có FPC, n hiệu dụng Kish; `c7.strat_prop`) của alert intrusion mẫu mà detector tham chiếu chấm "có người". Wilson 95 %. Diễn giải: tỷ lệ alert được một detector độc lập xác nhận có người, **không** phải 1 − tỷ lệ FP.
  - **A_window** = như trên cho cửa sổ không alert (trọng số số phút). Diễn giải: tỷ lệ phút không alert mà detector độc lập thấy người, **không** phải tỷ lệ sót.
  - **FAR intrusion: không nhận diện được nếu thiếu nhãn người.** Bài báo cáo tốc độ alert và episode intrusion (K2, K3) cùng A_alert, và ghi rõ câu này. Không tính U_r × U_f.
- **Kiểm của tác giả, H:** 50 đoạn rút ngẫu nhiên phân tầng từ các mục đã chấm. Tầng = {alert, cửa sổ} × {có người, không} theo nhãn tham chiếu. Phân bổ tỷ lệ với cỡ tầng, mỗi tầng không rỗng ít nhất min(5, cỡ), phần dư lớn nhất bù cho đủ 50. Trong tầng k (thứ tự sắp xếp) rút bằng `random.Random(20261213 + k)`; thứ tự hiển thị xáo bằng `random.Random(20261214)`.
  - Tác giả chỉ thấy clip, không thấy loại mục, nhãn tham chiếu, điểm hay giờ alert. Mỗi clip gán "có người" / "không" / "không chắc"; công cụ HTML offline xuất CSV.
  - Báo: tỷ lệ đồng thuận người–máy trên các nhãn có/không, Wilson 95 %, gộp và theo loại; "không chắc" báo riêng và làm cận dưới (tính là không đồng thuận).
  - Danh sách 50 đoạn và khoá được băm trước khi tác giả xem đoạn đầu tiên.
- **Kiểm chứng trên tập công khai, V:** COCO val2017, `random.Random(20261215).sample` 1 000 ảnh. Sự thật "có người" = có chú thích person không crowd với diện tích ≥ 1 024 px²; "không" = không có chú thích person nào; ảnh chỉ có người nhỏ hay crowd bị loại. Quy tắc ảnh = quy tắc frame. Báo độ nhạy và độ đặc hiệu kèm Wilson 95 %. V chỉ để mô tả; ngưỡng không được chỉnh theo V.
- **Ngoài đăng ký:** mọi thay đổi detector, ngưỡng hay quy tắc frame sau khi băm.
- **Ma trận §4:** K1 in "không nhận diện"; K6 thay bằng A_window; thêm K7 = A_alert; K6 và K7 chỉ có cột đặc tả chính.
- **Bỏ:** gán lại 10 % và Cohen κ (§2); gán tay 64 alert site 1 (kế hoạch C4 cũ). Số site 1 đã công bố giữ nguyên.

## Việc trước khi băm
1. ~~Chạy khô 3 của c6 trên dữ liệu pilot site 1~~: xong, PASS (05-12 khoảng 02:00).
2. ~~Script nối K1–K4, K6~~: xong. `c7_site2_rates.py` đã viết, tự kiểm 37/37, chạy khô site 1 PASS (điểm 2b).
3. ~~Quy tắc khối bơm bị huỷ~~: xong. c5 trừ mọi khối có `BLOCK START` (D7). Chạy lại từ D0 không đổi số nào.
4. ~~Kết quả O1~~: xong 13-12 (§7, DEVIATIONS O1); danh sách đông cứng đã kiểm lại và thêm manifest corpus (§1).
5. ~~Công cụ gán nhãn cửa sổ FN~~: không cần (D10). Công cụ kiểm 50 đoạn của §8 dựng sau khi băm và được băm trước khi tác giả xem đoạn đầu tiên.
6. ~~Script §8~~: `ref_agree_site2.py` đã viết; tự kiểm trên dữ liệu giả 13-12 PASS (rút mẫu đúng seed FINAL §10, cắt clip, detect 5/12 frame, phân bổ 50 đoạn, tính H; kiểm COCO 5 ảnh).

## Ký
- Soạn: phiên Claude Code, 2026-12-04: nháp 19:18–19:40, bản cuối 21:45; bản cuối lần 2: 2026-12-06 (quyết định 06-12); bản cuối lần 3: 2026-12-13 sau `CORPUS_CLOSED` (D8, D9, O1); bản cuối: 2026-12-13 tối (quyết định 13-12 21:06: biên 12:30, D10, §8).
- Duyệt nội dung (ba điểm): Dat Lam Quoc, 2026-12-04 tối. Duyệt nội dung lần 2 (quyết định 06-12, mục 1–5): Dat Lam Quoc, 2026-12-06.
- Duyệt bản cuối để băm: **Dat Lam Quoc, 2026-12-13** (duyệt trước nội dung, quyết định 13-12 21:06).
- sha256: ghi ở `PREREG_SITE2_ADDENDUM3.sha256` và `logs/prereg.log` trên Orin.
