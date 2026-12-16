# 时尚风格分类：文献、体系与公开数据集

2026-12-16 · Smart-Robe 研究笔记（代码与原始结果见 `research/`）

## 结论摘要

建议用“风格标签权重 + 连续风格维度”两层来描述一个人，而不是给 TA 贴一个类别。人文研究、形象咨询和计算机视觉三方面的文献都支持这种做法，公开数据也足够做出可量化的实验。

- **风格体系：** 16 个风格标签（以 FashionStyle14 为骨架，补上极简、运动等中国用户常用的风格），再加 5 条连续维度（曲直、量感、动静、色彩软硬、正式度）。
- **个人风格 = 加权和：** 每张图得到一组风格概率和维度坐标，再按数据来源（买过 > 收藏）和时间远近加权求和。结果是“街头 38%、极简 27%…”加上一组坐标，不是“非 A 即 B”。
- **验证数据：** FashionStyle14 训练和测试单图风格识别；Amazon Reviews 2023 服装类有多品牌的真实用户、商品图和时间，用来验证“用历史数据能否认出一个人的偏好”，并算出 2014–2023 年的风格趋势（结果见下文“实验结果”）。
- **想要的 vs 已有的：** 分别计算“收藏/想买”和“拥有/常穿”两份风格画像，比较差距，并检查想买的东西是否和衣橱里的重复。

## 时尚人文与形象咨询：风格是“混合”出来的

人文研究和实务界的共识是：一个人的风格是多种风格的组合，而不是单一类别。这直接支持“多标签加权”的做法。

- **亚文化与“风格超市”。** [Hebdige《Subculture: The Meaning of Style》（1979）](https://www.encyclopedia.com/fashion/encyclopedias-almanacs-transcripts-and-maps/street-style)把风格看作群体身份的符号。[Ted Polhemus](https://www.encyclopedia.com/fashion/encyclopedias-almanacs-transcripts-and-maps/street-style)在《Streetstyle》（1994）和《Style Surfing》（1996）中进一步提出，后现代消费者从“风格超市”里挑选元素，把衣服当作“形容词”来拼出个人风格。这是“个人风格 = 多种风格加权组合”最直接的理论依据。
- **西方形象咨询的“风格本质”。** [七种风格本质](https://www.glam.com/1291279/7-style-essences-explained-impact-sartorial-choices)（Dramatic、Gamine、Natural、Classic、Romantic、Ingenue、Ethereal）源于 1930 年代 Belle Northrup 的阴阳体系，后由 John Kitchener、Harriet McJimsey、David Kibbe 发展。实务中明确鼓励把两种以上本质融合，等于承认人是混合型。
- **亚洲形象风格体系（中日韩常见）。** 用三个连续维度诊断：[量感（大/中/小）、轮廓（曲/中/直）、比例（动/中/静）](https://www.thenewslens.com/article/253017)，组合出少女、少年、创意、优雅、自然、古典、异域、浪漫、戏剧九种风格。每个维度都有“中间型”，本质上是一个连续坐标系，人落在坐标上，而不是落进格子里。
- **色彩意象尺度。** Kobayashi（1995）的色彩意象尺度用“暖—冷”和“软—硬”两个轴安放 180 个形容词。[Ma 等（AAAI 2017）](https://hcsi.cs.tsinghua.edu.cn/Paper/Paper17/AAAI17-YIHUI.pdf)把它改造成“时尚语义空间”，放入 527 个服装风格词，用于描述秀场造型。

**对项目的启发：** 风格可以有两种表达，一是若干风格标签各占多少比例，二是在几条连续维度上的坐标。两者都不是“非 A 即 B”。

## 计算机视觉：从单一标签走向风格混合

早期研究把风格当作单一类别来分类，近年的研究越来越多地把一张图或一个人表示为多种风格的混合，并开始研究风格随时间的变化。

| 研究 | 风格怎么表示 | 数据 | 关键结果 |
| --- | --- | --- | --- |
| [Hipster Wars](https://acberg.com/papers/hipster_eccv14.pdf)（Kiapour 等，ECCV 2014） | 5 种风格（bohemian、goth、hipster、pinup、preppy），每张图有**连续的风格强度分数** | 1,893 张全身照；1,702 名玩家两两比较，TrueSkill 算分 | 两两比较比直接打 1–10 分稳定得多；风格强弱是连续的 |
| [What Makes a Style / FashionStyle14](https://openaccess.thecvf.com/content_ICCV_2017_workshops/papers/w32/Takagi_What_Makes_a_ICCV_2017_paper.pdf)（Takagi 等，ICCV Workshops 2017） | 14 类单标签，由专家选定 | 13,126 张，每类约 1,000 张 | ResNet50 准确率 0.72；懂时尚的人 0.82，不懂的人 0.62 |
| [Learning the Latent "Look"](https://vision.cs.utexas.edu/projects/StyleEmbedding)（Hsiao & Grauman，ICCV 2017） | 主题模型：**每套穿搭是若干风格的混合**，不需要风格标签 | 10 万张以上 | 风格可以从数据中自动发现 |
| [Fashion Forward](https://openaccess.thecvf.com/content_ICCV_2017/papers/Al-Halah_Fashion_Forward_Forecasting_ICCV_2017_paper.pdf)（Al-Halah 等，ICCV 2017） | 对 1,000 个视觉属性做非负矩阵分解，**每张图是 30 种风格的混合** | 约 8 万件亚马逊商品，2008–2013 年购买记录 | 用指数平滑预测各风格下一年的流行度，误差约 3–7% |
| [Fashion Semantic Space](https://hcsi.cs.tsinghua.edu.cn/Paper/Paper17/AAAI17-YIHUI.pdf)（Ma 等，AAAI 2017） | **连续二维坐标**：暖—冷、软—硬，放入 527 个风格词 | 32,133 张 Vogue 秀场图，550 个品牌 | 把服装特征回归到语义坐标上 |
| [StreetStyle](https://ar5iv.arxiv.org/html/1706.01869)（Matzen 等，2017） | 12 个服装属性 + 400 个视觉聚类 | 27K 张标注图；分析 2013–2016 年约 1,450 万张 Instagram 人像 | 按城市和周统计属性趋势 |
| [Fashionpedia-Taste](https://ar5iv.labs.arxiv.org/html/2305.02307)（2023） | 解释**为什么**喜欢：局部属性、注意区域、文字说明 | 100 名受试者对约 1,500 件连衣裙做了 1 万次喜欢/不喜欢 | 两个人可能因为完全不同的原因喜欢同一件衣服 |
| [H&M 消费者审美](https://arxiv.org/pdf/2405.10498)（2024） | CLIP 微调出 64 维审美向量，消费者是两类偏好的混合 | H&M 3,179 万笔交易，2018–2020 年 | 消费者之间的替代关系更多由视觉风格决定，而不是价格档位 |

这几项研究共同说明：风格是连续的、可以混合的，而且可以从购买或浏览数据中学到。

## 风格分类体系对比与建议

现有体系各有长处：FashionStyle14 有训练数据，形象咨询体系有连续维度，但没有一个同时满足“有数据、贴合中国用户、能表达混合”。建议把两者合成一套两层体系。

| 体系 | 类别 | 是连续的吗 | 有公开训练数据吗 | 适合本项目的地方 |
| --- | --- | --- | --- | --- |
| [FashionStyle14](https://openaccess.thecvf.com/content_ICCV_2017_workshops/papers/w32/Takagi_What_Makes_a_ICCV_2017_paper.pdf) | 14 类：conservative、dressy、ethnic、fairy、feminine、gal、girlish、casual、lolita、mode、natural、retro、rock、street | 否（单标签） | 有，13,126 张 | 可以直接训练和测准确率；偏日系，缺少极简、运动 |
| [Hipster Wars](https://acberg.com/papers/hipster_eccv14.pdf) | 5 类欧美亚文化风格 | 是（风格强度） | 有，1,893 张 | 证明“风格强度”可量化 |
| [七种风格本质](https://www.glam.com/1291279/7-style-essences-explained-impact-sartorial-choices) | Dramatic、Gamine、Natural、Classic、Romantic、Ingenue、Ethereal | 允许融合 | 无 | 形象咨询常用，强调个人可以是混合型 |
| [亚洲形象风格体系](https://www.thenewslens.com/article/253017) | 9 种：少女、少年、创意、优雅、自然、古典、异域、浪漫、戏剧 | 是（量感、曲直、动静三轴，各有中间型） | 无 | 维度思路最适合“加权”；原本诊断的是人的长相，需要改成诊断衣服 |
| [时尚语义空间](https://hcsi.cs.tsinghua.edu.cn/Paper/Paper17/AAAI17-YIHUI.pdf) | 527 个风格词放在二维平面上 | 是（暖冷、软硬） | 论文数据未公开 | 色彩与质感维度的理论依据 |

**建议的两层体系**

第一层：风格标签（输出每个标签的权重，总和为 100%）。

| 标签 | 中文 | 对应 FashionStyle14 | 训练方式 |
| --- | --- | --- | --- |
| Minimal | 极简 | 无 | CLIP 零样本，后续补数据 |
| Classic | 经典 | conservative | 有监督 |
| Clean casual | 通勤休闲 | casual (kireime) | 有监督 |
| Street | 街头 | street | 有监督 |
| Sporty | 运动 | 无 | CLIP 零样本 |
| Natural | 自然 | natural | 有监督 |
| Feminine | 温柔 | feminine | 有监督 |
| Sweet | 甜美 | girlish | 有监督 |
| Dreamy | 梦幻 | fairy | 有监督 |
| Elegant | 优雅 | dressy | 有监督 |
| Retro | 复古 | retro | 有监督 |
| Edgy | 酷感 | rock | 有监督 |
| Glam | 性感张扬 | gal | 有监督 |
| Avant-garde | 前卫 | mode | 有监督 |
| Ethnic | 民族 | ethnic | 有监督 |
| Lolita | 洛丽塔 | lolita | 有监督 |

第二层：连续维度（每个维度一个 -1 到 +1 的坐标）。

| 维度 | 两端 | 来源 |
| --- | --- | --- |
| 曲直 | 曲线柔和 ↔ 直线利落 | 亚洲形象风格体系 |
| 量感 | 轻盈精致 ↔ 大气厚重 | 亚洲形象风格体系 |
| 动静 | 安静克制 ↔ 张扬有冲击力 | 亚洲形象风格体系 |
| 色彩软硬 | 柔和低饱和 ↔ 浓烈高对比 | Kobayashi 色彩意象尺度 |
| 正式度 | 休闲 ↔ 正式 | 现有 App 已有 |

维度不需要额外标注：用 CLIP 计算图片与两端文字描述的相似度之差，就能得到坐标（“语义轴”方法）。

## 一个人的风格如何加权得出

每张图先得到一组软分数，再加权汇总成个人画像。这样一个人永远是“多种风格各占多少”，而不是被分进某一类。

**第一步：每张图的软分数。** 对第 i 张图，模型输出 16 个风格的概率 p\_i（加起来为 1）和 5 个维度坐标 x\_i。概率来自在 CLIP 特征上训练的分类器；没有训练数据的标签（极简、运动）用 CLIP 零样本补上。

**第二步：每张图的权重。** 权重由数据来源和时间决定，越像真实选择、越近期的图权重越大。

```latex
w_i = s_{\text{来源}(i)} \cdot 0.5^{\,\Delta t_i / T}
```

| 来源 | 权重 s | 理由 |
| --- | --- | --- |
| 买过 | 1.5 | 花了钱，信号最强 |
| 常穿（穿搭照、“今天穿”记录） | 1.5 | 真实使用 |
| 衣橱里拥有 | 1.0 | 拥有但不一定常穿 |
| 点赞 | 1.0 | 主动表达喜欢 |
| 收藏 / 截图 | 0.7 | 可能只是好奇 |

Δt 是图片距今的天数，T 是半衰期（建议 180 天），用来体现口味的变化。

**第三步：加权求和得到画像。**

```latex
S = \frac{\sum_i w_i \, p_i}{\sum_i w_i}, \qquad D = \frac{\sum_i w_i \, x_i}{\sum_i w_i}
```

S 是 16 个风格的占比（例如街头 38%、极简 27%、复古 15%），D 是 5 个维度上的位置（例如偏直线、中等量感、偏安静）。

**第四步：可信度与多面性。**

- 可信度：对图片做自助法重抽样，看每个风格占比的波动范围。图越多，范围越窄，界面上可以显示“再加 10 张图会更准”。
- 多面性：对图片特征做聚类，发现一个人身上不同的穿搭面向，例如“工作日的通勤休闲”和“周末的街头”。这呼应了 [Hsiao & Grauman](https://vision.cs.utexas.edu/projects/StyleEmbedding) 把穿搭看作风格混合的思路。

## 公开数据集清单

公开数据足够做三类实验：单图风格识别、用真实用户历史验证个人偏好、用带时间的购买数据分析趋势。按你的要求，真实用户实验用 Amazon（多品牌综合平台），不用单一品牌的 H&M，以免样本只代表一个品牌的风格。

| 数据集 | 内容与规模 | 标注 | 本项目用途 | 获取与许可 |
| --- | --- | --- | --- | --- |
| [H&M Personalized Fashion Recommendations](https://ryancaldwell360.github.io/projects/h_and_m) | 105,542 件商品（含图片）、137 万顾客、3,179 万笔交易，2018-09 至 2020-09（[序列来源](https://arxiv.org/pdf/2405.10498)） | 品类、颜色、图案、部门、顾客年龄 | **真实用户偏好验证**、**趋势分析** | Kaggle 竞赛数据，需要 Kaggle 账号并同意竞赛规则 |
| [Amazon Reviews 2023](https://amazon-reviews-2023.github.io) 服装鸞帽类 | 2,260 万用户、720 万商品、6,600 万条评分，商品有图，截至 2023-09 | 评分、评论、商品属性 | 真实用户偏好、较新的趋势 | Hugging Face 公开下载 |
| [FashionStyle14](https://openaccess.thecvf.com/content_ICCV_2017_workshops/papers/w32/Takagi_What_Makes_a_ICCV_2017_paper.pdf) | 13,126 张街拍 | 14 种风格 | **训练和测试风格分类器** | 研究用途；[Hugging Face 镜像](https://huggingface.co/datasets/Larissantana27/FashionStyle14)，我已下载每类 400 张用于实验 |
| [Hipster Wars](https://acberg.com/papers/hipster_eccv14.pdf) | 1,893 张全身照 | 5 种风格 + 连续强度分 | 验证“风格强度”的预测 | 研究用途 |
| [Fashionpedia](https://fashionpedia.github.io/home) | 48,825 张 | 27 个品类、294 个细粒度属性 | 属性词表，用来解释“为什么是这个风格” | [Hugging Face 镜像标注 CC BY 4.0](https://huggingface.co/datasets/detection-datasets/fashionpedia) |
| [DeepFashion](https://mmlab.ie.cuhk.edu.hk/projects/DeepFashion.html) | 80 万张以上 | 1,000 个属性 | 属性识别（可选） | 仅限非商业研究，需签协议申请 |
| [Polyvore Outfits](https://ar5iv.labs.arxiv.org/html/1803.09196) | 68,306 套搭配、365,054 件单品 | 搭配组合、品类、文字 | 搭配兼容性（现有推荐器可用） | [Hugging Face，CC BY 4.0](https://huggingface.co/datasets/mvasil/polyvore-outfits) |
| [Fashion Product Images (small)](https://huggingface.co/datasets/ashraq/fashion-product-images-small) | 44,072 件商品图 | 品类、颜色、季节、年份、场合 | 品类与颜色识别的测试 | Hugging Face 公开 |
| [iFashion（阿里 POG）](https://arxiv.org/abs/1905.01866v2) | 357 万用户、101 万套搭配、2.8 亿次点击 | 用户点击、搭配 | 中国用户的偏好数据 | 论文称公开 |
| [StreetStyle-27K](https://ar5iv.arxiv.org/html/1706.01869) | 27K 张街拍 | 12 个服装属性 | 街拍属性识别 | 研究用途 |

**“现在高频出现的东西”：** 最新的公开趋势信号来自平台报告，而不是数据集。[Pinterest Predicts 2026](https://newsroom.pinterest.com/news/pinterest-predicts-nonconformity-self-preservation-and-escapism-drive-21-trends-for-2026/) 基于每月约 6 亿用户的搜索数据，列出 Glamoratti（80 年代华丽风）、Poetcore、Khaki Coded、Vamp Romantic 等，并称过去 6 年预测准确率 88%。这些趋势名可以作为“趋势标签”放进模型，用 CLIP 零样本判断一个人的衣橱离这些趋势有多近。

**更好的时尚专用图像模型：** [Marqo-FashionSigLIP](https://huggingface.co/Marqo/marqo-fashionSigLIP)（Apache-2.0）在时尚商品上微调，品类检索 MRR 0.812，高于 FashionCLIP 2.0 的 0.741，可以替换现在的通用 CLIP。

## 想要的 vs 已有的

把一个人的数据分成“向往”和“现实”两份画像来比较，把风格分析直接接到“减少冲动消费”的使命上。

- **向往画像**：由收藏、点赞、想买的图片算出。
- **现实画像**：由衣橱里的衣服和实际穿过的记录算出。

两份画像各自有 16 个风格占比和 5 个维度坐标，由此得到三个输出：

1. **风格差距**：哪些风格你喜欢但很少穿（例如“你收藏里 30% 是复古，衣橱里只有 5%”），哪些穿得多但并不向往。
2. **重复提醒**：对一件想买的商品，在同品类的已有衣服里找图像相似度最高的，超过阈值就提醒“你已经有 3 件很像的黑色西装外套”。
3. **用已有衣服还原向往的造型**：对一张向往的穿搭图，按上衣、下装、鞋在衣橱里各找最接近的一件，给出“还原度”分数。高分就告诉用户不用买，低分才指出真正缺的是哪一件。

这三项都只用到现有的 CLIP 特征和风格画像，不需要额外训练。

## 建议的实验与需要你决定的事

建议做四个实验，每个都能在展示里给出一个数字或一张图。

1. **单图风格识别（FashionStyle14）**：比较 CLIP 零样本、CLIP + 分类器、FashionSigLIP + 分类器，对照论文里 ResNet50 的 0.72 和懂时尚的人 0.82。同时报告 top-3 准确率，因为风格本来就有重叠。
2. **“数据要多少才够”（模拟用户）**：生成已知风格比例的虚拟用户，分别给 5、10、20、50、100 张图，看还原出的比例与真实比例有多接近。输出一条“图越多越准”的曲线。
3. **真实用户验证（Amazon）**：用每位顾客前 80% 的购买算出风格画像，预测后 20% 买了什么风格，并用画像推荐商品，和“推荐最热卖商品”的基线比较。这是“数据足够多时能认出一个人偏好”最有说服力的证据。
4. **趋势分析（Amazon 2014–2023）**：按月统计各风格的购买占比，找出上升和下降最快的风格；用 [Fashion Forward](https://openaccess.thecvf.com/content_ICCV_2017/papers/Al-Halah_Fashion_Forward_Forecasting_ICCV_2017_paper.pdf) 的指数平滑方法预测下一个月。

做完这些再接进 App：新增“风格 DNA”页面（占比、维度、多面性、口味变化）和“想要 vs 已有”功能，整体界面重做时一起设计。

**需要你决定的事**

- [ ] 风格体系：用上面建议的“16 个标签 + 5 个维度”，还是增减某些标签？
- [x] 真实用户数据用 H&M 还是 Amazon？H&M 更贴近时尚，但要你用自己的 Kaggle 账号同意竞赛规则后下载；Amazon 我这边可以直接下载。
- [ ] 是否把 Pinterest 2026 趋势作为额外的“趋势标签”放进模型。

## 实验结果（2026-12-16）

数据：FashionStyle14 抽样 5,599 张街拍；Amazon Reviews 2023 服装类，抽 800 位评价过 15 件以上服装的真实用户、2.6 万件商品图。代码和原始结果都在仓库 `research/` 目录。

### 实验 1：单张图识别风格（FashionStyle14 测试集，14 类）

| 方法 | 主风格判对 | 前三含正确答案 |
| --- | --- | --- |
| CLIP 直接匹配（不训练） | 39.3% | 69.6% |
| CLIP + 线性分类头（本项目） | **82.6%** | **97.9%** |
| 原论文 ResNet50 | 72% | — |
| 原论文：懂时尚的人 / 普通人 | 82% / 62% | — |

### 实验 2：从多张图还原一个人的风格比例（模拟用户）

每位模拟用户混合 1–3 种风格，另有 10% 杂图。软加权（每张图的概率相加）对比硬分类（每张图只取一个风格再计数）：

| 给多少张图 | 主风格判对（软加权） | 主风格判对（硬分类） |
| --- | --- | --- |
| 5 | 81% | 78% |
| 10 | 84% | 83% |
| 20 | 91% | 91% |
| 50 | 92% | 94% |

结论：约 20 张图后主风格基本稳定；图少时软加权更好，图多时两者接近。

### 实验 3：Amazon 真实用户

**3c 换到商品白底图后的问题。** 用商品标题里明确的风格词（vintage、yoga、lace、gothic 等）当弱标签，6,697 件商品。只在街拍上训练的模型在商品图上只判对 10%，比不训练的 CLIP（41%）还差，因为街拍和白底商品图差别太大。

**3d 改进：两种图一起训练。** 把一半带弱标签的商品图和街拍一起训练，另一半留作测试：

| 方法 | 商品图判对 | 街拍判对 |
| --- | --- | --- |
| CLIP 直接匹配 | 41.1% | 37.3% |
| 只用街拍训练 | 10.3% | 82.6% |
| 两种图一起训练（现在 App 用的） | **63.9%** | 79.5% |
| 永远猜最多的一类 | 37.2% | — |

**3a 风格画像稳不稳定。** 用每人前 80% 的购买算风格比例，和后 20% 的比例比较（总变差距离，越小越像）：自己的历史 0.258，全体平均 0.272，随机另一个人 0.328。只有 53% 的用户“比全体平均更像自己”。说明 Amazon 购买记录里个人风格信号很弱：大量是袜子、内衣、运动服这类基础款，也有替家人买的。

**3b 用画像预测之后会买什么。** 每件真实买过的商品混在 100 件随机商品里排序：

| 画像 | 前 10 命中率 | AUC |
| --- | --- | --- |
| 完整 CLIP 向量（512 维） | 16.4% | 0.581 |
| 风格 DNA（16 个占比 + 5 条维度） | 15.0% | 0.565 |
| 随机 | 10.2% | 0.503 |

21 个可解释的数字保留了完整向量约 80% 的预测能力。按时间加权（近的算重）略好（AUC 0.587），只看最近 5 件和看全部差不多。

### 实验 4：Amazon 年度风格趋势（2014–2023）

运动风占比从 2015 年的 38% 降到 2023 年的 30%；甜美风从 7% 升到 14%；性感华丽从 4% 升到 6%；复古从 8% 降到 5.5%。注意：样本是长期活跃的评价用户，他们自己也在变老，这不代表整个市场。

### 这些结果意味着什么

- 方法本身成立：用户主动给的“喜欢的图”（街拍、穿搭照），20 张左右就能稳定读出风格比例。
- 购物记录本身是弱信号。App 里购买记录的权重应该低于“喜欢/收藏”的图，或者只用外套、裙装这类有风格的品类。
- 白底商品图和真人照片必须一起训练，否则模型会失效；这已经修好并写进 App 的模型文件。

## 参考文献

- Hebdige, D. *Subculture: The Meaning of Style*, 1979；Polhemus, T. *Streetstyle*, 1994；*Style Surfing*, 1996。引自 [Polhemus, Street Style, Encyclopedia.com](https://www.encyclopedia.com/fashion/encyclopedias-almanacs-transcripts-and-maps/street-style)
- [Your Guide To The 7 Style Essences, Glam](https://www.glam.com/1291279/7-style-essences-explained-impact-sartorial-choices)
- [黄烨，亚洲形象风格体系书摘，The News Lens](https://www.thenewslens.com/article/253017)
- [Kiapour et al. Hipster Wars: Discovering Elements of Fashion Styles. ECCV 2014](https://acberg.com/papers/hipster_eccv14.pdf)
- [Takagi et al. What Makes a Style: Experimental Analysis of Fashion Prediction. ICCV Workshops 2017](https://openaccess.thecvf.com/content_ICCV_2017_workshops/papers/w32/Takagi_What_Makes_a_ICCV_2017_paper.pdf)
- [Hsiao & Grauman. Learning the Latent "Look". ICCV 2017](https://vision.cs.utexas.edu/projects/StyleEmbedding)
- [Al-Halah, Stiefelhagen & Grauman. Fashion Forward: Forecasting Visual Style in Fashion. ICCV 2017](https://openaccess.thecvf.com/content_ICCV_2017/papers/Al-Halah_Fashion_Forward_Forecasting_ICCV_2017_paper.pdf)
- [Ma et al. Towards Better Understanding the Clothing Fashion Styles. AAAI 2017](https://hcsi.cs.tsinghua.edu.cn/Paper/Paper17/AAAI17-YIHUI.pdf)
- [Matzen, Bala & Snavely. StreetStyle. 2017](https://ar5iv.arxiv.org/html/1706.01869)
- [Fashionpedia-Taste: A Dataset towards Explaining Human Fashion Taste. 2023](https://ar5iv.labs.arxiv.org/html/2305.02307)
- [A Deep Learning Approach to Heterogeneous Consumer Aesthetics in Fast Fashion. 2024](https://arxiv.org/pdf/2405.10498)
- [Vasileva et al. Learning Type-Aware Embeddings for Fashion Compatibility (Polyvore Outfits). ECCV 2018](https://ar5iv.labs.arxiv.org/html/1803.09196)
- [Jia et al. Fashionpedia. ECCV 2020](https://fashionpedia.github.io/home)
- [Liu et al. DeepFashion. CVPR 2016](https://mmlab.ie.cuhk.edu.hk/projects/DeepFashion.html)
- [Chen et al. POG: Personalized Outfit Generation at Alibaba iFashion. KDD 2019](https://arxiv.org/abs/1905.01866v2)
- [Amazon Reviews 2023](https://amazon-reviews-2023.github.io)
- [H&M dataset summary](https://ryancaldwell360.github.io/projects/h_and_m)
- [Pinterest Predicts 2026](https://newsroom.pinterest.com/news/pinterest-predicts-nonconformity-self-preservation-and-escapism-drive-21-trends-for-2026/)
- [Marqo-FashionSigLIP](https://huggingface.co/Marqo/marqo-fashionSigLIP)
