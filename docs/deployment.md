# 云端部署

[打开在线工作台](https://mechcad-workbench.onrender.com/) · Render 从 `cloud` 分支部署，使用仓库根目录的 Dockerfile。

云端支持受限的 CadQuery 脚本、尺寸修改和模型导出。草稿保存在当前浏览器。云端关闭完整 Python 执行和自定义模型接口。

## Render 上的 DeepSeek Flash

在服务的 Environment 中添加 `DEEPSEEK_API_KEY` 并重新部署即可显示 AI 建模。只在服务端填写密钥。请求会将描述和选择修改的脚本发送到 DeepSeek，云端固定使用 deepseek-flash，每次最多输出 3000 tokens。

默认每个公网 IP 每天 10 次，全站每天 50 次。可通过 `AI_DAILY_LIMIT` 和 `AI_SITE_DAILY_LIMIT` 修改。设置 `AI_ACCESS_CODES` 后，仅允许使用邀请码调用，多个独立随机码以英文逗号分隔，每人分配一个，改按码计数。手动编辑、预览和导出不占次数。

每次发起模型请求前扣一次，失败也计数。按北京时间零点重置。计数保存在单个服务进程内，Render 重启、休眠后重新启动或重新部署会清零。该限制适用于小范围试用。
