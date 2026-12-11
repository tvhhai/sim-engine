// Sinh một lần từ docs/html/nhat_ky_thi_nghiem.html rồi giữ làm bản viết tay: sửa trực tiếp file này (bản gốc cho agent: docs/nhat_ky_thi_nghiem.md).
import { Cmd, type ReportDef } from "./ReportPage";

export const nhatKy: ReportDef = {
  title: "Nhật ký thí nghiệm VLA SO-101",
  toc: [
    {"id": "quy-uoc", "label": "Quy ước đọc số"},
    {"id": "thay", "label": "11-24 → 11-28 · Policy viết tay"},
    {"id": "act-smolvla", "label": "11-27 → 12-02 · ACT và SmolVLA"},
    {"id": "lenh-chu", "label": "12-04 → 12-06 · Lệnh chữ, góc B"},
    {"id": "vung-giua", "label": "12-07 → 12-08 · Vùng giữa"},
    {"id": "bon-vat", "label": "12-09 · ACT có toạ độ đích"},
    {"id": "lam-lai", "label": "12-10 · Làm lại: camera front"},
    {"id": "cach-chay", "label": "Cách chạy"},
    {"id": "bai-hoc", "label": "Bài học debug"},
  ],
  Body: () => (
    <>
<header>
<h1>
Nhật ký thí nghiệm VLA SO-101
</h1>
<p>
Tổng hợp theo ngày thực hiện. Bản gốc:{" "}
<code>
docs/nhat_ky_thi_nghiem.md
</code>
. Bản đầy đủ từng báo cáo cũ nằm trong lịch sử git (commit{" "}
<code>
07421eb
</code>
{" "}trở về trước, ví dụ{" "}
<code>
git show 07421eb:docs/bao_cao_ai_2026-12-01.md
</code>
); ở đây chỉ giữ ngày, việc đã làm, số đo và kết luận quyết định hướng đi.
</p>
</header>
<h2 id="quy-uoc">
Quy ước đọc số
</h2>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Bộ chấm
</th>
<th>
Seed
</th>
<th>
Dùng để
</th>
<th>
Nhiễu
</th>
</tr>
<tr>
<td>
<b>
774 seed chuẩn
</b>
</td>
<td>
0-199,{" "}
<code>
BOX_FIXED_SEEDS
</code>
{" "}≥ 200, 2000-2499
</td>
<td>
Chốt kết quả
</td>
<td>
±14 ván khi chấm lại; ±18-20 ván khi đổi seed train
</td>
</tr>
<tr>
<td>
<b>
s200
</b>
</td>
<td>
2500-2699,{" "}
<code>
--quick
</code>
{" "}300 bước
</td>
<td>
Chọn checkpoint
</td>
<td>
±4 điểm
</td>
</tr>
<tr>
<td>
<b>
Vùng giữa 144 seed
</b>
</td>
<td>
r 22-37 cm, |góc| ≤ 60° quanh trục vai (0; −0,15), seed 2500-2999
</td>
<td>
Chuỗi zone pilot
</td>
<td>
±3 ván (±9 khi đổi seed train)
</td>
</tr>
</tbody>
</table>
</div>
<div className="note">
Bộ chấm khác nhau thì không so số. Chênh nhỏ hơn mức nhiễu chưa là kết luận. Điểm trên 100 seed lạc quan khoảng 7 điểm so với 774 seed: luôn chấm đủ bộ trước khi kết luận; chọn checkpoint trên validation (2500-2999), 774 seed chỉ dùng chấm cuối.
</div>
<h2 id="thay">
<span className="timeline-date">
2026-11-24 → 11-28
</span>
Policy viết tay ("thầy")
</h2>
<p>
Thầy sinh demo cho ACT / SmolVLA nên độ ổn định của nó quyết định chất lượng dữ liệu. Sáu đợt sửa đưa thầy từ 753 (hộp) / 763 (bóng) lên{" "}
<b>
774/774 cả hai
</b>
; số bước trung bình 184,8 → 145,7 (hộp), 186,4 → 144,7 (bóng); 160 seed ngoài bộ chấm cũng 160/160. Không đợt nào làm hỏng seed đã đạt.
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Đợt
</th>
<th>
Commit
</th>
<th>
Nội dung
</th>
</tr>
<tr>
<td className="num">
1
</td>
<td>
<code>
46745a3
</code>
</td>
<td>
Sửa bóng: đổi điểm kẹp, đón bóng lăn (763 → 774)
</td>
</tr>
<tr>
<td className="num">
2
</td>
<td>
<code>
cf103c0
</code>
</td>
<td>
Sửa hộp: rời tư thế nghỉ bằng chuyển động đồng thời, điểm kẹp ±4 mm (753 → 774)
</td>
</tr>
<tr>
<td className="num">
3
</td>
<td>
<code>
c31fa61
</code>
,{" "}
<code>
5a5513a
</code>
</td>
<td>
Gắp một lần cho hộp xa (r ≥ 40 cm): 1/90 → 90/90
</td>
</tr>
<tr>
<td className="num">
4-5
</td>
<td>
<code>
310710f
</code>
,{" "}
<code>
bcc0817
</code>
</td>
<td>
Rút chu kỳ; chọn hướng kẹp theo tiếp xúc, bỏ lặp pha
</td>
</tr>
<tr>
<td className="num">
6
</td>
<td>
<code>
f10a585
</code>
</td>
<td>
<code>
ScriptedPolicyFinal
</code>
: nhịp 0,030 / 0,024, điểm thả thấp hơn, bộ lọc tiếp xúc
</td>
</tr>
</tbody>
</table>
</div>
<p>
PPO chọn phương án (thử nghiệm) luôn chọn{" "}
<code>
carry30
</code>
, không đưa vào mặc định.
</p>
<h2 id="act-smolvla">
<span className="timeline-date">
2026-11-27 → 12-02
</span>
ACT và SmolVLA trên hộp / bóng 4 cm (camera rear + cổ tay, "góc A")
</h2>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Mạng
</th>
<th className="num">
Hộp /774
</th>
<th className="num">
Bóng /774
</th>
<th>
Ghi chú
</th>
</tr>
<tr>
<td>
ACT v2 (demo{" "}
<code>
ScriptedPolicyFinal
</code>
)
</td>
<td className="num">
652 (84,2 %)
</td>
<td className="num">
434 (56,1 %)
</td>
<td>
Mốc gốc
</td>
</tr>
<tr>
<td>
ACT v2 + ván phục hồi 180 / 360 / 540
</td>
<td className="num">
658 / 649 / 652
</td>
<td className="num">
492 / 491 / 498
</td>
<td>
Từ 180 ván đường cong phẳng
</td>
</tr>
<tr>
<td>
SmolVLA 30k (500 ván hộp, mở khoá phần nhìn)
</td>
<td className="num">
498 (64,3 %)
</td>
<td className="num">
30-38/100
</td>
<td>
Kém ACT 154 ván ở hộp
</td>
</tr>
<tr>
<td>
Diffusion Policy
</td>
<td className="num">
66/100
</td>
<td className="num">
</td>
<td>
Bỏ
</td>
</tr>
</tbody>
</table>
</div>
<ul>
<li>
Chất lượng và tính nhất quán của demo quan trọng hơn số bước hoặc thêm dữ liệu thông thường (thêm 500 ván bóng chỉ được 450).
</li>
<li>
Ván phục hồi (thầy tiếp quản sau lần khép hụt) nâng bóng 434 → khoảng 491, hộp không kém đi.
</li>
<li>
SmolVLA rất nhạy với thống kê chuẩn hoá khi train tiếp (73 % tụt còn 46 %).
</li>
<li>
Bóng hỏng ở{" "}
<b>
lúc khép kẹp
</b>
: 82 % ván hỏng là tay đã tới nhưng khép sai vị trí; bóng chịu sai số cỡ 1 cm, lệch hơn thì ngàm chạm lệch tâm và bóng lăn. Gộp 4 checkpoint không giảm nhiễu.
</li>
<li>
Cách chấm ít nhiễu cho SmolVLA (commit{" "}
<code>
f7b5d2d
</code>
): dùng cùng chuỗi nhiễu cho mọi lệnh của một bố cục (
<code>
--paired-noise
</code>
).
</li>
</ul>
<h2 id="lenh-chu">
<span className="timeline-date">
2026-12-04 → 12-06
</span>
Làm theo lệnh chữ (SmolVLA) và camera góc B
</h2>
<ul>
<li>
Thăm dò trên checkpoint chỉ học hộp: lệnh "bóng" vẫn chọn hộp (chọn đúng 2/4): robot không đổi vật theo lệnh.
</li>
<li>
SmolVLA 20k trên demo hai vật (batch 16, 5 giờ 22 phút trên L4): cảnh bốn lệnh chọn đúng 11/40, ngang ngẫu nhiên (10/40). Hộp tự lái tăng ở 10k (1/20 → 7/20), bóng không (0/20).
</li>
<li>
Camera{" "}
<b>
góc B
</b>
{" "}(rear sát sau đế, gần bố trí thật) làm lại dữ liệu và ACT từ đầu nên không so thẳng với góc A. ACT B từ đầu 1.000 ván (s200): hộp 26 → 55 → 62 → 73 (5k → 20k), bóng 20 → 56 → 36 (tụt từ 10k), vùng xa không cải thiện; 20k bước chỉ khoảng 4,5 lượt qua dữ liệu (công thức đã kiểm là 60k).
</li>
<li>
Hai bộ{" "}
<code>
ScriptedPolicyFinal
</code>
{" "}hộp và bóng dùng cùng 500 vị trí: mỗi loại chỉ 500 điểm khác nhau.
</li>
</ul>
<h2 id="vung-giua">
<span className="timeline-date">
2026-12-07 → 12-08
</span>
Chuỗi "vùng giữa" (zone pilot)
</h2>
<ul>
<li>
Dữ liệu{" "}
<b>
đúng vùng
</b>
{" "}hiệu quả hơn dữ liệu nhiều nhưng rải khắp bàn: 100 ván vùng giữa đạt hơn 1.000 ván cả bàn khi chấm ở vùng giữa. ACT 30k (100 ván): bóng 63/144, hộp 100/144.
</li>
<li>
DAgger (156 ván) giúp bóng: 88/144 so với 74 của đối chứng cùng số bước; hộp không đổi (103 so với 102).
</li>
<li>
Thêm 100 ván cứu bóng (cover100) không tăng bóng; bóng đứng 55-60 % ở cả hai góc dù thêm bước, demo hay ván cứu.
</li>
<li>
Temporal ensemble (đoán lại mỗi bước) +10 bóng ở hai checkpoint khác nhau, nhưng làm hộp kém đi.
</li>
<li>
Chuẩn bị SmolVLA vùng rộng (r 20-37 cm, |góc| ≤ 90°): mở khoá phần nhìn, lr 5e-5, cosine giảm hết ở 30k, batch 32, warmup 1000; 656 ván / 95 081 khung (khoảng 10 lượt qua dữ liệu). Mỗi mốc checkpoint khoảng 5 GB (có optimizer): Drive cần trống ~30 GB.
</li>
</ul>
<h2 id="bon-vat">
<span className="timeline-date">
2026-12-09
</span>
ACT điều kiện toạ độ mục tiêu, cảnh bốn vật
</h2>
<p>
ACT nhận thêm{" "}
<code>
observation.environment_state
</code>
{" "}(toạ độ vật mục tiêu và bát): ckpt 40k,{" "}
<code>
n_action_steps
</code>
{" "}35 đạt{" "}
<b>
119/160 (74,4 %)
</b>
, chọn đúng vật 160/160 (chỉ nhờ toạ độ, chưa chứng minh phân biệt bằng ảnh). Lỗi còn lại là độ chính xác lúc gắp (bóng xanh yếu nhất).{" "}
<code>
n_action_steps
</code>
{" "}35 hơn 20 ở mọi checkpoint (13k: 41 → 66 ván). Giật tập trung ở chỗ nối đoạn lệnh.
</p>
<h2 id="lam-lai">
<span className="timeline-date">
2026-12-10
</span>
Làm lại từ đầu: camera front, khay xám, 640x480
</h2>
<p>
Quyết định làm lại dữ liệu và train, bỏ camera rear.
</p>
<ul>
<li>
Camera mới{" "}
<code>
frontcam
</code>
{" "}(
<code>
pos="0 0.25 0.8" xyaxes="-1 0 0 0 -0.8877 0.4605" fovy="62"
</code>
); ảnh 640x480 cho mọi camera; rearcam / rearcam_b giữ trong XML làm di sản.
</li>
<li>
Đích là{" "}
<b>
hộp xám chữ nhật
</b>
{" "}12 (dài) × 10 (rộng) × 6 (cao) cm, tường ~3 mm, tâm thế giới (−0,21; −0,15) = Lab X −21, Y 0 (Lab tính toạ độ từ trục khớp 1 tại (0; −0,15)), thay bát xanh. Tray 774 seed: hộp 774/774; bóng 768/774 (hỏng 148, 152, 1019, 2100, 2300, 2478). Seed trượt vào tray không kẹp (loại khỏi demo): hộp 114, 2268; bóng 114, 2114, 2124, 2155, 2182, 2268, 2355, 2382.
</li>
<li>
Replay chỉ giữ 4 bộ 774 seed (
<code>
box4-final
</code>
,{" "}
<code>
sphere4-final
</code>
,{" "}
<code>
box4-tray-final
</code>
,{" "}
<code>
sphere4-tray-final
</code>
) + replay Lab mới nhất.
</li>
<li>
Công cụ:{" "}
<code>
tools/search_grasps.py
</code>
{" "}(tìm cách gắp theo seed cho bảng{" "}
<code>
--grasp-table
</code>
; thử 30 seed hộp / bóng không hồi quy),{" "}
<code>
learning/check_dataset.py
</code>
{" "}(kiểm bộ dữ liệu sạch).
</li>
<li>
Sửa thầy ở chế độ nhiều vật: kẹp pan IK về ±110° ở pha 1 (
<code>
Recorder
</code>
,{" "}
<code>
inner.IK_LIMIT_PHASES
</code>
); Lab dừng thử lại vật hỏng hai lần (
<code>
MAX_MISSES
</code>
). Test{" "}
<code>
test_run_all_places_four_objects_without_stacking
</code>
{" "}hỏng cả trước và sau (3/4): chưa phải hồi quy, còn mở.
</li>
<li>
<b>
ACT demo
</b>
{" "}
<code>
act_tray_front_v1
</code>
: 120 ván (60 hộp + 60 bóng), 16 108 khung, 6 cụm × 10 ván lệch vài cm, r 22-37 cm, |góc| ≤ 60°;{" "}
<code>
check_dataset
</code>
{" "}sạch.
</li>
<li>
<b>
SmolVLA demo
</b>
{" "}
<code>
smolvla_tray_v1
</code>
: ba hộp vuông đỏ / xanh lá / cam + vật xám nhiễu ~30 % bố cục, 120 bố cục × 3 màu, r 20-37 cm, |góc| ≤ 90°; train 30k bước, batch 32, lưu mỗi 8k (
<code>
configs/smolvla_tray_front.yaml
</code>
, notebook{" "}
<code>
learning/colab/so101_smolvla_tray_colab.ipynb
</code>
), chấm từng mốc trên máy nhà.
</li>
</ul>
<h2 id="cach-chay">
Cách chạy (tóm tắt)
</h2>
<p>
Môi trường AI:{" "}
<code>
D:/vla/venv-lerobot
</code>
{" "}(Python 3.12, torch cu126, LeRobot 0.7.0); dữ liệu và checkpoint ở{" "}
<code>
D:/vla/{"{"}datasets,outputs{"}"}
</code>
{" "}và Drive{" "}
<code>
MyDrive/vla
</code>
; không commit.
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Việc
</th>
<th>
Lệnh
</th>
</tr>
<tr>
<td>
ACT: demo từ bảng bố cục
</td>
<td>
<Cmd>
<pre>
<code>
{"python -m sim_engine.learning.record_dataset --layout-file results/demo_layouts/act_tray_box.json --tray ..."}
</code>
</pre>
</Cmd>
</td>
</tr>
<tr>
<td>
SmolVLA: 3 màu + nhiễu (song song:{" "}
<code>
--start k --step n
</code>
)
</td>
<td>
<Cmd>
<pre>
<code>
{"python -m sim_engine.learning.record_smolvla --start 0 --count 120 --root D:/vla/datasets/smolvla_tray_v1"}
</code>
</pre>
</Cmd>
</td>
</tr>
<tr>
<td>
Kiểm dữ liệu sạch
</td>
<td>
<Cmd>
<pre>
<code>
{"python -m sim_engine.learning.check_dataset <root> --expect-episodes N"}
</code>
</pre>
</Cmd>
</td>
</tr>
<tr>
<td>
Train
</td>
<td>
<Cmd>
<pre>
<code>
{"python -m sim_engine.learning.train learning/configs/smolvla_tray_front.yaml"}
</code>
</pre>
</Cmd>
</td>
</tr>
<tr>
<td>
Chấm 774 seed
</td>
<td>
<Cmd>
<pre>
<code>
{"python -m sim_engine.learning.eval_policy --policy <checkpoint>"}
</code>
</pre>
</Cmd>
</td>
</tr>
<tr>
<td>
Đẩy Hugging Face
</td>
<td>
<Cmd>
<pre>
<code>
{"python -m sim_engine.learning.push_dataset ..."}
</code>
</pre>
</Cmd>
</td>
</tr>
</tbody>
</table>
</div>
<div className="note">
Colab: lấy code từ GitHub (push trước, ô cài đặt{" "}
<code>
git pull
</code>
); dựng ảnh cần{" "}
<code>
MUJOCO_GL=egl
</code>
<b>
và
</b>
{" "}file driver EGL của NVIDIA (thiếu thì MuJoCo vẽ bằng CPU, chậm gấp ~30 lần). T4: train batch 32 khoảng 1,7 bước/giây. Windows chưa đọc video bằng{" "}
<code>
torchcodec
</code>
, LeRobot dùng{" "}
<code>
pyav
</code>
.
</div>
<h2 id="bai-hoc">
Bài học debug
</h2>
<ul>
<li>
Điều tra theo{" "}
<code>
systematic-debugging
</code>
: dựng lại ván, in timeline pha / tiếp xúc (
<code>
tools/trace_episode.py
</code>
,{" "}
<code>
Recorder
</code>
{" "}trong{" "}
<code>
tools/make_replay.py
</code>
), xem replay trước khi sửa; không chạy quét dài khi chưa biết nguyên nhân.
</li>
<li>
Thuộc tính lớp của thầy (
<code>
IK_LIMIT_PHASES
</code>
,{" "}
<code>
STALL_PHASES
</code>
,{" "}
<code>
PAN_BEARING_PHASES
</code>
) phải đặt trên{" "}
<code>
policy.v1
</code>
, không phải bản bọc{" "}
<code>
ScriptedPolicyHybridMinJerk
</code>
.
</li>
<li>
<code>
env.step
</code>
{" "}cắt ở 500 bước bất kể vòng lặp ngoài: đổi giới hạn phải đặt{" "}
<code>
env.step_limit
</code>
.
</li>
<li>
Windows cp1258: đặt{" "}
<code>
PYTHONIOENCODING=utf-8
</code>
{" "}khi in tiếng Việt; sửa file CRLF bằng công cụ biên tập, không thay chuỗi nhiều dòng bằng script.
</li>
<li>
Chỉ so điểm cùng bộ chấm, cùng giới hạn bước, cùng chế độ lái; ghi giới hạn vào tên file kết quả.
</li>
</ul>
    </>
  ),
};
