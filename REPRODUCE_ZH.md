# GraftGS 中文复现步骤

本仓库提供两条路线：下载当前项目页的 11 场原生模型进行渲染；或从原始图像、mask 和一个已提供的干净参考图开始训练。后者使用已跑通 garden_toys 的 `E1_DGH_Visual-v1` 流程。网页中的历史模型采用不同逐场版本，不能将这两条路线说成全 11 场逐像素相同的重训。

## 一、下载已有模型，复现其渲染

### 1. 获取源码和模型

只克隆源码分支，避免同时下载很大的网页资源分支。

```bash
git clone --depth 1 --single-branch --branch main https://github.com/Jaketec-git/GraftGS.git
cd GraftGS

# 标准库即可运行，不需要 CUDA。
python tools/download_models.py --scene cube --variant both --references

# 如果需要所有场景：
python tools/download_models.py --scene all --variant both --references

# 离线核对已经下载的模型：
python tools/download_models.py --scene all --variant both --references --verify-only
```

支持场景：cube、bag、car、cone_red、cone_yellow、doppelherz、fruits、garden_toys、redbull、toys、truck。`graftgs` 是补全结果，`removed` 是移除后场景，`both` 下载两者。模型默认存放在 `data/inpaint360_native/scenes/<scene>/models/`，可用 `--output` 改目录。完整原生 PLY 约 10.55 GiB，加上压缩缓存和参考图，建议预留 25 GiB。

脚本核对压缩文件及解压后的原生文件 SHA256，支持服务器允许时的断点续传，不会覆盖身份不符的现有模型。66 张参考 PNG 是已保存的原生模型渲染，不是实拍 GT。

### 2. 安装渲染环境

记录的环境为 Linux、Python 3.9、CUDA 11.8、PyTorch 2.0.0+cu118、RTX 4090 24 GB。创建独立环境：

```bash
python3.9 -m venv /path/to/new/graftgs-render-env
source /path/to/new/graftgs-render-env/bin/activate
python -m pip install pip==25.3 setuptools==80.9.0 wheel==0.45.1
python -m pip install torch==2.0.0+cu118 torchvision==0.15.1+cu118 --index-url https://download.pytorch.org/whl/cu118
python -m pip install -r requirements-runtime.txt
export CUDA_HOME=/usr/local/cuda-11.8
export TORCH_CUDA_ARCH_LIST=8.9
export MAX_JOBS=1
python tools/check_release.py > /tmp/graftgs-release-check.json
python -m pip install --no-build-isolation ./vendor/rasterizer
export PYTHONPATH="$PWD"
```

`8.9` 对应记录中的 4090；其他显卡按自己获分配硬件的算力设置。仅渲染原生模型不需要安装完整训练链的 COLMAP、Point-MAE 扩展。

### 3. 检查并渲染

```bash
python tools/render_released.py --scene cube --model graftgs \
  --camera default --output outputs/cube_graftgs --check-inputs

python tools/run_guarded.py --gpu 0 --log-dir outputs/cube_guard -- \
  python tools/render_released.py --scene cube --model graftgs \
  --camera reference --compare-reference --output outputs/cube_graftgs
```

将 `--gpu 0` 改为分配给自己的 GPU 编号或 UUID。共享机器的 guard 需要读取当前启动周期的内核日志，并检查独占空闲、温度与磁盘余量。每次选择新的输出目录。默认相机为第一个真实机位；`reference` 渲染有原生核对图的 3 个机位；`all` 渲染发布的 9 个机位。也可以指定某个已发布相机 ID。

输出包括 PNG 和 `render_receipt.json`，后者记录模型身份、相机、像素哈希，以及可用参考图的像素一致性和最大差异。模型保持原坐标、degree-3 SH、`filter_3D` 和全部七字段；不同 CUDA/编译器/硬件不预先保证像素完全相等。完整说明见 [NATIVE_MODELS.md](NATIVE_MODELS.md)。

## 二、从原始输入完整训练

### 1. 安装完整训练依赖

系统须已有 CPU COLMAP 3.6、CUDA toolkit 11.8 的 `nvcc`、C++ 编译器、`strace`、`taskset`。不要改动共享服务器的驱动或旧环境。

```bash
export CUDA_HOME=/usr/local/cuda-11.8
export TORCH_CUDA_ARCH_LIST=8.9
taskset -c 0,1 bash tools/install_fresh_env_checked.sh /path/to/python3.9 /path/to/new/graftgs-env
source /path/to/new/graftgs-env/bin/activate
export PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MAX_JOBS=1
python -m pip check
python -m unittest discover -s tests -p 'test_*.py'
python tools/run_guarded.py --gpu 0 --log-dir /path/to/new/install_guard -- \
  python tools/check_fresh_install.py --gpu-imports --output /path/to/new/install_check
```

CPU 亲和性和 GPU 编号按实际分配调整。安装脚本拒绝覆盖已有环境，并在创建环境前核验所附 KNN source wheel。不要将不兼容的第三方替代包静默代入。

### 2. 准备原图、mask、参考图和通用权重

```text
my_scene/
  images/                 # 原始训练 RGB
  masks/                  # 每个训练图对应 <image_stem>.png
  reference/clean.png      # 已提供并对齐到指定训练相机的干净参考
  train.txt               # 有序文件名清单，含扩展名
weights/
  pretrain.pth
  vgg19-dcbb9e9d.pth
```

```bash
mkdir -p /path/to/weights
curl -L --fail https://github.com/Pang-Yatian/Point-MAE/releases/download/main/pretrain.pth -o /path/to/weights/pretrain.pth
curl -L --fail https://download.pytorch.org/models/vgg19-dcbb9e9d.pth -o /path/to/weights/vgg19-dcbb9e9d.pth
```

依赖哈希锁在 `configs/fresh_dependencies.json`。mask 需声明分辨率和极性：`white_remove` 表示白色为删除目标；原分辨率 mask 用 `--mask-resolution 1`，已缩小一半的用 `2`。参考图仅作为外部路径输入，必须已有正确相机配对和尺寸，不自动生成、对齐或用测试 GT 代替。数据官方入口及尚未附带的精确输入见 [DATA_PREPARATION.md](DATA_PREPARATION.md)。

### 3. 生成配置并登记输入

```bash
python tools/make_fresh_config.py \
  --dataset Inpaint360 --scene garden_toys \
  --images /path/to/my_scene/images --masks /path/to/my_scene/masks \
  --train-list /path/to/my_scene/train.txt \
  --reference /path/to/my_scene/reference/clean.png --reference-camera test_IMG_2367 \
  --resolution 2 --mask-resolution 2 --mask-convention white_remove \
  --pointmae /path/to/weights/pretrain.pth --vgg19 /path/to/weights/vgg19-dcbb9e9d.pth \
  --output garden_toys.private.json

python -m graftgs.fresh prepare --config garden_toys.private.json --output /path/to/runs/garden_toys
```

按自己的数据替换路径、场景和相机。要对应已验证的 116 视角样例，应复制 `validation/fresh_garden_toys/scene.template.json` 并只替换输入/权重路径，保留其训练顺序和 3 个检查相机。它的训练参考 `test_IMG_2367` 是明确登记的训练角色，不按名字中的 `test` 判断。真正留出的评价图不能加入训练清单。

### 4. 新标定并执行完整流程

```bash
CUDA_VISIBLE_DEVICES= taskset -c 0,1 python -m graftgs.fresh calibrate --run /path/to/runs/garden_toys

taskset -c 0,1 python tools/run_guarded.py --gpu 0 --log-dir /path/to/runs/garden_toys_gpu_guard -- \
  python -m graftgs.fresh run --run /path/to/runs/garden_toys
```

依次执行：初始 30k → 删除 300 → 深度导出 → Point-MAE 训练到 epoch 50、最多 200 次补全推断 → 投影及 201 epoch 细化 → E1 3000 → DGH 500 → 三个独立 1000 步视觉分支 → 独立重建/原生渲染核验 → 输入和源码审计。三分支共享新生成的 DGH 父模型，不串联，不自动挑选最好的一支。

记录中的 CPU 标定约 23 小时 29 分钟，随后 GPU 全链与核验约 62 分钟。GPU 标定可选方案仅做过单对兼容性预检，不能当作已通过的全流程。5 GiB 是保护底线，不是完整训练所需磁盘容量。

### 5. 检查产物与续行

检查 `run.json`、`science_lock.json`、`receipts/`、`visual/`、`verify/complete.json`、`audit/complete.json`。紧凑终态依赖同一新 run 的 E1 PLY 和元数据，必须一起保存。输出不是新增基准指标；需要评价时按 [EVALUATION.md](EVALUATION.md) 单独冻结完整预测/GT 配对。

```bash
python tools/run_guarded.py --gpu 0 --log-dir /path/to/runs/continue_guard -- \
  python -m graftgs.fresh continue --run /path/to/runs/garden_toys
```

`continue` 会核对成功阶段回执。失败阶段目录和日志保留，先检查原因；不要删标记盲目重跑。详细阶段入口、字段和检查范围见 [完整英文步骤](FRESH_REPRODUCTION.md) 与 [已有验证证据](VALIDATION.md)。

## 三、当前发布的准确范围

22 个 PLY 可以直接恢复发布状态；当前原图流程有一个完整 garden_toys 成功记录。精确原始输入包和所有历史场景的重训配方仍需补齐，不声称全 11 场已用统一流程从零复刻。9 场 Removed 不是对应 After 的直接祖先，历史教师及已知残片/接缝保留。模型版本、版权和第三方许可随仓库公开。
