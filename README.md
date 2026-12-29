# MechCAD · 基于 CadQuery 的脚本式三维 CAD 工作台

[在线演示](https://mechcad-workbench.onrender.com) · [下载 v1.0.0 源码 ZIP](https://github.com/Vailds/MechCAD-Workbench/archive/refs/tags/v1.0.0.zip) · [本地安装](#本地安装) · [示例脚本](examples/) · [测试与复现](#测试与复现)

MechCAD 让机械设计中的尺寸关系可以直接写进 Python 脚本。左侧编辑 CadQuery 代码或调整参数，右侧预览实体。修改一处尺寸，就能看到几何形状、外形尺寸和体积如何变化。建好的零件可以导出为 STEP，交给其他 CAD 软件继续使用。

![本地版实测截图：左侧为双筋轴承支座的参数化脚本，右侧为带安装孔、轴孔和加强筋的支座实体](docs/workbench.png)

## 一分钟演示

**先试建模，无需 API 密钥。** 打开[在线工作台](https://mechcad-workbench.onrender.com)，选择「零件库 → 轴套」，再切到左侧「参数」。如果免费服务正在休眠，首次访问可能需要等待约一分钟。

1. 找到内径 `inner_d`，把 **40** 改成 **32**，保留外径 60、长度 80，单位均为毫米。
2. 观察通孔缩小、壁厚从 10 增加到 14 毫米。底部显示的外形尺寸仍为 60 × 60 × 80 mm，体积随之增加。
3. 切回「脚本」查看对应的数值变化。点右上角「导出」，选择 STEP、STL 或 Python 脚本。

这个例子可以同时检查参数面板、脚本同步和几何重算。项目草稿保存在当前浏览器。跨设备分享时，请导出 `.py` 脚本或 STEP 文件。

## 从空白项目开始

在左侧粘贴下面的脚本，按 **Ctrl + Enter** 运行。这个轴套由两个同心圆一次拉伸成形。把轴径从 16 改为 20，孔径会由 17 跟着变为 21，外径和长度保持不变。

```python
import cadquery as cq

shaft_d = 16
clearance = 1
outer_d = 32
length = 24
bore_d = shaft_d + clearance

result = (
    cq.Workplane("XY")
    .circle(outer_d / 2)
    .circle(bore_d / 2)
    .extrude(length)
)
```

这里的间隙是直径差，数值用于演示尺寸联动。实际配合应根据工况、公差和加工要求确定。

## 功能与版本

仓库默认分支 `main` 提供 **v1.0.0 本地版**。在线演示由 Render 从 `cloud` 分支部署。要复现上图和完整的装配流程，请下载 `main`。

| 功能 | 在线演示 | 本地版 |
| --- | --- | --- |
| 手写脚本、编辑参数、旋转缩放、测量外形尺寸 | 支持 | 支持 |
| 零件库、渐开线直齿与斜齿轮、STEP / STL / Python 导出 | 支持 | 支持 |
| 分步装配、轴向偏移、实体干涉检查 | — | 支持，可手动建模 |
| AI 直接生成脚本 | 管理员配置后可用 | 自备 API 或本地模型 |
| 工程师方案、逐件生成、尺寸联动和装配检查 | — | 需 DeepSeek Flash |
| Windows 凭据管理器保存密钥 | — | 普通 Windows 本地模式 |

### 可复现的装配实验

在本地版点「分步装配」。先分别运行以下两个脚本，每次构建成功后点「分步装配 → 存为 A / 存为 B」。选 Z 轴、中心对齐、偏移 0，保持两个实体独立，点「检查并装配」。

**零件 A · 轴**

```python
import cadquery as cq
result = cq.Workplane("XY").circle(8).extrude(60)
```

**零件 B · 轴套**

```python
import cadquery as cq
result = cq.Workplane("XY").circle(16).circle(8.5).extrude(24)
```

轴径 16 mm、孔径 17 mm 时，两件之间有 0.5 mm 的单边间隙。将 B 的内圆半径从 8.5 改为 7，替换 B 后再次装配，应检测到约 **1,131 mm³** 的重叠体积。工作台按包围盒对齐，适用于轴线已经平行的零件。偏心孔、斜孔需另行定位。

## 本地安装

推荐 Windows 10/11、64 位 Python 3.12，以及开启 WebGL 的 Edge 或 Chrome。建模由 CadQuery 完成，无需安装 SolidWorks 或本地大模型。

1. 在仓库选择 **main → Code → Download ZIP**，完整解压到可写目录。
2. 双击 `Start.cmd`。首次启动会在项目内创建 `.venv` 并联网安装 `cadquery==2.8.0` 及其依赖。保持命令窗口开启。
3. 浏览器会自动打开 [本机工作台](http://127.0.0.1:8896/)。若页面未弹出，可手动打开该地址。

也可以在项目根目录用 PowerShell 逐行执行：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py --open
```

| 遇到的情况 | 处理方法 |
| --- | --- |
| 提示找不到 Python | 安装 Python 3.12 x64 和 Python Launcher，再重新运行启动脚本。 |
| 首次安装失败 | 检查网络后，在项目目录执行上面的 pip 命令查看错误。 |
| 页面显示连接中断 | 确认服务窗口仍在运行，重新启动后按 Ctrl + Enter。 |
| 看不到「工程师方案」 | 确认下载的是 main，使用普通 Start.cmd 启动，刷新本机页面。 |

## AI 建模（可选）

**工程师方案**：打开「AI 建模 → 工程师方案 → 配置 DeepSeek Flash 密钥」，填写自己的 API Key，点「应用设置」。可选择保存到当前用户的 Windows 凭据管理器，之后可在「密钥已保存 · 管理」里更换或删除。保存本身不会调用模型。

试着输入：“设计一根固定轴和一个同轴轴套，轴径 16 mm、长 60 mm，轴套外径 32 mm、长 24 mm，直径间隙 1 mm，两件沿 Z 轴居中，保持独立。”

- 先看方案里的指定尺寸、建议值和联动公式。结构不明确时，可以回答追问或提出修改。
- 点「确认方案并建模」后，工作台逐件请求脚本，在本机构建零件，按方案定位并检查外形和体积干涉。最后点「应用到工作台」载入完整脚本。
- 在同一方案中修改输入尺寸，已生成的脚本可以在本机重算。刷新会清除方案，需留存时先保存脚本。

**直接建模**：在模型设置中选择兼容接口，描述零件，查看生成的代码和实测尺寸后再应用。Windows 本机 Qwen 是可选项。仓库不附带模型权重和 Node 运行时，默认隐藏缺少运行环境的本机模型。若自行配置，将 Qwen3 权重放在 `llm/model.gguf`，在 `llm` 中安装 `node-win-x64` 和 `node-llama-cpp`，也可用 `MECH_LLM_DIR` 指向相同布局的目录。

使用在线模型会把需求、相关脚本或修复信息发给对应服务并按量计费。请自行配置密钥。AI 输出及干涉检查只用于辅助设计，孔深、配合公差和强度等需另行核实。

## 实现与测试

| 模块 | 实现 |
| --- | --- |
| 脚本与参数 | [app.js](static/app.js) 使用 CodeMirror 编辑脚本，将独立数值赋值映射为参数输入控件。 |
| 实体计算 | [server.py](server.py) 解析受限脚本，在独立进程中调用 CadQuery，生成实体、三角网格和边线。 |
| 三维显示 | [view.js](static/view.js) 用 Three.js 渲染，浏览器负责视角、缩放和交互。 |
| 设计与装配 | [engineer.py](engineer.py) 计算尺寸依赖并组合脚本，[assembly.js](static/assembly.js) 管理两个零件的定位和合并。 |

默认模式支持常用 CadQuery 语法子集。完整 Python 模式会以当前用户权限运行脚本，仅供本机运行自己信任的文件。公开部署使用受限模式，配置见 [部署说明](docs/deployment.md)。

### 测试与复现

安装完依赖后，可在项目根目录运行：

```powershell
.\.venv\Scripts\python.exe tests/verify.py
.\.venv\Scripts\python.exe tests/cloud_flash.py
.\.venv\Scripts\python.exe tests/assembly.py
```

第一组检查实体尺寸、体积、错误定位和建模进程恢复；第二组用模拟响应检查云端调用限额；第三组复算上文的轴和轴套，验证尺寸联动、STEP 装配和干涉体积。三组均无需真实 API Key。接口模拟通过不代表真实模型生成的每个零件都正确。
