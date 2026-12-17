# ĐĂNG KÝ TRƯỚC — ĐỢT ĐO SITE 2 (nhà mới) · BẢN CUỐI

> **Có hiệu lực.** Bản này được duyệt bằng tin nhắn của tác giả ngày 29-11-2026 (khoảng 11:10 +07). D0 = **2026-11-29 12:00 +07**.
> sha256 của file này ghi trong `PREREG_SITE2_FINAL.sha256`; mốc thời gian băm cũng được ghi trên Orin (`aap_site2_ops/logs/prereg.log`) **trước 12:00**.
> Lấy từ `PREREG_SITE2_DRAFT.md` (29-11), có các thay đổi theo quyết định 29-11 (mục 13). Đến lúc ký chưa ai xem số đếm FAR nào của site 2.

## 1. Cấu hình κ′ (đóng băng trong suốt cửa sổ)

| Thành phần | Giá trị |
|---|---|
| Image ai_engine | `ghcr.io/lamquocdat01/aap-ai-engine@sha256:2f41e5038c4377f7a5e340ff2161835e8a29935fd9291d38c3868f580d86c9c6` (cùng site 1) |
| Code stack | `/home/dat/aap`, git `33ebefb` |
| Camera | Tapo C200C HW 5.0, FW 1.5.7, IP 192.168.1.76 |
| Đường vào camera | RTSPS TLS 1.3, cổng 9554, `stream2` (H.264 1280×720, 15 fps danh định, đo được 14,76 fps), đọc thẳng, không qua relay |
| Kênh live | intrusion, helmet, smoke_fire, fall (`cameras.ai_modules`); `module_config = {}` |
| Ngưỡng live (θ0, trùng replay site 1 `v2_frozen`) | intrusion conf 0,25 · helmet no-helmet 0,30 · fall `confidence > 0,45` (confirm 4 frame, cooldown 30 s) · smoke/fire 0,5. Bảng `ai_module_global_configs` (0,6/0,7/0,75) **không có hiệu lực** ở live, xem `CONFIG_CHANGE_SITE2_20261128.md` mục 4 |
| Cổng thích nghi | bật (auto, calib 60) |
| Mode nguồn | `nvpmodel` ID 0 = **15W** (đọc 29-11). Site 1 suy ra cũng là 15W (mục 9). Không đổi trong cửa sổ |
| Hash cấu hình | 17 bảng = `config_hash_site2.txt` (`cameras` = `1964e48a…`); riêng `auth_refresh_tokens` được lệch (phiên đăng nhập) |

Mọi thay đổi κ′ trong cửa sổ (image, ngưỡng, kênh, camera, firmware, mode nguồn, góc camera) đều làm segment từ lúc đổi trở đi **ra khỏi corpus**. Mỗi lần như vậy phải ghi một dòng vào `00_Plan\CONFIG_CHANGE_SITE2_*.md`.

## 2. Cửa sổ và khung ghi

- **Cửa sổ:** 14 ngày, **D0 = 2026-11-29 12:00 +07** (ô `H2_20261129_1200` là ô đầu tiên), kết thúc D0 + 14 ngày, tức lúc đóng khung ghi ngày 2026-12-12 24:00. Có thể bù tối đa 3 ngày (mục 4.3), tới 2026-12-15 24:00.
- **Khung ghi cố định 12 h/ngày.** Đây là 24 segment 30 phút canh theo đồng hồ (`-segment_atclocktime 1`). Hai phương án đã cân nhắc:

| | Phương án A — ban ngày | Phương án B — chiều-tối **(đã chọn)** |
|---|---|---|
| Giờ | **07:00–19:00** | **12:00–24:00** |
| Ánh sáng | gần như toàn ánh sáng ngày (chuyển IR quanh 18:00–18:30) | khoảng 6 h ngày + 6 h đèn/IR, có chuyển chế độ ngày ↔ đêm |
| Có người ở nhà | thấp hơn vào giờ hành chính | cao hơn buổi tối (nhiều intrusion, nhiều cảnh nấu nướng) |
| Ưu | điều kiện đồng nhất; ít gán nhãn intrusion hơn | phủ chuyển IR và giờ có người, gần với tình huống khó của FAR |
| Nhược | không có ảnh IR, nên không so được với phần đêm của site 1 | khối lượng gán nhãn intrusion lớn hơn |

- **Đã chọn: phương án B, 12:00–24:00** (anh Đạt, 29-11). Mỗi ngày gồm 24 segment, từ `H2_<d>_1200` đến `H2_<d>_2330`; segment cuối đóng lúc 00:00.
- **Recorder chỉ chạy trong khung:**
  - cron chạy `rec2.sh start` lúc **11:59:50**, để `H2_<d>_1200` là một ô trọn 30 phút;
  - cron chạy `rec2.sh stop` lúc **23:59:57**, để `H2_<d>_2330` đóng với thời lượng ≥ 1 795 s;
  - lệnh stop gửi SIGINT cho ffmpeg, nên segment đóng sạch.
- Segment có tên ngoài khung (ví dụ mẩu `_1159` dài khoảng 10 s) **không thuộc corpus**.
- `rec2.sh start` từ chối chạy nếu chưa có cờ `state/CORPUS_ARMED` (tạo khi ký) hoặc NTP chưa đồng bộ.
- ai_engine chạy 24/24, nhưng alert ngoài khung **không** thuộc corpus.

## 3. Ghi hình, manifest, backup

- Ghi theo đúng cách site 1 (`record_watcher.sh`): `stream2`, `-c:v copy`, **`-an`**. Site 1 không có track audio: script site 1 dùng `-an`, và ffprobe cả 175 segment đọc được của site 1 đều chỉ có 1 luồng video. Segment thử của site 2 cũng chỉ có video. Lý do: riêng tư, vì đây là nhà có người, và audio không có giá trị đo.
- Segment 30 phút đặt tên `H2_YYYYMMDD_HHMM.mp4` (giờ +07). Script `seg_close.py` (cron 5 phút) ghi **một dòng manifest ngay khi segment đóng**, gồm:
  - sha256, thời lượng, số frame ghi được, fps;
  - `ai_processed`, `ai_decoded_est`, tỷ lệ;
  - số phút stall, số lần restart.
- Backup đêm 02:30 trên Orin gồm DB dump, manifest và các log watchdog/metrics/mask/record/disk, kèm SHA256SUMS. Laptop kéo về `D:\Datasets\AAP_home\site2\<ngày>\` lúc 07:30 và lúc đăng nhập (task `AAP_site2_pull`), đối chiếu sha256 rồi ghi `VERIFIED.txt`. Video **không** rời Orin, và không file nào vào `D:\PhD Program`.

## 3b. Mất điện và khởi động lại

**Hành vi** (rà ngày 29-11; phần sửa đã cài ngày 29-11 theo quyết định số 3):
- Cả 6 container có `restart=unless-stopped`, và docker bật khi boot. Stack tự lên lại sau mất điện. Trong cửa sổ **không** dùng `docker stop`, chỉ dùng `docker restart`.
- cron bật khi boot:
  - watchdog, bộ ghi rx 5 s, `seg_close`, disk guard, backup và che log tự chạy lại;
  - `@reboot rec_boot.sh`: chờ `NTPSynchronized=yes` (tối đa 60 phút), rồi chạy `rec2.sh start` nếu corpus đã ARMED và giờ ≥ 12;
  - `@reboot backup_boot.sh`: sau khi NTP đồng bộ, chạy bù backup nếu chưa có bundle của ngày (sau 02:30).
- **Giờ hệ thống sau mất điện là SAI cho tới lần đồng bộ NTP đầu tiên**, vì RTC không giữ giờ.
  - `systemd-timesyncd` khôi phục giờ của lần tắt máy trước. Ví dụ: lần boot ngày 2026-11-07 chạy trên đồng hồ 2026-10-22 cho tới lúc `Initial synchronization`.
  - Trước khi timesyncd chạy (khoảng 30–60 s đầu) thì giờ là 1970. Log ai_engine có 112 dòng mốc 1970.
- Watchdog:
  - bỏ qua mọi hành động khi `uptime` < 10 phút;
  - mỗi lần boot kiểm một lần: nếu ai_engine khởi động trước mốc `Initial synchronization` (đọc từ journal của timesyncd) thì restart ai_engine **một lần** sau khi đồng bộ.

**Quy tắc đăng ký trước:**
1. Khoảng từ lúc mất điện tới khi ai_engine nhận luồng trở lại **sau** mốc đồng bộ NTP đầu tiên của lần boot là gián đoạn. Mọi segment chạm vào khoảng này bị loại theo mục 4.1 và được bù theo mục 4.3.
2. Alert, segment hay dòng log mang giờ **trước mốc đồng bộ NTP đầu tiên của lần boot** đều bị loại (kể cả mốc 1970 và giờ cũ do khôi phục). Không ánh xạ lại giờ.
3. Recorder chỉ khởi động khi `timedatectl show -p NTPSynchronized --value` = `yes`.
4. Mỗi lần boot trong cửa sổ được ghi vào log sự cố: giờ mất điện (ước), giờ boot, giờ NTP đồng bộ, giờ ghi lại (`logs/boot.log`, `watchdog.log`).
5. (Tuỳ chọn) Lắp pin RTC (CR1225) nếu khe đang trống. Lắp hay không thì quy tắc 2 vẫn áp dụng.

## 4. Mẫu số và quy tắc loại

1. **Segment gián đoạn bị loại.** Segment bị loại nếu có một trong các điều sau:
   - `interrupted = y`, tức thời lượng ngắn hơn ô 30 phút quá 5 s;
   - không có moov (ffprobe không đọc được);
   - `stall_s > 0` (khoảng stall chính xác từ bộ ghi rx 5 s, cột `stall_intervals`) hoặc `restarts > 0` trong segment, tức ai_engine không nhận luồng.
2. **Phút bơm clip bị loại khỏi mẫu số và tử số** của camera 1. Mỗi khối bơm loại khoảng [start − 1 phút, stop + 1 phút], làm tròn ra phút nguyên. Lý do: B8 đo được pipeline bơm chiếm GPU, làm giảm lượt xử lý của camera 1 (mục 6). Alert của camera 1 trong phút bị loại thì không tính.
3. **Bù giờ mất.** Cửa sổ kéo dài thêm đúng bằng số giờ segment bị loại theo quy tắc 1 (không tính phút bơm), ghi ở cùng khung giờ các ngày sau, **tối đa 3 ngày**. Hết 3 ngày mà chưa bù đủ thì đóng với số giờ thực có và ghi rõ phần thiếu.
4. **Mẫu số** = tổng thời lượng các segment hợp lệ trừ phút bơm, tính bằng giờ. **Tử số** = alert của camera 1 trong khoảng đó, theo từng kênh.

## 4b. Mất luồng mà `/health` vẫn báo tốt (bằng chứng SM1 tại site 2)

- **Phép thử (a), 29-11:** camera được khởi động lại trong app lúc 10:15. ai_engine không nhận frame trong khoảng **10:15:15 → 10:16:51,8 (≈ 96 s, ≈ 1 420 frame)**. Suốt khoảng đó `/health` báo:
  - `connected=true` trong 89 s;
  - `src_fps` = 15,0 trong 30 s đầu;
  - `frame_count` vẫn tăng thêm khoảng 1 100 lượt (xử lý lại frame cũ).
- Đây là **bằng chứng SM1 tại site 2**: chỉ số tự mô tả của hệ thống báo "sống" trong khi đầu vào đã chết. Hiện tượng giống ở site 1 (header `camera_watchdog.sh`, 28-08).
- **Quy tắc:** mọi khoảng mất luồng xác định bằng bộ ghi rx 5 s (rate < 8 KB/s) được loại khỏi mẫu số **dù `/health` báo gì**. Segment chứa khoảng đó bị loại theo mục 4.1. Các phút của phép thử (a) nằm ngoài cửa sổ, không thuộc corpus; phép thử (b) không làm.
- Bài báo báo số lần, tổng thời lượng và độ trễ phát hiện của `/health` cho mọi lần như vậy trong cửa sổ.

## 5. Độ lệch live–replay (A0 slack) và log theo segment

- `/health frame_count` đếm lượt `process_frame`. Lượt này **có thể lặp lại cùng một frame**, vì `ThreadedCamera.read()` luôn trả bản sao của frame cuối. Vì vậy nó không phải bộ đếm frame phân biệt.
- Mỗi segment ghi:
  - `frames_rec`: số frame camera thật sự giao cho recorder, đếm bằng ffprobe `-count_packets`;
  - `ai_processed`: tổng Δ`frame_count` trong cùng khoảng giờ, lấy từ `metrics_minute.csv`;
  - `ratio_proc_per_frame = ai_processed / frames_rec`.
- Độ phân giải 1 phút nên sai số của tỷ lệ khoảng ±2–3 % ở segment 30 phút.
- **Khai báo trước:** tỷ lệ phân tích frame ở site 2 khoảng **0,76–0,78**. Chạy thử đo được 11,4 lượt/s trên khoảng 15 frame/s, và segment thử 08:30 cho 0,778.
  - Đây là **cận trên** của tỷ lệ frame phân biệt được phân tích.
  - Ở site 1 (chỉ kênh intrusion) con số tương ứng là 23,3/15 ≈ 1,55 lượt/frame, tức mọi frame đều được xử lý.
  - Con số 76 % là 11,4/15, **không phải** 11,4/23,3 (≈ 49 %).
- Coi chênh lệch này là độ lệch live–replay đo được, A0 slack: replay ở θ0 xử lý 100 % frame, còn live site 2 chỉ xử lý ≤ 0,78. Báo phân phối tỷ lệ theo segment (trung vị, p5, p95) cùng với FAR.

## 6. Bơm clip và bằng chứng kênh còn sống

| Kênh | Bơm trong cửa sổ? | Bằng chứng kênh còn sống |
|---|---|---|
| **fall** | **có**, 3 khối/ngày | kết quả bơm (dương phải ra alert, âm không ra) |
| intrusion | **không** (không dùng clip VIRAT trong cửa sổ này) | alert thật: mọi người trong khung là sự kiện intrusion (`monitor_full_frame`) |
| helmet | không | alert thật: người trong nhà không đội mũ nên kênh phát `no_helmet` (đêm 28-11 có 16 alert) |
| smoke_fire | không | **không có**. Giới hạn đã đo: trên 23 clip FURG Fire (CC0-1.0), kênh cho **0 detection và 0 alert ở mọi θ đã chạy** (0,01 `sfctl_furg_t001`; 0,30/0,40/0,50/0,60/0,70 `x2_furg_t*`). FAR = 0 của kênh này **không** chứng minh kênh hoạt động |

- Với intrusion và helmet: ngày nào trong khung có người xuất hiện mà kênh không ra alert nào thì ghi sự cố, nhưng không sửa gì trong cửa sổ.
- **Clip fall:** GMDCSA24 (CC BY 4.0, Zenodo 10.5281/zenodo.12921216), bản adapted 1280×720 15 fps của site 1:
  - **dương** `Subject_3_Fall_06.mp4`, 5,53 s, sha256 `0156a1fb03fe1bfc2de9d4c644a56066fc5c28aa94602214034aff17bb696d4b`. Replay site 1 cho TP ở cả pass native lẫn adapted, FP = 0;
  - **âm** `Subject_1_ADL_05.mp4`, 10,53 s, sha256 `bdfd52cd18b91692abab039762f577e4daec4a7669787950bdc38bc9431bd76b`. Replay site 1 cho FP = 0 ở cả hai pass.
- **Cơ chế** (`inj_block.sh` + `b8.sh`, ngoài image):
  - mediamtx v1.21.4 (sha256 tarball `47784081da54c0608ea4dc359f5cfb19880209434769c532b3ed3a67ea99c29d`, khớp `checksums.sha256` của release), chỉ bật trong khối và chỉ nghe `172.19.0.1:8554`;
  - một dòng `cameras` tạm (id 900, `OVERRIDING SYSTEM VALUE`, `["fall"]`), bật bằng `POST /api/start/900`;
  - **âm 3 phút rồi dương 3 phút** (lặp clip);
  - sau đó `POST /api/stop/900`, xoá dòng tạm, tắt mediamtx, rồi so hash 16 bảng cấu hình với `config_hash_site2.txt` (bỏ `auth_refresh_tokens`);
  - kết quả ghi vào `logs/inject.log`. **Không đụng đường camera chính.**
- **Lịch:** cron **14:05, 18:05, 22:05** mỗi ngày. Mỗi khối kéo dài ≈ **6,4 phút** (chạy thử 11:11:48–11:18:09 ngày 29-11: pha âm 0 alert, pha dương 5 alert, alert đầu sau 10 s, hash cấu hình khớp).
- **Phút bị loại** (mục 4.2): mỗi khối loại [BLOCK START − 1 phút, BLOCK END + 1 phút], làm tròn ra phút nguyên, ≈ **9 phút** (ví dụ 14:04–14:13). Cả ngày ≈ **27** phút trên 720, tức **≈ 3,75 %** mẫu số. Mẫu số dùng giờ thật trong `inject.log`, không dùng con số ước này.
- **B8 (29-11):**
  - âm ADL_05: 0 alert / 5 phút;
  - dương Fall_06: 9 alert / 5 phút, alert đầu sau 11 s;
  - trong lúc bơm, lượt xử lý của camera 1 giảm từ 10,8–11,4/s xuống 9,2–10,6/s. Đây là lý do loại phút bơm.
- Kết quả bơm **không** vào FAR. Một khối PASS khi pha dương ra ≥ 1 alert fall và pha âm ra 0. Khối không PASS thì ghi sự cố, nhưng không sửa gì trong cửa sổ.
- Clip VIRAT (intrusion) **không dùng** trong cửa sổ này; ô ngày chấp nhận VIRAT Usage Agreement bỏ trống.

## 7. Watchdog (ngoài image)

- **ai_engine** (`watchdog.sh` v2, cron mỗi phút; sửa ngày 29-11 theo quyết định số 1):
  - Không tin `frame_count`, `last_frame_age_ms` hay `src_fps` (mục 4b).
  - **Tín hiệu quyết định** là byte host giao vào container ai_engine (veth `tx_bytes`), đo trong **cửa sổ 10 s** mỗi nhịp, ngưỡng **8 KB/s**. Mốc tham chiếu: lúc mất luồng 1 s cho 0,8–8,8 KB/s; lúc bình thường 1 s thấp nhất 19,6 KB/s, trung vị 78 KB/s.
  - Một nhịp bị coi là stall khi: rx10s < 8 KB/s, hoặc `/health` không trả lời, hoặc `connected=false`.
  - Stall liên tục > 2 phút thì restart ai_engine và ghi `RESTART … reason=…`. Sau restart có 5 phút ân hạn; tối đa 3 lần/60 phút, quá thì `GIVEUP`.
  - Không hành động khi `uptime` < 10 phút. Kiểm NTP một lần mỗi boot (mục 3b).
- **Bộ ghi rx 5 s** (`rxlog.sh`, chạy thường trực, cron giữ sống, flock một bản): ghi `logs/rx5s/rx5s_<ngày>.csv`. `seg_close.py` dùng file này để ghi vào manifest **`stall_s` và `stall_intervals` chính xác** (các đoạn rate < 8 KB/s, kể cả lúc counter reset do restart).
- **Phép thử (a) 29-11** (khởi động lại camera trong app, watchdog v1), số đo chi tiết ở mục 4b:
  - Recorder mất ≈ 44 s (≈ 650 frame); hai segment `_1000`/`_1015` bị `interrupted`.
  - Watchdog v1 không ghi STALL vì lấy trung bình theo phút; lỗi này dẫn tới bản v2.
- **Phép thử (b) KHÔNG làm** (tác giả bỏ, 29-11). Vì vậy **watchdog v2 chưa được kiểm bằng một lần ngắt luồng thật**. Nó mới chỉ chạy ở trạng thái bình thường: rx10s ≈ 54 KB/s, không có stall. Ngưỡng 8 KB/s được chọn từ số đo của phép thử (a) với bộ đo 1 s.
- **Quy tắc loại phút dựa trên bộ ghi rx 5 s** (`stall_intervals` trong manifest), không dựa trên watchdog. Watchdog chỉ quyết định restart. Lần ngắt luồng thật đầu tiên trong cửa sổ, nếu có, sẽ được ghi đủ cả hai nguồn và báo trong bài như một phép kiểm watchdog v2 sau sự kiện.
- **Ổ đĩa** (`disk_guard.sh`, 10 phút): còn < 10 GB thì ghi WARN, cắm cờ `DISK_STOP` và dừng recorder. **Không dừng ai_engine.**
- **journald chưa giới hạn dung lượng** (1,9 GB lúc D0). Lệnh `SystemMaxUse=1G` sẽ do tác giả chạy sau; việc này không ảnh hưởng đo.
- **Che tài khoản log** (`mask_run.sh`, 03:10 hằng ngày): che `rtsp://` và `rtsps://` tại chỗ trong `/app/logs/*`, ghi sha256 trước/sau và số dòng đã che.

## 8. Quy tắc đóng corpus

- Corpus đóng khi đạt **168 giờ hợp lệ** (14 × 12 h, tính theo mục 4.4) hoặc hết D0 + 14 ngày + phần bù tối đa 3 ngày (muộn nhất 2026-12-15 24:00 +07), **cái nào đến trước**.
- Khi đóng:
  - chạy `rec2.sh stop`, rồi `seg_close.py final`;
  - ghi file `CORPUS_CLOSED` (giờ đóng, lý do, số segment, số giờ, segment đầu/cuối, segment bị loại cùng lý do);
  - **sau đó không thêm dòng nào vào manifest**.
- Không xem FAR trước khi đóng. Trong cửa sổ chỉ được xem các chỉ số vận hành: giờ ghi, tỷ lệ xử lý, watchdog, ổ đĩa, kết quả bơm.

## 9. Mode nguồn

- **Hiện tại:** `nvpmodel -q` cho `15W` (ID 0). File `/etc/nvpmodel.conf` trỏ tới `nvpmodel_p3767_0003_super.conf`, với `PM_CONFIG DEFAULT=1` (25W). Như vậy 15W đã được đặt tay, không phải mặc định. Lệnh `jetson_clocks --show` cần root nên không đọc được, vì không có sudo không mật khẩu.
- **Site 1:** không có log nào ghi `nvpmodel`. Bảng `system_metrics_log` trong dump 28-11 có 61 490 dòng (25-08 → 23-11), nhưng không có cột mode: `platform` = jetson, `runtime` = tensorrt; cột `power_w` thì rỗng. Suy từ tegrastats:
  - CPU đạt tối đa **1497 MHz**, khớp trần CPU của 15W (1 497 600 kHz);
  - dữ liệu lấy từ `health_watch.log` lúc mở corpus 27-08 08:56 (CPU tải 58–71 %), và từ 22 file `ops/tegra_*.log` ngày 05→14-09;
  - 25W có trần CPU 1344 MHz, nên **loại 25W chắc chắn**;
  - MAXN_SUPER không có trần, nên không loại tuyệt đối được, nhưng nhiều giờ tải nặng không lần nào vượt 1497 MHz.
  - **Kết luận: site 1 gần như chắc chắn là 15W, giống hiện tại.** tegrastats không ghi tần số GPU nên không đối chiếu được trần GPU 612 MHz.

## 10. Kế hoạch gán nhãn intrusion (phân tầng theo ngày)

- Cấu hình intrusion là `monitor_full_frame`, không có ROI. Theo định nghĩa sự kiện đóng băng, **mọi người xuất hiện trong khung đều là sự kiện intrusion**. Vì vậy corpus site 2 là dương với intrusion và phải gán nhãn.
- **Tầng:** ngày (d = 1…14 + bù) × khối 3 h trong khung ghi (4 khối/ngày).
- **Mẫu alert:** ở mỗi tầng, lấy toàn bộ alert intrusion nếu ≤ 10, ngược lại rút ngẫu nhiên 10 alert, seed = `20261129 + 100·d + khối`. Người gán xem lại đoạn ±10 s quanh alert trên Orin và gán TP/FP: có người thật hay không, có phải người trong nhà theo định nghĩa đóng băng hay không.
- **Mẫu FN:** ở mỗi tầng, rút ngẫu nhiên 5 cửa sổ 1 phút **không có alert** (cùng seed + 1) để ước tỷ lệ sót.
- Ước tỷ lệ theo tầng, gộp lại bằng trọng số số alert (hoặc số phút) của tầng. Báo kèm Wilson 95 %.
- Người gán là anh Đạt, gán mù với ngưỡng và điểm tin cậy (chỉ thấy đoạn video). Xem trên Orin hoặc qua phiên Tailscale; **không chép video về `D:\PhD Program`**.
- Danh sách seed và mẫu được sinh một lần sau khi đóng corpus, lưu cùng sha256 trước khi xem bất kỳ đoạn nào.

## 11. Nhu cầu ổ đĩa (Orin, `/` còn 67 GB lúc 29-11 08:29; còn **75 GiB** sau khi dọn lúc 09:52)

| Hạng mục | Cơ sở đo | Mỗi ngày | 14 ngày | +3 ngày bù |
|---|---|---|---|---|
| Video stream2 (12 h) | segment thử 08:30: 81,8 MB/30 phút → 163,6 MB/h | 1,96 GB | 27,5 GB | 33,4 GB |
| Snapshot alert | đêm 28-11 23:03 → 29-11 08:30 (9,45 h): 65 alert, 22,7 MB, **lưu 2 lần** (backend `uploads` + ai_engine `logs/violations`) = 45,3 MB → 115 MB/ngày theo nhịp đêm; ban ngày dự phòng × 5 | ≤ 0,58 GB | ≤ 8,1 GB | ≤ 9,8 GB |
| Log (stderr, record.log có cảnh báo DTS như site 1, metrics) | ước | ~0,1 GB | ~1,4 GB | ~1,7 GB |
| Bundle backup giữ 10 ngày trên Orin | DB khoảng 36 MB/ngày | — | 0,4 GB | 0,4 GB |
| **Tổng** | | **≈ 2,6 GB** | **≈ 37 GB** | **≈ 45 GB** |
| Còn lại trên sàn 10 GB | 75 − 10 = 65 GB (sau dọn 29-11) | | dư ≈ 28 GB | dư ≈ 20 GB |

## 12. Ký

- Phương án khung giờ: **B (12:00–24:00)**
- D0: **2026-11-29 12:00 +07**
- Clip bơm: chỉ fall, `Subject_3_Fall_06` (dương) và `Subject_1_ADL_05` (âm), sha256 ở mục 6
- Duyệt: **Dat Lam Quoc**, tin nhắn ngày 2026-11-29 khoảng 11:10 +07 (trước lệnh đầu tiên của phiên lúc 11:11:13)

## 13. Thay đổi so với bản nháp (quyết định 29-11)

1. Bỏ phép thử (b); watchdog v2 chưa được kiểm bằng ngắt luồng thật (mục 7).
2. Không bơm intrusion, không dùng VIRAT; intrusion và helmet lấy alert thật làm bằng chứng kênh còn sống (mục 6).
3. Chỉ bơm fall; tính lại phút bị loại (mục 6).
4. D0 = 2026-11-29 12:00 +07; quy tắc đóng như mục 8.
5. journald chưa giới hạn (mục 7).

---

## Phụ lục — TỜ KHAI (nguyên văn của tác giả)

> "Tôi xác nhận: (a) trong suốt cửa sổ đo, nhà tại site 2 không có người té ngã, không có cháy hay khói, không có ai đội mũ bảo hộ, và không dàn dựng sự kiện nào; nếu có sự kiện thật xảy ra tôi sẽ ghi ngày giờ và báo trước khi đọc alert; (b) người trong nhà đã được báo camera ghi hình phục vụ nghiên cứu; (c) video và frame không công bố, chỉ công bố số đếm và mask."

Ký: **Dat Lam Quoc** · Giờ ký: **2026-11-29, khoảng 11:10 +07** (giờ tác giả gửi tin nhắn; phiên ghi lệnh đầu tiên lúc 11:11:13 +07).

Ghi chú áp dụng:
- Intrusion: mọi người xuất hiện trong khung là sự kiện theo định nghĩa đóng băng, nên kênh này được gán nhãn theo mục 10, không thuộc phạm vi "không sự kiện".
- Các khối bơm fall (mục 6) là sự kiện tổng hợp có ghi giờ, nằm trên camera tạm 900; chúng không phải dàn dựng trong nhà.
