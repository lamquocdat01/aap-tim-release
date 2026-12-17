# ĐĂNG KÝ TRƯỚC — SITE 2 · ADDENDUM 2 (phép thử cặp số 0 và so live–replay của helmet)

> **Có hiệu lực từ lúc băm.** Soạn 2026-12-01; tác giả duyệt 2026-12-01 với τ = 30 s và lưới độ nhạy {0, 10, 30, 60} s. Giá trị sha256 của chính file này không ghi được trong file: nó nằm ở `PREREG_SITE2_ADDENDUM2.sha256` (laptop, `00_Plan\`) và ở một dòng của `logs/prereg.log` trên Orin.
>
> Addendum này **không sửa** `PREREG_SITE2_FINAL.md` (sha256 `cf978cde…7b07a4`) và `PREREG_SITE2_ADDENDUM1.md` (sha256 `fb97590d…`). Nó chỉ làm rõ phép thử cặp số 0 (C1) mà ADDENDUM1 (ii)–(iii) đã đăng ký, và cách đọc so sánh live–replay của helmet. Mọi mục khác giữ nguyên.

## 0. Thời điểm và cơ sở quyết định

- **Quyết định sau D0** (2026-11-29 12:00 +07) **và trước khi đóng corpus.** `CORPUS_CLOSED` chưa có. Replay site 2 chưa chạy.
- **Chỉ dựa trên dữ liệu site 1 và biên bản kiểm C1 vòng 2:**
  - `07_Resubmit3\theory\C1_PROOFCHECK_R2_20261201.md` (điểm 3 và 4) và `C1_FINAL_CHANGELOG.md`;
  - replay `runs/m1` của site 1: phát hiện track helmet 0 (343/696 alert, `03_Dossier\KNOWN_ISSUES_ALPHA.md` KI-α4).
- **Không dựa trên số đếm, FAR hay replay nào của site 2.** Từ sau sự cố 12:19 (DEVIATIONS D1) không có số đếm hay FAR nào của site 2 được đọc.

## (i) Giả định B_k dạng trung bình nhân

Với mỗi mức λ (ngày, segment, episode), gọi U⁺ là tập n đơn vị dương ở replay, R là bản ghi replay, A_u là biến cố "đơn vị u có ít nhất một alert live". **B_k(λ):**

1. cho trước R, các A_u (u ∈ U⁺) độc lập;
2. trung bình nhân của Pr(A_u | R) trên U⁺ ≥ 1/k.

Khi đó, dưới Z2(θ0), Pr(N_live = 0 | R) ≤ (1 − 1/k)^n (Jensen với t ↦ ln(1 − e^t) lõm; Supp, Proposition S2.1). Mức chính vẫn là mức ngày, α = 0,025 một phía (ADDENDUM1 (iii)). B_k là giả định, không đo được; giá trị in ra là k* (làm tròn xuống), không phải k đo.

## (ii) Tập dương U′⁺: track mới trong đơn vị

- **Định nghĩa.** U′⁺ ⊆ U⁺ gồm các đơn vị có ít nhất một alert replay của một **track xuất hiện lần đầu sau khi đơn vị bắt đầu**. Cụ thể, một track là "mới" khi:
  - thời điểm xuất hiện lần đầu `first_t_video` của nó > τ = 30 s tính từ đầu segment chứa nó (replay khởi tạo lại tracker ở mỗi segment, nên track có mặt từ đầu segment được coi là mang sang từ trước). τ = 30 s, bằng chu kỳ nhắc lại của replay, để một vật có mặt từ đầu nhưng detector chỉ bắt được sau vài lượt bỏ frame vẫn bị loại. **τ được chọn khi chưa có kết quả nào tính được theo τ:** replay site 1 (M1) không ghi thời điểm track xuất hiện, và replay site 2 chưa chạy;
  - ở mức episode, thêm: `first_t_video` sau alert cuối của episode trước cùng kênh trong segment đó.
- **Site 2: dùng thời điểm xuất hiện thực** do harness replay ghi (`07_Resubmit3\SITE2_REPLAY_PLAN.md` §2). **Không dùng proxy ID.** Nếu harness không ghi được cho một kênh, U′⁺ của kênh đó không tính và ghi là giới hạn.
- **Site 1: proxy ID** (bỏ alert của track có chỉ số < 5), vì M1 không ghi thời điểm xuất hiện. Proxy này được ghi rõ là giới hạn (Supp S2).
- **Báo cáo:** n, k* trên U⁺ và n′, k′* trên U′⁺, cạnh nhau, ở cả ba mức. τ = 30 s là giá trị chính; lưới độ nhạy τ ∈ {0, 10, 30, 60} s chỉ in trong supplement. Kết luận chính đọc trên U′⁺ ở mức ngày; số trên U⁺ in để đối chiếu.

## (iii) So live–replay của helmet đọc ở mức episode và ngày

- **Lý do (site 1, KI-α4).** Replay nhắc lại alert helmet mỗi 30 s cho mỗi track và khởi tạo lại tracker ở mỗi segment. Live chỉ báo một lần cho mỗi track ID trong cả đời track. Một nguồn được thấy lâu cho ra nhiều alert replay nhưng nhiều nhất một alert live. Ở site 1, track 0 chiếm 343/696 alert helmet replay.
- **Quy tắc.** Với helmet, tỷ số live/replay (A0 slack, FINAL §5; ADDENDUM1 (ii)) được đọc ở **mức episode** (g = 300 s) và **mức ngày** (tỷ lệ ngày dương ở replay cũng dương ở live, k̂). Hai mức này là kết quả.
- **Tỷ số theo alert của helmet** chỉ in để mô tả, kèm câu: nó trộn tổn thất replay→live với khác biệt dedup, nên không đọc là hệ số tổn thất.
- Các kênh khác giữ như ADDENDUM1 (ii).

## Ký

- Soạn: phiên phân tích, 2026-12-01.
- Duyệt: Dat Lam Quoc, 2026-12-01
- sha256: ghi ở `PREREG_SITE2_ADDENDUM2.sha256` và `logs/prereg.log` trên Orin (không ghi được trong chính file này).
