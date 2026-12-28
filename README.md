# MechCAD 工作台

[打开在线工作台](https://mechcad-workbench.onrender.com/) · Render 从 `cloud` 分支部署，使用仓库根目录的 Dockerfile。

云端支持受限的 CadQuery 脚本、尺寸修改和模型导出。草稿保存在当前浏览器。云端关闭完整 Python 执行和自定义模型接口。

## Render 上的 DeepSeek Flash

在服务的 Environment 中添加 `DEEPSEEK_API_KEY` 并重新部署即可显示 AI 建模。只在服务端填写密钥。请求会将描述和选择修改的脚本发送到 DeepSeek，云端固定使用 deepseek-flash，每次最多输出 3000 tokens。

默认每个公网 IP 每天 10 次，全站每天 50 次。可通过 `AI_DAILY_LIMIT` 和 `AI_SITE_DAILY_LIMIT` 修改。设置 `AI_ACCESS_CODES` 后，仅允许使用邀请码调用，多个独立随机码以英文逗号分隔，每人分配一个，改按码计数。手动编辑、预览和导出不占次数。

每次发起模型请求前扣一次，失败也计数。按北京时间零点重置。计数保存在单个服务进程内，Render 重启、休眠后重新启动或重新部署会清零。该限制适用于小范围试用。

## 本机 AI 试用说明

双击桌面「MechCAD 本地AI版」，或在当前项目位置双击 Start.cmd。空白页打开右上角「AI 建模」，填写零件描述并生成脚本。用 Shift + Enter 换行。检查代码和尺寸，点击「应用到工作台」即可编辑参数。继续修改时勾选「修改当前脚本」，使用编辑器中的脚本作为上下文。若生成期间编辑了项目，请按新脚本再次生成。

依赖当前电脑项目目录下的 work/llm 和 work/env。模型在本机运行，提示词由本机 Qwen3 处理。换电脑时须单独准备模型及 Node 运行环境。此功能适用于默认本机模式。自动检查包含实体构建和针对部分简单轴套描述的尺寸、体积检查。复杂特征需人工核对。
## 本机启动

Windows 请解压整个目录，双击 Start.cmd，保持窗口开启。浏览器地址为 http://127.0.0.1:8896/ 。推荐 Python 3.12 x64 和 Edge 或 Chrome。首次在新电脑上启动会联网安装 CadQuery 2.8.0，三维渲染和代码编辑器的静态资源随包提供。直接双击网页文件无法启动建模服务。

## 编辑和保存

打开即为空白项目。可以在左侧直接输入代码，或点「插入建模代码」后修改选中的长度。Ctrl + Enter 立即运行。用「零件库」打开示例，「参数」修改数值，「脚本」查看对应代码。示例使用毫米，角度用度，计数用整数。自定义脚本中单独一行的数值赋值会显示在参数面板。

```python
import cadquery as cq
diameter = 32
height = 15
part = cq.Workplane("XY").circle(diameter / 2).extrude(height)
show_object(part)
```

草稿和命名快照存于当前浏览器和端口。点顶部项目名恢复草稿或保存快照。Ctrl + S 打开保存窗口。迁移电脑或交给其他 AI 时请导出 .py 并附上所需 STEP。新建、刷新或切换端口后可从原地址的项目菜单找回草稿。参数不合法时保留上次成功结果，修改后重新计算，错误面板会提供「重新运行 / 重新连接并运行」按钮。连接中断自动重试两次，服务关闭时重新启动 Start.cmd，再点运行或错误面板按钮。

## 脚本范围

默认使用受限的 Python 语法解释器，所有报错都会标注具体代码行。支持：

- 数值、布尔、字符串、列表、元组、字典、集合；变量赋值、链式比较、元组解包、多目标赋值、增量赋值（`+=` 等）、切片（含步长）
- 四则运算、整除 `//`、取模 `%`、乘方；`and / or / not`、`in / not in / is`；三元表达式
- `if / elif / else`、`for`（range 与任意可迭代对象）、`while`、`break / continue / pass`
- 列表、集合、字典推导式（可多生成器、带条件）
- `def` 函数（含闭包、默认参数、`*args / **kwargs`）与 `lambda`
- 内置函数：`min max round abs int float bool len sum range tuple list str set dict sorted any all reversed enumerate zip isinstance`
- `import math` 与 `from math import ...`，覆盖 sin cos tan asin acos atan atan2 sqrt radians degrees hypot ceil floor exp log log10 fmod pow sinh cosh tanh 等；`from cadquery.vis import show/show_object`
- cq 模块基础类：`Workplane Plane Vector Location Solid Assembly Compound Color Shape`

Workplane 方法见 server.py 的 METHODS，除原有的草图、拉伸、旋转、放样、扫掠、孔系、阵列、倒角、抽壳、布尔、分割等外，新增 `rotateAboutCenter offset2D toPending all val vals first size clean combine located text eachpoint each`。复杂几何计算有 40 秒超时，曲线和齿轮比简单几何体耗时更长。渐开线示例采用折线采样和简化齿根，仅供几何演示。

Start-Trusted.cmd 使用本机 Python 执行官方 CQGI，端口 8793，默认手动运行。它拥有当前用户权限，仅用于自己信任的脚本。

## 给接手项目的 AI

先阅读 static/app.js 的编辑与请求逻辑、static/parts.js 的参数脚本和 server.py 的 model、worker、run。static/view.js 负责三维渲染。examples 包含可独立阅读的 10 份建模脚本，以 parts.js 为零件库来源。当前工作台隐藏 AI，旧接口的代码随源文件保留。大模型权重、虚拟环境、密钥和用户草稿均未打包。

测试入口：

- `python tests/verify.py`：后端级 33 项，核对包围盒、孔数体积、新语法、错误行号、CQGI、超时与进程重启
- `python tests/stable.py 8896`：原浏览器流程（54 个参数逐项修改恢复、断连注入、导出），需安装 playwright 和 Edge
- `python tests/stable2.py 8896`：浏览器竞态，快速连续输入、多参数同改、非法尺寸、断连恢复
- `python tests/check-restart.py .`：子进程退出后的重建

浏览器测试会主动中断网络请求。测试范围见 TEST-REPORT.txt。

