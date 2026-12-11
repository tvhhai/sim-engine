// Sinh một lần từ docs/html/bao_cao_2026-12-10.html rồi giữ làm bản viết tay: sửa trực tiếp file này (bản gốc cho agent: docs/bao_cao_2026-12-10.md).
import { Cmd, type ReportDef } from "./ReportPage";

export const baoCao: ReportDef = {
  title: "Báo cáo 2026-12-10: tay SO-101 thật, Studio, hướng dẫn",
  toc: [
    {"id": "tay-that", "label": "1. Chuẩn bị hai tay thật"},
    {"id": "studio", "label": "2. Studio điều khiển follower"},
    {"id": "huong-dan", "label": "3. Hướng dẫn trong Studio"},
    {"id": "giao-dien", "label": "4. Giao diện Studio"},
    {"id": "kiem-tra", "label": "5. Kiểm tra"},
    {"id": "con-lai", "label": "6. Còn lại"},
    {"id": "dot-2", "label": "7. Đợt sửa thứ hai"},
    {"id": "dot-3", "label": "8. Đợt sửa thứ ba"},
    {"id": "dot-4", "label": "9. Đợt sửa thứ tư"},
    {"id": "dot-5", "label": "10. Đợt sửa thứ năm"},
  ],
  Body: () => (
    <>
<header>
<h1>
Báo cáo 2026-12-10: tay SO-101 thật, Studio, hướng dẫn
</h1>
<p>
Bản gốc:{" "}
<code>
docs/bao_cao_2026-12-10.md
</code>
. Chưa commit.
</p>
</header>
<div className="summary">
<div>
<b>
65/65
</b>
<span>
test giao diện (vitest)
</span>
</div>
<div>
<b>
59
</b>
<span>
test Python đạt · 2 lỗi có từ trước
</span>
</div>
<div>
<b>
6 + 2
</b>
<span>
sơ đồ G6 + biểu đồ G2 trong hướng dẫn
</span>
</div>
<div>
<b>
0
</b>
<span>
lần chạy trên tay thật (chưa có phần cứng)
</span>
</div>
</div>
<h2 id="tay-that">
1. Chuẩn bị hai tay thật
</h2>
<ul>
<li>
Cài vào{" "}
<code>
D:/vla/venv-lerobot
</code>
:{" "}
<code>
lerobot[feetech,hardware]==0.7.0
</code>
{" "}(rustypot 1.16.0, pyserial 3.5, deepdiff 8.6.2, pynput 1.8.2).
</li>
<li>
Mới:{" "}
<code>
learning/check_real_arms.py
</code>
{" "}với{" "}
<code>
info
</code>
{" "}(đọc thanh ghi, không bật lực),{" "}
<code>
ranges
</code>
{" "}(so dải hiệu chuẩn),{" "}
<code>
probe
</code>
{" "}(teleop có đo, ghi CSV). Đã chạy với file hiệu chuẩn giả;{" "}
<b>
chưa chạy trên tay thật
</b>
.
</li>
<li>
Mới:{" "}
<a href="#/docs?doc=so_tay_lerobot_tay_that">
Sổ tay LeRobot
</a>
, có bảng giải thích{" "}
<b>
từng tham số
</b>
{" "}mọi lệnh: calibrate, teleoperate (10 cờ), find-joint-limits, find-cameras, check_real_arms, record (15 cờ), cầu nối.
</li>
</ul>
<div className="warn">
<p>
Hai mặc định dễ bất ngờ của{" "}
<code>
lerobot-record
</code>
{" "}0.7.0 (đọc từ{" "}
<code>
configs/dataset.py
</code>
):{" "}
<code>
push_to_hub=True
</code>
, và{" "}
<code>
repo_id
</code>
{" "}bị gắn ngày giờ trừ khi có{" "}
<code>
--dataset.no_stamp=true
</code>
.
</p>
</div>
<p>
Lỗi follower trễ / thiếu rồi bật về: hai giả thuyết (dải hiệu chuẩn lệch; động cơ tự ngắt lực do quá tải),{" "}
<code>
probe
</code>
{" "}phân biệt được. Chưa xác nhận trên phần cứng.
</p>
<h2 id="studio">
2. Studio điều khiển follower thật (giai đoạn 1)
</h2>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Phần
</th>
<th>
File
</th>
<th>
Ghi chú
</th>
</tr>
<tr>
<td>
Cầu nối
</td>
<td>
<code>
learning/real_bridge.py
</code>
</td>
<td>
venv LeRobot, 127.0.0.1:8781, vòng 30 Hz,{" "}
<code>
--fake
</code>
,{" "}
<code>
--max-step
</code>
</td>
</tr>
<tr>
<td>
Đổi đơn vị
</td>
<td>
<code>
real_units.py
</code>
,{" "}
<code>
config.REAL_*
</code>
</td>
<td>
Chiều / độ lệch khớp{" "}
<b>
chưa đo
</b>
, giá trị tạm
</td>
</tr>
<tr>
<td>
Chuyển tiếp
</td>
<td>
<code>
studio/api.py
</code>
</td>
<td>
<code>
/studio/real/*
</code>
, FK trên bản sao{" "}
<code>
MjData
</code>
</td>
</tr>
<tr>
<td>
Màn hình
</td>
<td>
<code>
screens/RealArmScreen.tsx
</code>
</td>
<td>
Dừng khẩn (Esc), Home, Giữ, Bật lực, 6 thanh trượt, 3D
</td>
</tr>
</tbody>
</table>
</div>
<h3>
Sửa giới hạn khớp (khớp kéo được ra sau lưng)
</h3>
<div className="before-after">
<div>
<h4>
Trước
</h4>
<p>
Thanh trượt ±170° do tôi tự đặt; cầu nối kẹp theo{" "}
<code>
SOFT_LIMITS
</code>
{" "}tự đặt.
</p>
</div>
<div>
<h4>
Sau
</h4>
<p>
Tay thật: từ file hiệu chuẩn,{" "}
<code>
±((max − min)/2 · 360/4095 − 3)
</code>
. Chế độ giả:{" "}
<code>
range
</code>
{" "}khớp trong MJCF trừ 3°. Kẹp 0-100. Chưa kết nối thì thanh trượt bị khoá.
</p>
</div>
</div>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Khớp
</th>
<th>
MJCF
</th>
<th>
Giới hạn chế độ giả
</th>
</tr>
<tr>
<td>
Xoay đế
</td>
<td className="num">
±110°
</td>
<td className="num">
±107°
</td>
</tr>
<tr>
<td>
Nâng vai
</td>
<td className="num">
±100°
</td>
<td className="num">
±97°
</td>
</tr>
<tr>
<td>
Gập khuỷu
</td>
<td className="num">
±96,8°
</td>
<td className="num">
±93,8°
</td>
</tr>
<tr>
<td>
Gập cổ tay
</td>
<td className="num">
±95°
</td>
<td className="num">
±92°
</td>
</tr>
<tr>
<td>
Xoay cổ tay
</td>
<td className="num">
−157..+163°
</td>
<td className="num">
±157°
</td>
</tr>
</tbody>
</table>
</div>
<p>
Test mới:{" "}
<code>
test_limits_come_from_mjcf_and_calibration
</code>
; đích 179° bị kẹp còn 107°.
</p>
<h2 id="huong-dan">
3. Hướng dẫn trong Studio
</h2>
<ul>
<li>
Nút copy cho mọi khối code.
</li>
<li>
<code>
guide_vi.md
</code>
{" "}thêm mục 4c: ma trận 4×4, FK, Jacobian (ví dụ số), IK damped least squares, ba nhiệm vụ phụ, minimum-jerk.
</li>
<li>
Chart giật khi cuộn: React dựng lại cả thân bài mỗi lần mục lục đổi mục. Sửa bằng{" "}
<code>
memo
</code>
; đo lại 0 lần dựng lại.
</li>
</ul>
<div className="before-after">
<div>
<h4>
Trước
</h4>
<p>
Mermaid vẽ ảnh SVG tĩnh: không tương tác, chữ nhỏ trong sơ đồ rộng, màu không theo dark mode.
</p>
</div>
<div>
<h4>
Sau
</h4>
<p>
Sơ đồ luồng:{" "}
<b>
AntV G6 5.1
</b>
{" "}(kéo, Ctrl + cuộn phóng to, rê chuột làm nổi ô kề, tooltip, nút vừa khung). Biểu đồ số:{" "}
<b>
AntV G2 5.4
</b>
{" "}(đường gióng, tooltip cả hai dãy, bấm chú giải để ẩn dãy).
</p>
</div>
</div>
<ul>
<li>
Markdown giữ khối mermaid nên GitHub vẫn đọc được; Studio chỉ dùng mermaid để phân tích cú pháp.
</li>
<li>
Sơ đồ "đường rắn" 12 phase: tự xếp mỗi nhóm một hàng theo hướng tác giả ghi, nối lại cạnh 3→4, 7→8 (dagre không hiểu hướng riêng từng nhóm).
</li>
<li>
Bỏ chú giải màu tự sinh vì mỗi sơ đồ gán màu theo nghĩa riêng (cam là "Env" ở sơ đồ 2 nhưng "Dữ liệu" ở sơ đồ 1); giữ dòng "Chú thích màu" của tác giả.
</li>
</ul>
<h2 id="giao-dien">
4. Giao diện Studio
</h2>
<ul>
<li>
<b>
Dark mode
</b>
: Mantine dùng thang xám trung tính mặc định trong khi khung Studio xanh-xám, làm ô nhập, menu, bảng lệch màu. Đặt{" "}
<code>
colors.dark
</code>
{" "}riêng trong{" "}
<code>
main.tsx
</code>
, bỏ các ghi đè rời trong{" "}
<code>
styles.css
</code>
.
</li>
<li>
<b>
Bớt ồn
</b>
: badge không in hoa; badge "Kết nối cục bộ" chỉ hiện khi mất kết nối; bỏ khẩu hiệu "SO-101 WORKSPACE"; menu trái gọn hơn.
</li>
<li>
<b>
Thanh trượt Tay thật
</b>
: tay nắm thiếu nhãn cho trình đọc màn hình (Mantine dùng{" "}
<code>
thumbLabel
</code>
, không dùng{" "}
<code>
aria-label
</code>
), đã sửa.
</li>
<li>
<b>
Replay luôn tối
</b>
{" "}khi Windows để dark dù Studio chọn sáng:{" "}
<code>
static/replay/replay.css
</code>
{" "}chỉ loại trừ{" "}
<code>
data-theme
</code>
, còn Studio gán{" "}
<code>
data-studio-theme
</code>
. Đã thêm điều kiện; kiểm tra bằng trình duyệt, Replay chuyển sáng đúng.
</li>
</ul>
<h2 id="kiem-tra">
5. Kiểm tra
</h2>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Bộ
</th>
<th>
Kết quả
</th>
</tr>
<tr>
<td>
pytest
</td>
<td>
59 đạt, 1 bỏ qua, 2 lỗi:{" "}
<code>
test_hsv_scan_matches_ground_truth
</code>
{" "}(đã xác nhận lỗi cả khi bỏ thay đổi của tôi),{" "}
<code>
test_run_all_places_four_objects_without_stacking
</code>
{" "}(0,483 {"<"} 0,45; nghi do commit policy sáng nay,{" "}
<b>
chưa xác nhận
</b>
)
</td>
</tr>
<tr>
<td>
vitest
</td>
<td>
65/65
</td>
</tr>
<tr>
<td>
<code>
tsc
</code>
,{" "}
<code>
pnpm build
</code>
</td>
<td>
Sạch
</td>
</tr>
<tr>
<td>
Trình duyệt
</td>
<td>
6 sơ đồ G6 + 2 biểu đồ G2, không lỗi console, cuộn không dựng lại canvas (26/26). Tay thật với cầu nối giả: kết nối, kéo khớp, Esc, Bật lực, Home. Sáng / tối cho Hướng dẫn và Replay.
</td>
</tr>
</tbody>
</table>
</div>
<h2 id="con-lai">
6. Còn lại
</h2>
<ul>
<li>
Chưa chạy gì trên tay thật.{" "}
<code>
config.REAL_JOINT_SIGN
</code>
{" "}/{" "}
<code>
OFFSET
</code>
{" "}chưa đo (cách đo: sổ tay mục 7b).
</li>
<li>
<code>
results/studio/replay_lab.json
</code>
{" "}bị đổi do chạy test Lab, không thuộc thay đổi này: không commit.
</li>
</ul>
<h2 id="dot-2">
7. Đợt sửa thứ hai (theo góp ý)
</h2>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Góp ý
</th>
<th>
Nguyên nhân / cách sửa
</th>
</tr>
<tr>
<td>
Hover sơ đồ G6 thì tối hết
</td>
<td>
<code>
hover-activate
</code>
{" "}làm mờ mọi ô không kề xuống 35%; với sơ đồ dạng chuỗi gần như cả sơ đồ mờ đi trên nền tối. Bỏ trạng thái mờ, chỉ viền nổi ô đang hover và cạnh nối.
</td>
</tr>
<tr>
<td>
Tooltip lặp lại chữ trên ô
</td>
<td>
Chỉ ô có giải thích (mermaid{" "}
<code>
click id call noop() "..."
</code>
, GitHub cũng hiện) mới có tooltip, đánh dấu ⓘ. Sơ đồ 12 phase có giải thích phase 0-9 lấy từ{" "}
<code>
scripted_policy.py
</code>
.
</td>
</tr>
<tr>
<td>
Sơ đồ dọc phải cuộn nhiều
</td>
<td>
Studio vẽ mọi sơ đồ dọc theo chiều ngang; sơ đồ đường rắn giữ hàng ngang. Cuộn chuột trong sơ đồ để phóng to / thu nhỏ.
</td>
</tr>
<tr>
<td>
Ảnh mục "Mỗi phase chọn một điểm đích" lỗi
</td>
<td>
Hai SVG sai cú pháp XML (thẻ tự đóng rồi lại có thẻ đóng). Đã sửa; Studio nhúng SVG thẳng để chữ theo màu theme. Test mới kiểm mọi SVG.
</td>
</tr>
<tr>
<td>
Báo cáo HTML trong Studio
</td>
<td>
Bản md có bản HTML thì Studio hiện bản HTML trong nhóm "Báo cáo / sổ tay", theme theo Studio.
</td>
</tr>
<tr>
<td>
Tay thật chừa hai bên
</td>
<td>
Bỏ giới hạn 1600px riêng cho màn này.
</td>
</tr>
<tr>
<td>
Lịch sử chạy
</td>
<td>
Dời xuống ngay trên Thống kê train.
</td>
</tr>
<tr>
<td>
Nút sáng / tối
</td>
<td>
Thêm ở header.
</td>
</tr>
<tr>
<td>
Code trong báo cáo khó đọc
</td>
<td>
Code trong câu bỏ viền, nền nhạt; tên cờ ở cột đầu bảng thành chữ màu; chỉnh lại thang màu sáng / tối.
</td>
</tr>
</tbody>
</table>
</div>
<h2 id="dot-3">
8. Đợt sửa thứ ba (theo góp ý)
</h2>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Góp ý
</th>
<th>
Cách sửa
</th>
</tr>
<tr>
<td>
Màn Tay thật phải cuộn
</td>
<td>
Bỏ khối tiêu đề / mô tả. Ba cột cao bằng khung nhìn: điều khiển (trái), 3D (giữa), bảng góc khớp (phải). Kiểm ở 1600×900: trang không cuộn.
</td>
</tr>
<tr>
<td>
Nút Dừng khẩn
</td>
<td>
Dời lên đầu cột điều khiển, rộng hết cột, vẫn bấm Esc được.
</td>
</tr>
<tr>
<td>
Cuộn chuột thu nhỏ quá nhanh
</td>
<td>
<code>
zoom-canvas
</code>
{" "}độ nhạy 0,25, tắt animation; nút + / − bước 1,15.
</td>
</tr>
<tr>
<td>
Về vị trí ban đầu
</td>
<td>
Nút mới trên mỗi sơ đồ, dựng lại khung nhìn lúc mở.
</td>
</tr>
<tr>
<td>
Mục lục kiểu viền trái
</td>
<td>
Bỏ nền và vạch trái; mục đang đọc chỉ đậm và đổi màu chữ. Áp cho Studio và{" "}
<code>
report.css
</code>
.
</td>
</tr>
<tr>
<td>
Mục lục active chưa rõ
</td>
<td>
Mục đang đọc có nền primary trong suốt (14 % tối, 12 % sáng) + chữ primary; hover 7 %.
</td>
</tr>
<tr>
<td>
Bộ màu web
</td>
<td>
<code>
web/joint-lab/src/studio/tokens.css
</code>
{" "}(
<code>
--c-*
</code>
: nền, viền, chữ, primary, trạng thái, sáng / tối). Thay mã hex rời trong{" "}
<code>
styles.css
</code>
,{" "}
<code>
studio.css
</code>
;{" "}
<code>
report.css
</code>
{" "}dùng cùng giá trị.
</td>
</tr>
<tr>
<td>
Nhật ký thí nghiệm
</td>
<td>
Thêm{" "}
<code>
docs/html/nhat_ky_thi_nghiem.html
</code>
; Studio tự hiện bản HTML.
</td>
</tr>
<tr>
<td>
Quy tắc md / HTML
</td>
<td>
Ghi vào{" "}
<code>
AGENTS.md
</code>
{" "}(sim-engine và VLA): md cho agent, HTML cho người, cập nhật cùng lượt; ngoại lệ{" "}
<code>
guide_vi.md
</code>
.
</td>
</tr>
<tr>
<td>
Tay thật: chế độ, USB, số đo, tinh chỉnh
</td>
<td>
Nút "Kết nối tay giả / tay thật" + khung tím khi{" "}
<code>
--fake
</code>
; quét cổng 2 giây/lần, báo cắm / rút USB, tự chọn cổng; thẻ Động cơ (tải, nhiệt, điện áp, bit lỗi); thẻ Tinh chỉnh (tốc độ đổi ngay; P / I / D / gia tốc / mô-men chỉ ghi khi tắt lực vì là EEPROM; lưu theo id).{" "}
<b>
Phần đọc / ghi thanh ghi thật chưa chạy trên phần cứng.
</b>
</td>
</tr>
</tbody>
</table>
</div>
<h2 id="dot-4">
9. Đợt sửa thứ tư (theo góp ý)
</h2>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Góp ý
</th>
<th>
Cách sửa
</th>
</tr>
<tr>
<td>
Tay thật theo sau leader chậm
</td>
<td>
Nguyên nhân:{" "}
<code>
Goal_Velocity
</code>
{" "}= 100 (~8,8 °/s) trên 5 động cơ. Lệnh mới{" "}
<code>
check_real_arms speed --port COM5 [--set 0]
</code>
; đã ghi 0 cho 6 động cơ follower.{" "}
<b>
Chưa kiểm tra giá trị có mất khi tắt nguồn.
</b>
</td>
</tr>
<tr>
<td>
Nút bật cầu nối trên web
</td>
<td>
<code>
POST /studio/real/bridge/start|stop
</code>
{" "}(Studio mở / tắt{" "}
<code>
real_bridge
</code>
{" "}trong venv LeRobot,{" "}
<code>
SIM_REAL_PYTHON
</code>
); nút Bật cầu nối, Bật giả lập, Tắt cầu nối. Đã thử với cầu nối giả;{" "}
<b>
nút tay thật chưa chạy trên phần cứng.
</b>
</td>
</tr>
<tr>
<td>
Màn Hướng dẫn bị giới hạn khung nhìn
</td>
<td>
Do khung 1200/1600 px + iframe cao cố định +{" "}
<code>
report.css
</code>
{" "}1200 px canh giữa. Sửa: màn báo cáo không giới hạn ngang, iframe cao{" "}
<code>
100dvh - 205px
</code>
, bản nhúng rộng tới 1680 px; dưới 1180 px mục lục gập lên đầu trang; xoá khối CSS trùng.
</td>
</tr>
<tr>
<td>
Nạp kịch bản từ seed cho tay thật (sim → thật)
</td>
<td>
Thẻ Kịch bản ở màn Tay thật; cầu nối phát quỹ đạo (đưa tới điểm đầu, rồi chạy, kẹp giới hạn +{" "}
<code>
max_step
</code>
), Dừng / Esc huỷ. 5 test mới, thử bằng cầu nối giả.{" "}
<b>
Chưa chạy trên tay thật; chiều / độ lệch sim→thật chưa đo.
</b>
</td>
</tr>
</tbody>
</table>
</div>
<h2 id="dot-5">10. Đợt sửa thứ năm: đối chiếu sim↔thật, đo, kết nối lại, báo cáo thành TSX</h2>
<div className="table-wrap"><table><tbody>
<tr><th>Việc</th><th>Nội dung</th></tr>
<tr><td>Tab "Đối chiếu"</td><td>Duyệt từng bước của seed; so góc sim đã quy đổi với góc tay thật; bảng quy đổi lưu ở <code>real_arm/{"<"}id{">"}/mapping.json</code>; đồng bộ nhiều điểm bằng bình phương tối thiểu.</td></tr>
<tr><td>Công cụ đo</td><td>Mỗi lần phát kịch bản ghi RMS, độ trễ, độ rung, ghi chú, lịch sử (<code>real_measure.jsonl</code>, <code>play_logs/</code>).</td></tr>
<tr><td>Tắt lực an toàn</td><td>Chỉ bật khi tay trong 12° quanh vị trí nghỉ Lab hoặc vị trí lúc kết nối.</td></tr>
<tr><td>Thanh ghi mới</td><td>Goal_Velocity, Maximum_Acceleration, dead zone, Protection_Current, Overload_Torque, Return_Delay_Time.</td></tr>
<tr><td>Kết nối chắc hơn</td><td>Kết nối trọn gói hoặc không; tự ngắt sau ~3 s mất liên lạc; <code>/state</code> không bị kẹt; nút "Đặt lại và kết nối lại", "Dọn kết nối cũ".</td></tr>
<tr><td>Tab "Chạm bàn"</td><td>Chỉnh khớp từng bước (±0,5 … ±5°) hoặc đưa tới tư thế gợi ý ở 3 tầm với; bấm "Đánh dấu chạm bàn" khi mũi kẹp (khép) vừa chạm bàn thật: ghi góc, tải, độ cao sim vào <code>results/studio/touch_log.jsonl</code>. Sim chạm bàn khi <code>ee_site</code> cao ~6,5 mm (quét tiếp xúc); sai số = độ cao sim − 6,5 mm. Từ 3+ điểm tính độ lệch cho vai / khuỷu / cổ tay (Gauss-Newton, kẹp ±10°), nút áp vào bảng quy đổi. Thêm "Kẹp chạm khớp 2" / "Kẹp chạm tay trên": ràng buộc khe hở sim tới thân đó bằng 0, để tách cổ tay khỏi vai / khuỷu (seed 2 hộp 4 cm, bước 4: sim hở 6,1 mm tới thân khớp 2).</td></tr>
<tr><td>Cấu hình dùng chung</td><td>Bảng quy đổi, tinh chỉnh và hiệu chuẩn nằm ở <code>real_arm/&lt;id&gt;/</code> (có commit) kèm <code>README.md</code>; công cụ <code>tools/real_arm_config</code> (status / export / apply) cài hiệu chuẩn LeRobot lên máy mới.</td></tr>
<tr><td>Báo cáo</td><td>HTML riêng + iframe thay bằng trang TSX trong <code>web/joint-lab/src/reports</code> (cuộn cùng vùng chính, màu theo token).</td></tr>
</tbody></table></div>
<h3>Đo trên tay thật (2026-12-11)</h3>
<p>Bước nhảy 10° quanh vị trí nghỉ, <code>max_step</code> 2°/nhịp, P/I/D mặc định 16/0/32.</p>
<div className="table-wrap"><table><tbody>
<tr><th>Khớp</th><th>Sai số tĩnh sau khi dừng</th><th>Lên 90%</th></tr>
<tr><td>shoulder_pan ±10°</td><td className="num">−0,29 / +0,46°</td><td>~0,3-0,4 s</td></tr>
<tr><td>shoulder_lift +10°</td><td className="num">−0,48°</td><td>0,37 s</td></tr>
<tr><td>wrist_flex ±10°</td><td className="num">−0,12 / +0,63°</td><td>~0,33 s</td></tr>
<tr><td>wrist_roll ±10°</td><td className="num">∓0,29°</td><td>~0,33 s</td></tr>
<tr><td>gripper +15</td><td className="num">−0,65</td><td>0,47 s</td></tr>
<tr><td><b>elbow_flex −5 / −10 / −20°</b></td><td className="num"><b>+2,7 / +3,1 / +2,8°</b> (đứng yên, không tiến thêm)</td><td>không chạm đích</td></tr>
</tbody></table></div>
<div className="warn">Khuỷu có sai số tĩnh không đổi khoảng +3° khi mở ra (ngược trọng lực, tải 14-15%), còn +0,26° khi gập; quay về nghỉ cũng dừng cách đích +3°. Nghi P=16 quá thấp so với tải trọng lực cộng vùng chết. Chưa chỉnh (ghi thanh ghi cần tắt lực); gợi ý thử P khuỷu 24-32.</div>
<p>Thanh ghi đọc được là mặc định STS3215 (dead zone 1, Protection_Current 310, Overload_Torque 80; kẹp 250 / 25), Goal_Velocity 0 (bản sửa còn hiệu lực), áp 12,2-12,4 V, nhiệt độ 35-38 °C. Vị trí nghỉ thật (−91,56 / 89,3 / 51,5°) khớp góc nghỉ sim (−91,7 / 88,8 / 51,6°) trong 0,6°, nên độ lệch gốc ba khớp này gần 0. Độ lệch toàn tầm vẫn cần đo bằng tab Đối chiếu.</p>
    </>
  ),
};
