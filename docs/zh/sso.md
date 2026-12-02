# 单点登录

CAS 返回 HTTP200 登录表单，表示登录尚未完成，不能据此认定密码错误。
客户端区分明确的账号密码拒绝、交互验证和请求限流；隐藏内容、脚本及整页
HTML 不会作为错误提示显示。5xx 或连接故障也不表示密码错误。
交换票据后，仍须由目标服务的会话确认实际登录状态。

本页尚未翻译。最新内容请参阅[英文版](/sso/)。

This page is not yet translated to Chinese. See the [English version](/sso/) for current content.

要贡献翻译，请直接编辑本文件并提交 PR。
To contribute a translation, edit this file and open a PR.
