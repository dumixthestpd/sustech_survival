# 紧急求助指引

`sustech_survival.emergency` 提供深圳南科大校区的离线指引，分为急救、火灾、警情和灾害。
每种情况包含三步指示、联系电话、来源，以及相关的 AED 或急救箱分布图。
模块不登录、不联网，不拨号也不获取位置。

```python
from sustech_survival import emergency
emergency.guides(category="disaster", language="zh")
emergency.guide("collapse", language="zh")
emergency.catalog()
emergency.asset_bytes("aed-map.jpg")
```

```console
sustech emergency list --category disaster --language zh
sustech emergency show medical --language zh
sustech emergency show earthquake --json
```

未知情况 ID 会明确报错。语言标签按基础语言识别，缺省回退英语；每次返回独立数据。
数据校验覆盖四类入口、翻译、来源引用、电话与 HTTPS 链接、三步完整性。

基础资料来自[南科手册](https://sustech.online/emergency/)，并交叉核对学校、政府及卫生部门资料。
原手册页面标注更新于2022年；每项资料的已知发布日期与本次核对日期分别记录。
重症先拨120，不能因等待校内电话而耽误急救；未确认的个人手机号和旧版盗窃金额标准未收录。

救援队的两张原始分布图作为历史资料保留，不能保证当前设备位置、可达性和用品库存。
来源版本、SHA256 和 CC BY-SA 4.0 署名见数据及 `resources/emergency/NOTICE.md`。
移动端应保留来源信息，离线显示指引；手机定位、权限、拨号等由原生客户端实现。
