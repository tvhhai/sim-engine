"""Hàm Colab DÙNG CHUNG cho mọi góc camera (nạp bằng exec(open(...).read()) trong notebook, cần sẵn biến VLA = thư mục gốc trên Drive).

Gọi `ctx = Ctx('b')`: tạo thư mục riêng của góc (camera_variants.variant_dirs), đặt SIM_REAR_CAM cho mọi việc nền, và trả các hàm
bg / status / wait_for / upload / unzip / merge / train / ev đã gắn đúng thư mục của góc đó. Góc khác nhau chỉ khác `variant`; mọi code
phía trên (ghi demo, train, chấm) giữ y hệt nên so hai góc không lẫn dữ liệu và không phải sao chép hàm.
"""
import os
import subprocess
import sys

sys.path.insert(0, '/content')
from sim_engine.learning.camera_variants import VARIANTS, ensure_dirs  # noqa: E402


class Ctx:
    def __init__(self, variant, local_root='/content/datasets'):
        self.variant = variant
        self.dirs = ensure_dirs(VLA, variant)                      # Drive: datasets / train / eval / report của góc
        self.zips = str(self.dirs['datasets'])                     # zip dataset của góc trên Drive
        self.T = str(self.dirs['train'])                           # checkpoint của góc
        self.E = str(self.dirs['eval'])                            # file chấm của góc
        self.D = f'{local_root}/cam_{variant}'                     # giải nén dataset ra đĩa Colab, tách theo góc
        os.makedirs(self.D, exist_ok=True)
        self.env = f'export MUJOCO_GL=egl HF_HOME=/content/hf-cache SIM_REAR_CAM={variant} PYTHONPATH=/content'
        print(f'Góc {variant.upper()}: {VARIANTS[variant]["mjcf"]} | zip {self.zips} | train {self.T} | eval {self.E}')

    # ---- việc nền ----
    def bg(self, name, lines):
        head = ['set -xe', f'rm -f /content/{name}.done /content/{name}.failed',
                f"trap 'rc=$?; if [ $rc -eq 0 ]; then touch /content/{name}.done; echo ALL_DONE; else touch /content/{name}.failed; echo JOB_FAILED rc=$rc; fi' EXIT",
                self.env, 'cd /content']
        open(f'/content/{name}.sh', 'w').write('\n'.join(head + lines) + '\n')
        subprocess.Popen(f'bash /content/{name}.sh > /content/{name}.log 2>&1', shell=True, start_new_session=True)
        print('Đã chạy nền:', name, '| log: /content/' + name + '.log')

    def status(self, name):
        return 'xong' if os.path.exists(f'/content/{name}.done') else 'LỖI' if os.path.exists(f'/content/{name}.failed') else 'đang chạy'

    def wait_for(self, name):
        return f'until [ -f /content/{name}.done ]; do [ -f /content/{name}.failed ] && {{ echo "{name} lỗi"; exit 1; }}; sleep 30; done'

    def grep_log(self, name, pattern, n=8):
        return subprocess.run(f"grep -a -E '{pattern}' /content/{name}.log | tail -n {n}", shell=True, capture_output=True, text=True).stdout

    # ---- dữ liệu (dòng shell để ghép vào bg) ----
    def upload(self, name):
        z = f'{self.zips}/{name}.zip'
        return f'[ -f {z} ] || (cd {self.D}/{name} && rm -f /content/{name}.zip && zip -qr /content/{name}.zip . && cp /content/{name}.zip {z}.tmp && mv {z}.tmp {z})'

    def unzip(self, name):
        return f'[ -d {self.D}/{name} ] || (mkdir -p {self.D}/{name}.tmp && unzip -q {self.zips}/{name}.zip -d {self.D}/{name}.tmp && mv {self.D}/{name}.tmp {self.D}/{name})'

    def merge(self, name, sources, keep_video_files=False):
        video_flag = ' --keep-video-files ' if keep_video_files else ' '
        return (f'[ -d {self.D}/{name} ] || (rm -rf {self.D}/{name}.tmp && python -m sim_engine.learning.merge_datasets --out {self.D}/{name}.tmp '
                f'--repo-id local/{name}' + video_flag + ' '.join(f'{self.D}/{s}' for s in sources) + f' && mv {self.D}/{name}.tmp {self.D}/{name})')

    def record_parts(self, name, kind, parts=10, per_part=50, seed0=3000, cameras='rear,wrist'):
        """Ghi `parts` x `per_part` ván một vật (kind: box | sphere), phần k dùng seed seed0+k bước `parts` (không trùng, phủ đủ 200 ô), chạy song song theo số lõi."""
        one = (f'f() {{ P={self.D}/{name}_p$1; [ -d $P ] && return 0; rm -rf $P.tmp; python -m sim_engine.learning.record_dataset --kind {kind} --size 0.04 '
               f'--episodes {per_part} --cameras {cameras} --seed-start $(({seed0} + $1)) --seed-step {parts} --root $P.tmp --repo-id local/{name}_p$1 '
               f'> /content/rec_{name}_p$1.log 2>&1 && mv $P.tmp $P; }}')
        return [one, 'export -f f', f'seq 0 {parts - 1} | xargs -P $(nproc) -I KK bash -c "f KK"',
                f'for K in $(seq 0 {parts - 1}); do [ -d {self.D}/{name}_p$K ] || exit 1; done',
                self.merge(name, [f'{name}_p{k}' for k in range(parts)])]

    def record_two_parts(self, name, layouts=200, parts=10, seed0=8000, cameras='rear,wrist'):
        """Ghi `layouts` bố cục hai vật (mỗi bố cục tối đa 2 ván: lệnh hộp + lệnh bóng) thành `parts` phần chạy song song; phần k dùng seed seed0+k bước `parts`."""
        per = layouts // parts
        one = (f'g() {{ P={self.D}/{name}_p$1; [ -d $P ] && return 0; rm -rf $P.tmp; python -m sim_engine.learning.record_two_objects --layouts {per} '
               f'--seed-start $(({seed0} + $1)) --seed-step {parts} --root $P.tmp --repo-id local/{name}_p$1 --cameras {cameras} '
               f'> /content/rec_{name}_p$1.log 2>&1 && mv $P.tmp $P; }}')
        return [one, 'export -f g', f'seq 0 {parts - 1} | xargs -P $(nproc) -I KK bash -c "g KK"',
                f'for K in $(seq 0 {parts - 1}); do [ -d {self.D}/{name}_p$K ] || exit 1; done',
                self.merge(name, [f'{name}_p{k}' for k in range(parts)])]

    def record_four_parts(self, name, layouts=200, parts=10, seed0=8000, cameras='rear,wrist'):
        """Ghi `layouts` bố cục BỐN vật (hộp / bóng x đỏ / xanh lá, mỗi bố cục tối đa 4 ván = 4 lệnh) thành `parts` phần song song; phần k dùng seed seed0+k bước `parts`."""
        per = layouts // parts
        one = (f'h() {{ P={self.D}/{name}_p$1; [ -d $P ] && return 0; rm -rf $P.tmp; python -m sim_engine.learning.record_four_objects --layouts {per} '
               f'--seed-start $(({seed0} + $1)) --seed-step {parts} --root $P.tmp --repo-id local/{name}_p$1 --cameras {cameras} '
               f'> /content/rec_{name}_p$1.log 2>&1 && mv $P.tmp $P; }}')
        return [one, 'export -f h', f'seq 0 {parts - 1} | xargs -P $(nproc) -I KK bash -c "h KK"',
                f'for K in $(seq 0 {parts - 1}); do [ -d {self.D}/{name}_p$K ] || exit 1; done',
                self.merge(name, [f'{name}_p{k}' for k in range(parts)])]

    # ---- train / chấm ----
    def train(self, cfg, out, ds, extra=''):
        """Train theo YAML `cfg`; đã có checkpoint đầy đủ thì train tiếp từ cái mới nhất (Colab ngắt máy vẫn nối lại được)."""
        ck = (f'CK=$(for d in $(ls -d {out}/checkpoints/[0-9]*/pretrained_model 2>/dev/null | sort); do '
              f'[ -f $d/train_config.json ] && [ -f $d/model.safetensors ] && [ -d $d/../training_state ] && echo $d; done | tail -n 1)')
        return [ck, f'if [ -n "$CK" ]; then lerobot-train --config_path=$CK/train_config.json --resume=true --dataset.root={self.D}/{ds}',
                f'else rm -rf {out}; python -m sim_engine.learning.train sim_engine/learning/configs/{cfg}.yaml --dataset.repo_id=local/{ds} '
                f'--dataset.root={self.D}/{ds} --output_dir={out} --job_name=$(basename {out}) {extra}; fi']

    def dagger_parts(self, name, policy, kind, takeover, episodes, parts=4, seed0=6000, n_action_steps=10):
        """Thu `episodes` ván DAgger (AI `policy` lái, thầy tiếp quản theo `takeover`) thành `parts` phần song song trên GPU, rồi gộp thành `name`.
        Phần k dùng seed seed0+k bước `parts` (không trùng nhau). Mỗi phần nạp một bản SmolVLA (~2 GB VRAM)."""
        per = -(-episodes // parts)
        one = (f'g() {{ P={self.D}/{name}_p$1; [ -d $P ] && return 0; rm -rf $P.tmp; python -m sim_engine.learning.dagger --policy {policy} '
               f'--kind {kind} --takeover {takeover} --n-action-steps {n_action_steps} --episodes {per} --seed-start $(({seed0} + $1)) '
               f'--seed-step {parts} --root $P.tmp --repo-id local/{name}_p$1 > /content/dag_{name}_p$1.log 2>&1 && mv $P.tmp $P; }}')
        return [one, 'export -f g', f'seq 0 {parts - 1} | xargs -P {parts} -I KK bash -c "g KK"',
                f'for K in $(seq 0 {parts - 1}); do [ -d {self.D}/{name}_p$K ] || exit 1; done',
                self.merge(name, [f'{name}_p{k}' for k in range(parts)])]

    def train_until(self, cfg, out, ds, start, stop, extra='', poll=30, launch=None, new_data=False, log=None, paired=False, initial_run=None):
        """Dòng shell: train run `out` từ checkpoint `start` (0 = train mới theo YAML `cfg`) tới checkpoint `stop` rồi dừng đúng tiến trình train này.

        Giữ nguyên lịch học của run (vd --steps=20000, scheduler 20k): KHÔNG đặt --steps=stop, vì LeRobot 0.7 sẽ tự nén lịch LR
        (CosineDecayWithWarmupSchedulerConfig.build: steps < decay_steps thì co warmup và decay theo steps), tức đổi LR giữa chừng.
        Thay vào đó chạy lerobot-train trong nhóm tiến trình riêng (setsid), chờ tới khi checkpoint `stop` lưu đủ và đọc lại được
        (ckpt_tools ready, kiểm hai lần cách `poll` giây), rồi gửi SIGTERM cho đúng nhóm đó. Không dùng pkill theo tên.

        Chặn chạy khi: đã có checkpoint `stop` đầy đủ (không train lại); checkpoint đầy đủ mới nhất khác `start` (không nối nhầm mốc);
        đang có lerobot-train khác (L4 không đủ bộ nhớ cho hai việc); dataset khác bản đã train (nối nhầm dữ liệu mà không báo lỗi).
        `launch`: thay lệnh train (vd một script giả ghi checkpoint) để thử riêng phần chốt dừng mà không tốn GPU.
        `new_data=True`: nối train trên dataset MỚI có chủ đích (vd bỏ ván lỗi + thêm demo phục hồi). Optimizer / scheduler / bước vẫn lấy
        từ checkpoint `start`; chỉ đòi thống kê chuẩn hoá khớp checkpoint (ghim trước bằng learning/dataset_edit.py pin-stats), không đòi cùng số khung.
        `log`: file log của việc nền đang chạy dòng này (vd /content/tr_10k.log). Có thì đọc dòng `dataset.num_frames=` lerobot-train in lúc
        nạp dữ liệu và dừng ngay nếu khác total_frames của `ds`: xác nhận trainer thực sự đọc dataset mới chứ không phải bản trong train_config.
        """
        tools = 'python -m sim_engine.learning.colab.ckpt_tools'
        ck = f'{initial_run or out}/checkpoints'
        stop_dir = f'{out}/checkpoints/$(printf %06d {stop})'
        if launch:
            launch, checks = f'setsid {launch} &', []
        elif start:
            trainer = 'python -m sim_engine.learning.paired_train' if paired else 'lerobot-train'
            output_arg = f' --output_dir={out}' if paired else ''
            launch = (f'setsid {trainer} --config_path={ck}/$(printf %06d {start})/pretrained_model/train_config.json --resume=true '
                      f'--dataset.repo_id=local/{ds} --dataset.root={self.D}/{ds}{output_arg} &')
            checks = [f'{tools} same-data {self.D}/{ds} {ck}/$(printf %06d {start})/pretrained_model' + (' --stats-only' if new_data else '')]
        else:
            launch = (f'setsid python -m sim_engine.learning.train sim_engine/learning/configs/{cfg}.yaml --dataset.repo_id=local/{ds} '
                      f'--dataset.root={self.D}/{ds} --output_dir={out} --job_name=$(basename {out}) {extra} &')
            checks = [f'[ ! -e {out} ] || {{ echo "{out} đã tồn tại nhưng chưa có checkpoint: xoá tay nếu chắc chắn muốn train lại"; exit 1; }}']
        read_check = []
        if log:
            read_check = [
                f"EXP=$(python -c \"import json; print(json.load(open('{self.D}/{ds}/meta/info.json'))['total_frames'])\"); N=''",
                f'for i in $(seq 1 180); do N=$(grep -a -o "dataset.num_frames=[0-9][0-9]*" {log} | tail -n 1 | cut -d= -f2); '
                f'[ -n "$N" ] && break; kill -0 $TP 2>/dev/null || break; sleep 10; done',
                f'if [ "$N" != "$EXP" ]; then echo "trainer đọc \'$N\' khung, dataset {ds} có $EXP khung: dừng"; kill -TERM -- -$TP; '
                f'sleep 30; kill -KILL -- -$TP 2>/dev/null || true; exit 1; fi',
                f'echo "trainer đọc đúng dataset {ds}: $N khung"']
        return [
            f'if {tools} ready {stop_dir} {stop}; then echo "checkpoint {stop} đã đủ: không train lại"; else',
            f'LAST=$({tools} latest {out}); [ "$LAST" = "{0 if initial_run else start}" ] || {{ echo "checkpoint đầu vào không khớp ($LAST): không chạy"; exit 1; }}',
            'if pgrep -f "lerobot-train|sim_engine.learning.(paired_train|train)( |$)" > /dev/null; then echo "đang có tiến trình train khác: không chạy"; exit 1; fi',
            *checks,
            launch, f'TP=$!; echo "train PID/nhóm $TP, dừng khi checkpoint {stop} lưu đủ"',
            *read_check,
            f'while kill -0 $TP 2>/dev/null; do',
            f'  if [ -f {stop_dir}/training_state/optimizer_state.safetensors ] && {tools} ready {stop_dir} {stop} && sleep {poll} && {tools} ready {stop_dir} {stop}; then',
            f'    echo "checkpoint {stop} đã lưu đủ, dừng nhóm $TP"; kill -TERM -- -$TP; break; fi',
            f'  sleep {poll}; done',
            'for i in $(seq 1 60); do kill -0 $TP 2>/dev/null || break; sleep 2; done',
            'if kill -0 $TP 2>/dev/null; then kill -KILL -- -$TP; fi',
            'wait $TP || true',
            f'fi',
            f'{tools} ready {stop_dir} {stop}',
            f'echo "checkpoint đầy đủ mới nhất sau lượt này: $({tools} latest {out})"']

    def ev(self, name, cmd):
        """Chạy `cmd` (lệnh chấm, đã có --out) nếu chưa có file kết quả eval/<name>.json."""
        return f'[ -f {self.E}/{name}.json ] || {cmd}'

    def eval_act(self, tag, ck, kind, seeds='2500-2699'):
        """Chấm nhanh ACT trên validation (mặc định s200, tối đa 300 bước mỗi ván)."""
        k = '' if kind == 'box' else ' --kind sphere'
        name = f's200_{tag}_{kind}_h300'
        return self.ev(name, f'python -m sim_engine.learning.eval_policy --quick --policy {ck} --seeds {seeds}{k} --name {tag}_{kind} --out {self.E}/{name}.json')
