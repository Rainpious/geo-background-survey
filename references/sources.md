# 按坐标找原件

先读目标 GeoJSON 的四至和坐标系，转为适合当地目录的地名、外文名及图幅索引。查本国地质调查机构、地方政府、地学资料馆和原始出版者。地名可能跨图幅或同名，记录图号、比例尺、馆藏号、版本、图幅四至和目标相交关系。多幅覆盖取所有相关幅。找齐地质图、说明书、图例及矢量数据四种对象的取得状态。

| 要查什么 | 可起步的入口 | 回到什么证据 |
|---|---|---|
| 中国区域地质、图幅及历次勘查 | [全国地质资料馆](https://www.ngac.org.cn/)、[地质云](https://geocloud.cgs.gov.cn/)、所在省地质资料馆；地图索引从[全国地理信息资源目录服务系统](https://www.webmap.cn/)进入 | 查「图幅号＋区域地质调查报告／图／说明书」，同时搜邻幅及旧幅名。保留实际目录响应、原图图廓和图例。调阅失败记入口、时间、返回和馆藏号。 |
| 国外区域填图与邻矿 | 所在国地调机构、档案馆及大学。美国可从 [USGS 地质图目录](https://ngmdb.usgs.gov/ngmdb/ngmdb_home.html) 和 [USGS 出版物](https://pubs.usgs.gov/) 按坐标、图幅查 | 用出版页追纸图、说明书、GIS、元数据；实查投影、图层字段及命中图斑。其他国家用当地语地名加 geologic map / explanatory notes 或当地等义词。 |
| 矿权、身份、历史工程 | 所在辖区主管部门矿业权登记、许可公告、矿产规划、环评公示、勘查成果馆藏和上市披露的原始技术报告 | 组合矿名、曾用名、证号、持证人和矿段名。找带年月的登记页、坐标附表及扣除区、图件和工程表；相邻矿段要有单独来源。地名点不能给出村界。 |
| 物探、化探、水文论文 | [国家地球系统科学数据中心](https://www.geodata.cn/)、原调查单位、区域物化探报告、原刊 DOI 与 Supplementary material、公开数据仓储。结合图幅加「水系沉积物／全岩主微量／磁化率／天然剩磁／ground magnetics／stream sediment」 | 索取样号、坐标、岩性或介质、检测项目及原值。沿水文和化探论文查地质简图、异常图、采样附表和脚注。文中采样位置若从图上估读，给出误差。 |
| 区域磁场、水系 | [NOAA EMAG2](https://www.ncei.noaa.gov/products/earth-magnetic-model-anomaly-grid-2)、[HydroSHEDS 流向和累积量](https://www.hydrosheds.org/products/hydrosheds)，优先取当地分辨率更合适的原始调查 | 核对波段、单位、格距、参考高度与有效像元。流向查原产品编码，追踪真实汇入目标的格子，分别列区内和外部上游的分母。 |
| 地形、地表、道路与地名 | [Copernicus DEM](https://registry.opendata.aws/copernicus-dem/)、[Copernicus Browser](https://browser.dataspace.copernicus.eu/)、[ESA WorldCover](https://esa-worldcover.org/en)、[OpenStreetMap](https://www.openstreetmap.org/) 和地方交通资料 | 保存数值 DEM、景号、日期、云影/分类、道路几何和地名要素号。记录原像元尺寸、采集日期、处理范围。许可证、桥涵和道路通行条件另找有时效的来源。 |

资料登记用原始出处和取得日期。对每份原件，可用系统校验工具计算 SHA-256，或用包内 `python tools/source_record.py --help` 登记。收下 PDF 时打开正文和对应页，遇到扫描表核对小数点、经纬顺序、内外环和表头。200 HTTP 响应可能只是登录页；下载文件能打开、图件和表能支撑对应问题后才登记为已读。保留原处的授权及署名。

先以区域地层、侵入体、断裂、邻矿工程和本区直接观测填回答最重要的几问。重要缺件应尝试更换图号、机构、旧矿名、摘要引文或原刊附录追索一次可行替代。登记在登录、订单或馆藏调阅环节的材料，列明取得哪份图、哪一张表才能改变哪项判断。各国资料公开程度不同；地质调查可使用同等权威的本国入口。

