# MechCAD 工作台 · 建模稳定版

Windows 请解压整个目录，双击 Start.cmd，保持窗口开启。浏览器地址为 http://127.0.0.1:8876/ 。推荐 Python 3.12 x64 和 Edge 或 Chrome。首次在新电脑上启动会联网安装 CadQuery 2.8.0，三维渲染和代码编辑器的静态资源随包提供。直接双击网页文件无法启动建模服务。

## 编辑和保存

打开即为空白项目。可以在左侧直接输入代码，或点「插入建模代码」后修改选中的长度。Ctrl + Enter 立即运行。用「零件库」打开示例，「参数」修改数值，「脚本」查看对应代码。示例使用毫米，角度用度，计数用整数。自定义脚本中单独一行的数值赋值会显示在参数面板。

```python
import cadquery as cq
diameter = 32
height = 15
part = cq.Workplane("XY").circle(diameter / 2).extrude(height)
show_object(part)
```

草稿和命名快照存于当前浏览器和端口。点顶部项目名恢复草稿或保存快照。Ctrl + S 打开保存窗口。迁移电脑或交给其他 AI 时请导出 .py 并附上所需 STEP。新建、刷新或切换端口后可从原地址的项目菜单找回草稿。参数不合法时保留上次成功结果，修改后重新计算。连接中断自动重试两次，服务关闭时重新启动 Start.cmd，再点击运行。

## 脚本范围

默认使用受限的 Python 语法解释器。支持 Workplane 链式调用、数值赋值和比较、部分 math 运算、列表、元组、range 循环。输出优先采用 show_object，其次是 result，最后尝试最近的工作平面。完整方法见 server.py 的 METHODS。复杂几何计算有 40 秒超时，曲线和齿轮比简单几何体耗时更长。渐开线示例采用折线采样和简化齿根，仅供几何演示。

Start-Trusted.cmd 使用本机 Python 执行官方 CQGI，端口 8793，默认手动运行。它拥有当前用户权限，仅用于自己信任的脚本。

## 给接手项目的 AI

先阅读 static/app.js 的编辑与请求逻辑、static/parts.js 的参数脚本和 server.py 的 model、worker、run。static/view.js 负责三维渲染。examples 包含可独立阅读的 10 份建模脚本，以 parts.js 为零件库来源。当前工作台隐藏 AI，旧接口的代码随源文件保留。大模型权重、虚拟环境、密钥和用户草稿均未打包。

在项目根目录运行 python tests/stable.py 8876 复测浏览器流程，需安装 playwright 和 Edge。运行 python tests/check-restart.py . 可验证子进程退出后的重建。浏览器测试会主动中断 4 个网络请求。测试范围见 TEST-REPORT.txt。
