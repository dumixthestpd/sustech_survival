# 图书馆预约

本页尚未翻译。最新内容请参阅[英文版](/lib-booking/)。

This page is not yet translated to Chinese. See the [English version](/lib-booking/) for current content.

要贡献翻译，请直接编辑本文件并提交 PR。
To contribute a translation, edit this file and open a PR.

## 提前预约日期与未来空闲

讨论间的本地规则按校内日期判断最多提前两天，不再把它解释为连续48小时；后天较晚的时段仍可
通过检查。有时区的参数先换算为北京时间，无时区参数按校内时间解释。预约时长、共同申请人数和
取消时间限制继续生效，最终是否成功由服务器决定。

`room_schedule(dev_id, day, lab_id=...)` 读取指定日期的官方预约日历；
`interval_availability(..., begin=..., end=...)` 检查完整时间段的开放时段与预约冲突。日历信息不完整
时返回未知，不使用“当前空闲”推断未来空闲。研讨间使用独立的官方 `reserve/researchRoom` 接口。
图书馆预约客户端不预设必须连接校园网。
