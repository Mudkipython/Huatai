# Huatai · 午间选股实验

[六策略多目标训练、滚动对照与独立模拟账户](research/six.md)
[沪深主板五年滚动训练、频率对照与交易成本压力测试](research/board.md)
个人研究项目，与券商无关联。用梯度提升回归预测持有期毛收益，再按预测值排序。比较每天等权选前五、直接按午间涨幅选前五、等权持有全部候选。只读 CSV，不连接账户。

## 本地运行

Python 3.10 或 3.11。在项目目录运行以下命令。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python lab.py
python lab.py examples/noon.csv
```

打开 out/demo/index.html 看合成实验。模拟使用连续自然日、虚构代码和随机收益，仅用于检查程序。out/imported/index.html 展示导入结果。每次运行会覆盖对应目录的报告，请另存每日快照与盘前排名。

## 同花顺手动记录

1. 每个交易日 11:30 后记录全部候选。沪深主板、非 ST、涨幅至少 5%、现价低于涨停价。允许上午触板后回落。只纳入有有效涨停价的交易日。检查没有额外的利润门槛。
2. 按 examples/noon.csv 制作 data/noon.csv，保留历史行。示例按截图手录一只长飞光纤，日期按会话当天推定。代码保留六位，main 和 st 是当时的主板和风险警示标志。prev 为行情涨幅参考价，last、high、low、limit 为午间现价、上午最高、上午最低和涨停价，价格统一用未复权元。turnover 填百分数值如 1.97，volume_ratio 填量比。最后三列留空。
3. 运行 `python lab.py data/noon.csv --cost 15`，保存 out/imported/ranking.csv。gain_pct 是涨幅百分数，touched 表示触板，两个 rank 越小越靠前，score 为预测毛收益小数。历史不足时模型列留空。
4. 只在模拟盘观察。统一记录 13:05 入场与下一交易日 10:00 退出。为公平比较，对全池记录同口径可成交参考价，另记模拟盘实际成交。退出后一起补 entry、exit_date、exit。日期用 YYYY-MM-DD。无法成交或缺数据时三列留空，保留原行并单独记原因。重新运行查看 daily.csv，收益以小数表示。

## 评估边界

- 使用涨幅、最高涨幅、从高点回落、振幅、触板、换手率和量比。训练只用退出日期严格早于信号日的样本，累计至少 20 个不同退出日才开始逐日重训。这个门槛只为跑通流程。上游须保证午间快照与历史股票池真实完整。
- 模型同分时按涨幅再按代码排序。不足五只时全选。仅全池标签齐全的日期参与比较，缺失可能带来选择偏差。训练使用所有已知标签。未校验交易日历、成交时刻与跨日除权。
- 默认往返扣 15 基点（0.15%）是实验假设。结果是各期收益的算术平均，未模拟资金占用、整手、排队和延迟退出。没有接入历史行情、实盘交易或自动下单。
- data/ 和 out/ 默认忽略。后续可在 Render 静态站点仅发布 out/demo，真实数据先留在本地。

## 真实行情试验 · 2026 年下半年

[样本外结果与逐组移除指标实验](research/summary.md) · [逐日组合收益](research/daily.csv) · [抽样名单](research/sample.txt)

![四组复合净收益](research/returns.svg)

使用上面的虚拟环境并更新依赖后运行以下命令。下载缓存仅存本地，访问数据源时请遵守供应商条款。

```sh
python -m pip install -r requirements.txt
python sina.py
python daily.py
python minutes.py
```

- 新浪财经返回最近至多 1970 根 15 分钟线（本次观测）。[BaoStock](https://baostock.com/mainContent?file=pythonAPI.md) 提供对应的不复权日线和 ST 标记。日期固定在 2026-06-30 至 12-25，滚动窗口移出后需要原始缓存才能复算。另有独立的 `python fetch_bars.py sh.601869` 获取 2025 年五分钟线用于验证，未混入本次试验。
- 初始名单从新浪代码升序页面 4 起至深市创业板出现为止，按 sh60、sz00 和当前名称排除 ST 和退市标记，得到 3052 个代码，排序后种子 42 随机抽取 600 只。默认读取冻结名单。历史逐日还检查 isST、交易状态。存在存续和样本选择偏差，不代表整个主板。
- 每个上午要求 8 根线、结束于 11:30，按昨收和普通 10% 限幅四舍五入至分估算涨停价。未专门处理新股无涨跌幅限制期。基础模型使用午间涨幅、最高涨幅、相对最高价回撤、振幅、是否触板、按上日流通股本估算的换手率、上午成交量相对前五个有记录上午的比值。
- 指标按连续 15 分钟线计算。KDJ(9,3,3)、BOLL(20,2) 的标准化价格及带宽、RSI(14)、OBV 近 20 根变化除以同期成交量、威廉 %R(14，正值口径)、ATR(14) 除以现价、当日累计成交额/量计算的 VWAP 相对偏离、MACD(12,26,9) 的 DIF 和柱值除以现价。参数与软件默认值可能不同。
- 前 50 个交易日预热，之后逐日只使用退出日早于当天的已成交样本，目标为持有期毛收益。每次重训 40 棵深度 2 的梯度提升树，学习率 0.05，最小叶样本 10。按分数降序取前五，同分按代码升序，不足五只全选。无候选日跳过。每次移除一组指标并保持其余配置不变。
- 13:15 和次日 10:00 使用对应 15 分钟 K 线收盘价作近似。涨停不补位，跌停找当日下一根有量且收盘价高于跌停价的线，仍封死则保留 10:00 标记价。未模拟资金被占用。结果在 out/minutes/，signals.csv 含诊断，ranks.csv 含样本外模型分数及事后收益，daily.csv 的收益字段为小数、后缀 _fills 为模拟成交只数。用 research/plot.py 从归档 daily.csv 重绘图形。

<a id="seal"></a>
## 首次触及阈值与封板概率

[五组回测报告](research/seal.md) · [模型汇总](research/seal_metrics.csv) · [逐日净收益](research/seal_daily.csv)

使用上面的同一批缓存。macOS 上 LightGBM 和 XGBoost 需要 OpenMP 运行库。先更新 requirements.txt 中的依赖。

```sh
python seal.py
python seal_models.py
python seal_report.py
python -m unittest
```

- 600 只冻结样本。用 sh603222 日线日期作交易日历。先预热 50 日，每 5 个交易日重训，各组独立，只用测试块开始前的收盘标签。此前已在同一时期做过策略探索，不能视为全新独立验证。各组允许同股重叠。
- 5/7/8/9% 组按当日第一根最高价达到阈值的 15 分钟线，等该线结束才发信号，已经触板则跳过。下一根开盘价低于涨停且有量时模拟入场。并不保证能按阈值买入。queue 在首次触板线结束后挂涨停价，后续出现有量且最低价低于涨停价时按涨停价记入。两者都不使用 15:00 才出现的信号。没有逐笔队列，排队规则会偏向开板股票。
- 标签为当日收盘价等于普通主板估算涨停价，涵盖回封。特征包括日内时段、涨幅、开盘缺口、振幅、距高点回落、当前是否封板、当前线涨幅和成交额、相对前 16 根线的量和价格变化，以及上面的八类指标。过滤缺特征行。逻辑回归标准化，两个树模型各 60 轮、深度 3、学习率 0.05。集成取三者概率算术平均，未做额外校准。
- all 按时间先后、同刻代码升序。模型要求分数至少 0.5，同刻先取高分。每组每天最多 5 笔委托，每笔占 20%，未成交不补位。prior_rate 使用训练期封板比例。all 的预测指标沿用 prior_rate。AUC、AP 和 Brier 按全部测试信号计算，成交封板率分母仅为模拟成交数。减仓会影响复合收益。
- 次日第一根线的开盘价近似开盘退出，扣 15 bp 往返成本。缺开盘价按零净收益估值，跌停按开盘价标记，不保证可卖出。未处理特殊限幅、除权、排队顺序、延迟或最低佣金。原始事件和逐股分数保存在 out/seal/。旧版 research/limit_open.py 仅用于复核上一轮开盘与 10 点对比，需已有 out/minutes/ranks.csv。

<a id="compare"></a>
## 8% 信号的特征与模型对照

[结果表](research/compare.md) · [逐日收益](research/compare_daily.csv) · [指标及异常计数](research/compare_metrics.csv)

沿用上节缓存、成交假设和依赖。先跑 seal.py 与 seal_models.py，再依次执行以下命令。新浪滚动数据过期后需原始缓存才能精确重现。原始行情和逐股预测不入库。

```sh
python sector_snapshot.py
python factors.py
python compare.py
python evaluate_compare.py
python -m unittest
```

- 参考 [Limit-Up Sniper](https://github.com/guoyaohua/limit-up-sniper/blob/main/core/gene_calculator.py) 的历史封板与 Wilson 下界思路，以及 [Qlib](https://github.com/microsoft/qlib/blob/main/qlib/contrib/data/loader.py) 的量价因子设计，独立实现下列特征。未引入其交易接口，也未实现完整 Alpha158。
- V0 复跑原版 LightGBM，校验 963 个概率及 72 日组合收益。V1 加入最近至多 60 个有记录交易日的触板次数、Wilson 95% 下界、封板及炸板后的平均开盘涨幅（按次日昨收参考价计算）。不含当天收盘结果，允许使用当天已知开盘。历史从缓存起点积累，首日只有部分行情，测试信号历史触板次数中位数仅 3。
- V2 在 V1 上加入同期样本上涨占比、平均涨幅、涨停及炸板占比、离散度。V3 再加剔除自身的行业相对强度、上涨占比及同业数量。BaoStock 2026-06-29 快照覆盖 598/600，另外两只归入 unknown；无同行时将相对特征置零。V4 再加实体、上下影、5 根动量、20 根波动、相对量及价量相关性。市场仅指这批样本。数据可见时间假设为每根线结束，未加入行情延迟。
- HMM 在 V4 上增加两状态高斯隐马尔可夫模型对高均值状态的预测概率，每块仅在训练期拟合市场日收益与离散度，前向过滤至前一日。CatBoost 用 V4 加行业类别，Logit 用 V4 标准化特征，Blend 为两者与 V4 概率等权。
- Ridge、Lasso、ElasticNet 用 V4 特征直接预测扣费收益，标准化后惩罚系数依次为 100、0.001、0.001。TwoStage 按封板与否分别拟合岭回归，再用 V4 封板概率加权。LambdaMART 用同日同时刻的净收益分组排名，相关等级 0–4。所有收益训练标签要求退出日严格早于测试块首日，排除缺价。每五日重新训练。Hybrid 是看完首轮结果后的追加检查，仅保留 V0 已选且 TwoStage 预测净收益为正的委托，不补位。
- 门槛实验下 V0 收益最高。Hybrid 降低了交易频率及回撤，也减少了收益。取消门槛并统一到相同 172 个时刻后，两阶段模型累计 −2.98%，V0 为 −15.64%。按逐日差值比较，两阶段相对 V0 平均 +19.15 bp，五日分块重抽样 95% 区间 [−5.00, +42.92] bp，尚无稳健优势。缺失价按零收益记，跌停标记价不代表能成交。
- 8% 是根据同一时期此前的表现选出的，所有结果仅供继续研究。尚未进行独立跨期验证或模拟盘交易。当前仅 123 个交易日，没有逐笔委托簿或历史产业关系图，暂缓深度序列、图网络和强化学习实验。

<a id="five"></a>
## 五年五分钟线与冻结模型回溯

[冻结约定](research/frozen.md) · [年度报告](research/five.md) · [同起点与成本压力测试](research/five_stress.csv)

- 冻结提交 acc848b，来源版本 62b285c。保留 V0、TwoStage、Hybrid。源仓没有保存早期模型权重，且以 2026 年权重回测更早年份会泄漏。fixed 仅拟合 2022 年一次，rolling 在 2022 年前 50 个交易日预热后每五日重训。收益目标的退出日须严格早于拟合块，分类标签只需信号日早于拟合块。两种方案均不看开发重叠段来调参。
- 数据为 [CryUshio/ashare-market-base 固定快照](https://huggingface.co/datasets/CryUshio/ashare-market-base/tree/ff6c1057d6d1fa8e00f7122e999cb3be7f8b5f97/base)，2022–2026 五个年度文件对照 LFS SHA-256。未复权，省略零成交线。按年初 [BaoStock](https://baostock.com/mainContent?file=pythonAPI.md) 行业快照和历史 ST、昨收、交易日历对齐，未知类别标为 unknown。行业快照不覆盖全部新上市股票。
- 本次 BaoStock 并发日线请求中出现用户黑名单响应，已停止请求，没有继续重试。514 只日线来自 BaoStock，[其余 86 只](research/five_archive.txt) 来自同一公开归档的 daily、valuation 和 adj_factor。参考价用前收乘以前后复权因子比值，按分取整。与已有 514 只的 600247 个活跃记录对照，昨收差异 18 条，其余检查见 [对照表](research/five_refs.csv)。可能同源，不能作为独立行情认证。
- 五分钟线按结束时刻向上对齐 15 分钟，原生五分钟保留相同根数的窗口。首次最高价达到 8% 且未触板，下一根可用线开盘低于涨停才模拟买入。采用日线次日开盘作退出价，替代旧版第一根线开盘代理。[首价核对](research/five_open.csv) 与 [收盘核对](research/five_coverage.csv) 记录差异。封板标签用日线，盘中和股性特征用分钟线。空缺线可能推迟成交，不补零。次日缺价按零净收益，跌停开盘按标记价。未补偿分红送转，跨昨收参考价变化的持仓单列。忽略整手、最低收费、延迟和委托簿。
- 日收益按五个等额资金份额合计，空仓收益零。年度复合收益按信号日归属，最大回撤按每日持有期结束后的净值计算。2026-06-30 起为开发相关区间，任何退出日触及该区间的交易均不计入独立段。600 只名单事后选取，存续偏差仍在。独立仅指时间段隔离。五分钟与十五分钟可能是同一事件，不合并统计。
- five_stress.csv 中 all 使用全部独立段，common 限制两种训练方案均能覆盖的 841 日。保持订单和模型不变，仅重算 15/25/30 bp 成本。low_bp/high_bp 为日均组合净收益的五日循环分块 5000 次重抽样 95% 区间，未作多重校正。

使用项目根目录和上面的依赖。完整原始归档、逐股预测与训练缓存不入库。已有缓存时无需重新下载。缺少 BaoStock 权限时保留已有文件，勿反复请求，待服务提供方确认后再补。five_fetch.py 仅用于具备权限时的串行获取。

```sh
python five_bulk.py
# 已有 data/five 下的 calendar、industry、514 份 _d 和 sh603222_5 缓存时跳过下一行
python five_fetch.py
python five_refs.py
python five_stage.py
python five_features.py
python five_audit.py
python five_test.py 15
python five_test.py 5
python five_stress.py
python five_report.py
python -m unittest
```

## 隔夜模拟工作台

Render 首页仅展示模拟买卖与本地记录。用 `./paper/connect.command render` 打开，允许访问本机网络。每日一次评分，有候选时每 20 秒复查报价至 09:50。卖出提醒来自本浏览器记录，需自行核对交易日。历史统计用 `python site_data.py` 导出至 out/history.js。


## 私有每日模拟提示

[启动器](paper/connect.command) 通过本机 SSH 别名 cloudy 建立临时回环隧道。Mac 上运行 `./paper/connect.command` 打开私有工作台。发布新版静态页后可用 `./paper/connect.command render` 复用 Render 站点的本地记录。允许浏览器访问本机网络。仅在受信设备上运行，不转发带片段的启动链接。令牌从 SSH 读取，页面立即清除片段，仅在当前浏览器标签会话保存。按回车关闭隧道。两个站点的持仓不能互通，前端不向 API 上传交易。

- 参考 [easyquotation](https://github.com/shidenggui/easyquotation) 的多源报价组织、[Limit-Up Sniper](https://github.com/guoyaohua/limit-up-sniper) 的模拟验证和 [Qbot](https://github.com/UFund-Me/Qbot) 的界面分区。独立实现，无下单接口。腾讯 qt.gtimg.cn 快照和新浪 quotes.sina.cn K 线仅作私人研究，未确认长期服务、许可再分发或延迟保障。
- 启动后由用户级 systemd timer 按上海时间工作日 09:45:25 尝试。腾讯筛查冻结名单，新浪按首根已结束 15 分钟线复核。覆盖低于 95%、候选数据错误、报价失效或过涨停价均不提示买入。交易日历以报价时间作粗筛，节假日仍可能触发检查。首根涨幅最高达到 8% 且未触板，V0 分数至少 0.5 时最多展示首选一只。120 秒报价有效期，最晚 09:50 失效。无补单。行情松散同步，320 根窗口预热，开盘除权跳过。此模式与历史滚动重训、全天五仓不同，不能引用其收益作为验证。
- 初始静态模型用截至 2026-12-24 的 14321 个历史信号，后续需独立更新。估计的是收盘封板可能性。隔夜卖出提醒依据浏览器前日未平仓记录，下一交易日 09:35 人工确认，非模型择时。服务器休眠时会漏跑，未配置付费保活。无信号、断线或行情异常均跳过，保留实际未成交的仓位。
- 本地 `python -m paper.train`，将 out/five/v0.txt 和 v0.json 放到服务器 ~/huatai-paper 根目录，同时部署 paper、web、research/sample.txt 和 seal.py、minutes.py、daily.py、sina.py。Python 3.11 虚拟环境 .venv 按 paper/requirements.txt 安装。执行 `bash paper/setup.sh`，FastAPI 仅绑定 127.0.0.1:18461。用 `.venv/bin/python -m paper.scan --probe` 测试，不产生当天任务。state 保存私人诊断和每日快照，令牌文件仅限用户读取。可通过 `systemctl --user disable --now huatai-scan.timer huatai-api.service` 停用。令牌轮换后重启服务。

### 手机访问
打开 https://huatai-overnight.onrender.com 输入私人密码。锁定或刷新后需重新输入。模拟成交记录仍为本设备本浏览器的明文 localStorage，不上传、不跨设备。仅使用受信设备。
Instabox 工作日北京时间 09:31 至 09:50 主动发布，Render 免费 Node 服务仅缓存 45 秒 AES-GCM 密文，手机每 15 秒尝试刷新，模型仍仅 09:45 一次。休眠、网络、节假日或时间偏差可能导致无信号，过期跳过。
部署者使用两个独立的随机 18 字节 base64url 无填充字符串（文件无换行，权限 600），放在 state/mobile 和 state/publish。令 H 为 SHA-256 小写 hex，Render relay 配置 READ_HASH=H(H("read:"+mobile))、WRITE_HASH=H(publish)，前端仅嵌入 READ_HASH。更换密钥需同步更新三端。安装 paper/requirements.txt 后运行 bash paper/mobile.sh。不在 Git 中存储密码。

### 盘中练习（替代旧版 09:50 后停止的安排）
09:50–11:30、13:00–14:55 运行独立规则，每约三分钟扫描固定 600 股与 paper/watch.txt 补充观察名单的并集。非 ST 主板现价涨幅至少 5% 且低于涨停价，按扫描涨幅降序复核前五只，显示首个仍符合者，触板回落单列标识。每约 15 秒复核，源报价容许最多 120 秒延迟。规则未经回测，与 V0 分开。早盘 V0 和隔夜退出安排不变。

候选排行更新：两个时段均复核入围前 60 只，最多显示 10 只。早盘按 V0 封板分排序，盘中按最新涨幅排序，不混用分数。可切换距涨停或日高回落排序，序号保留原始排名。多候选仅供比较，每日模拟一笔的练习约定不变。

### 持仓估值
参考 [富途持仓字段](https://support.futunn.com/topic122)。北京时间工作日每约三分钟上传加密行情快照至 /quotes，独立于交易信号。浏览器本地按分计算，按每笔完整买卖记录汇总，已卖出按卖价结算，当日盈亏以昨收或当日买价为基准。无对应报价不估算，缓存仅供参考。验证命令 node test_portfolio.cjs。

### 现行线上范围（替代上文固定名单）
paper/universe.py 按新浪 hs_a 总数分页取当日名单，校验唯一数后取 sh60、sz00。工作日上海时间 09:05、09:21 和盘中定时刷新。持仓估值与筛选共用腾讯全主板快照，交易时段约每分钟扫描；09:31 起每约 15 秒复核全部入围，显示前 10。09:45–09:50 换用 V0 加筛，入围仍需非 ST、涨幅至少 5%、现价低于涨停价及标准涨停价校验。无当日名单、快照超时或有效覆盖不足 95% 暂停。回测固定样本和训练权重不变，历史表现不代表扩容后的结果。
