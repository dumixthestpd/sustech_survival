# 紧急求助指引

`sustech_survival.emergency` 提供深圳南科大校区的离线指引，分为急救、火灾、警情、灾害和校园事务。
每种情况包含三步指示、联系电话、来源，以及相关的 AED 或急救箱分布图。
模块不登录、不联网，不拨号也不获取位置。

另提供29种情景的单步阅读流程，包括手册19类主题及宿舍、设施情景。
`emergency.reading("snake_bite", language="zh")` 返回阅读页、选择项和明确的下一页目标；
`emergency.speech("snake_bite", "ambulance", place="学生宿舍12栋2楼", language="zh")`
生成可照读的话术。未知地址会如实说明，不默认在校内，也不把经纬度当地址。
`sustech emergency show snake_bite --reading -l zh` 可离线检查实际流程。
新阅读页提供中英文，俄文缺译时回退英语。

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
阅读流程额外校验分支目标、电话职责、话术变量及手册主题覆盖；宿舍分类交叉列出火灾等紧急情况。
看见蛇与被蛇咬伤分别处理。严重伤病先联系120，校内联络与宿管接应不能替代急救调度。

基础资料来自[南科手册](https://sustech.online/emergency/)，并交叉核对学校、政府及卫生部门资料。
原手册页面标注更新于2022年；每项资料的已知发布日期与本次核对日期分别记录。
重症先拨120，不能因等待校内电话而耽误急救；未确认的个人手机号和旧版盗窃金额标准未收录。

救援队的两张原始分布图作为历史资料保留，不能保证当前设备位置、可达性和用品库存。
来源版本、SHA256 和 CC BY-SA 4.0 署名见数据及 `resources/emergency/NOTICE.md`。
移动端应保留来源信息，离线显示指引；手机定位、权限、拨号等由原生客户端实现。

流程包含88个阅读页；`choices` 用于必须观察后才能确认的分支，`calls` 是按条件标注的电话操作。
`emergency.advance(target, previous=visit, decision=choice, language="zh")` 返回新阅读状态，
保留病情恶化前的原因和已填写信息；客户端保存前一状态即可准确返回。`speech` 可接收
`page="shelter"` 或 `observation=visit["incident"]`，不把被困、已上岸等已确认情况说成未知。
例如被玻璃划伤后失去反应，转入复苏指引仍会报告出血原因、当前呼吸状态及已填的伤情。
页面中提到的120、119、110必须有对应操作，校验会拒绝缺失的电话；校园协调只交给旁人
用另一部手机联系，不能替换正在进行的急救通话。

`emergency.map_html("aed")` 输出离线地图 HTML，用已校验区域遮住历史海报中的旧电话，
保留地图、原署名和未修改的 JPEG。客户端需提供单手缩放，并继续标明设备分布属于历史资料。
