# 上下文

本页尚未翻译。最新内容请参阅[英文版](/context/)。

This page is not yet translated to Chinese. See the [English version](/context/) for current content.

要贡献翻译，请直接编辑本文件并提交 PR。
To contribute a translation, edit this file and open a PR.

## 下次考试与下次上课

`fetch_next_exam(now=...)` 和 `Context(dt=...).next_exam` 会跳过已经结束的考试，同日考试按开始时间
排序；正在进行的考试仍可返回。优先使用 TIS 明确给出的考试时间，支持横线、波浪线等分隔形式。
缺少开始或结束时间时，分别尝试有效的考试节次；结束时间仍未知则保留到校内日期结束。日期未知的
记录排在有效日期之后。课表仍只使用明确有效的考试时段，不会把这里的选择回退当成真实考试时间。

`course_when(query, "next", now=...)` 跳过已结束的课程，保留正在上课的课程；末节时间未知时保留
到当天结束。无时区的参数按校内时间解释，有时区的参数换算为北京时间。`last` 的日期筛选保持不变。
评教状态与课程节次读取复用已验证的 TIS 会话，不会提交评教或选课。
