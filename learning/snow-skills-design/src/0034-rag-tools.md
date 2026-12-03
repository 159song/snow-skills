---
part: rag-lifecycle
title: rag-lifecycle 的三个工具：算法、一次真实运行，和为什么验证循环跑不起来
lede: 设计期的工具链是这个 skill 里唯一的可执行部分。三个脚本都只用标准库、输出确定。读代码和实际运行之后，能看清它们各自怎么算，也能看清入口里那个「一次只改一个变量」的循环为什么实际上不成立。
---

> [!KEY] 入口规定的循环是：语料分析、管线设计、检索评测，不达标就每次只改一个变量再重跑评测。但评测器只会给它自带的 TF-IDF 检索器打分，所以无论换分块策略、换 embedding 还是加重排，重跑得到的都是同一组数字。

## 工具一：分块优化器

```bash
python3 chunking_optimizer.py /path/to/docs -o chunking.json
```

它在一批纯文本或 Markdown 文档上试几种分块策略，然后打分。

**四种策略。** 固定大小（按字符或按 token，带重叠，步长是大小减重叠）；按句，用正则找英文句末标点后贪心装箱；按段，按空行切，并且丢掉短于 50 个字符的段落；按标题，用 Markdown 的标题切节，小节整块保留，大节再按段落拆，续块的标题后面加上「continued」。

**三个指标。** 块大小的分布；边界质量，看有多大比例的块以句末标点或字母数字结尾；「语义连贯性」，算的是**相邻两块**词集合的 Jaccard 相似度的均值。

**推荐分**是三者的加权和：

```text
推荐分 = 0.3 × (1 − min(标准差 ÷ 均值, 1)) + 0.4 × 边界分 + 0.3 × 相邻块相似度
```

我拿 skill 自己的 8 篇指南跑了一次。它在 12 个配置上测试，输出里只有 4 个结果：fixed_size_char 0.404、sentence_based 0.459、paragraph_based 0.413、semantic_heading 0.175。推荐的是 sentence_based。

## 工具二：管线设计器

```bash
python3 rag_pipeline_designer.py requirements.json -o design.json
```

输入是十个必填字段：文档类型、文档数量、平均大小、日查询量、查询模式、延迟要求、月预算、准确度和成本两个权重、维护复杂度。

它先定规模：文档数少于 100 万**并且**日查询少于 1 千是小；少于 1 亿并且少于 10 万是中；其余是大。两个维度只要一个超标就升档。然后每个部件按一串写死的规则选：

- 分块看文档类型，代码、技术或科学文档、混合，否则按平均长度 5000 字符分界。
- embedding 看类型，再加上准确度是否大于 0.7、成本权重是否大于 0.6。
- 向量库是一串条件：小规模且成本权重高选 chroma；小规模且要低维护选 pgvector；大规模或要求实时选 pinecone；要低维护选托管的 weaviate；否则选 qdrant。
- 准确度权重大于 0.8，或者文档是技术、代码类，就走混合检索。
- 重排在几种情况下不启用：准确度权重低于 0.6、要求实时、成本权重高于 0.8、或者重排的费用超过预算的 30%。

同一批数据下，它给出的设计是：分块 semantic_heading_aware，embedding 选 text-embedding-3-large，向量库 qdrant，检索用混合，重排被裁掉，评测固定 20 美元，合计每月 124.29 美元。其中向量库一项是写死的 100 美元。

## 工具三：检索评测器

```bash
python3 retrieval_evaluator.py queries.json /path/to/docs ground_truth.json --k-values 3 5 10 -o eval.json
```

它自己带一个 TF-IDF 检索器：分词只认 `[a-zA-Z0-9]+`；相似度是查询和文档的余弦，但**只在两者共有的词上**计算向量；指标是 precision@k、recall@k、MRR 和二值的 NDCG。建议部分是一组阈值规则，比如 p1 小于 0.3、MRR 小于 0.4、零结果的查询超过一成，各自对应一条固定的英文建议。

我拿 4 篇指南和两条英文查询跑了一次：

| 查询 | 排在前面的结果 | 应该排第一的 |
|---|---|---|
| HyDE hypothetical document embeddings | hierarchical-chunking 得 1.0；hyde-hypothetical-document-embeddings 得 0.898 | 第二个 |
| hierarchical chunking | hybrid-search-bm25-dense 得 1.0；hyde-hypothetical-document-embeddings 得 1.0；hierarchical-chunking 得 0.955 | 第三个 |

## 为什么验证循环不成立

下面每一条都是读代码或运行后确认的。

1. **评测器只评自带的检索器。** 主函数里写死了用 TF-IDF 检索器，命令行没有任何参数可以传入你自己系统的检索结果。评测还停在整篇文档的粒度，根本不读分块优化器的输出。所以入口第 4 步「换分块策略、换 embedding 档位、加重排、混合检索后重跑评测」，每次得到的数字都一样。它的建议里有一条是「考虑 BM25 或学习排序」，而这条建议它自己评不了。
2. **相似度只在共有的词上算，排序因此失真。** 只共有同一个词时，向量只有一维，余弦恒等于 1.0。上表第一行里，hierarchical-chunking 只和查询共有 document 这一个词，却排在了四个词全中的正确文档前面。
3. **中文完全不可见。** 分词的正则只认 ASCII 字母和数字，中文查询的结果数是 0。而这个 skill 自己的指南就是中文写的。
4. **precision@k 的分母是实际检索到的数量**，不是 k。只召回 2 篇时 precision@5 是 0.5。失败分析把 precision@5、recall@5、recall@10 写死了，用别的 k 值运行时，所有查询都被判为差。
5. **优化器的策略名不带参数。** 12 个配置写进一个以策略名为键的字典，只剩 4 个键，每类只留下最后一个配置。样本块还是用默认参数重新生成的，和推荐的配置对不上。
6. **句子和边界的规则只认英文标点。** 中文文档整篇只切出两个「句子」，按句分块的平均长度超过了上限。另外「连贯性」量的是相邻块之间的重合度，块间重复越多分数越高，方向很可能是反的（这一句是我的推断）。
7. **设计器有必填但从不读取的字段。** `query_patterns` 是必填的，但代码里从没读过它。把月预算设成 1 美元，它照样输出 124.29 美元，没有任何警告。50 篇文档配上每天 20 万次查询会被判成大规模，推荐 pinecone。embedding 的费用是把全量入库的成本按月重复计算的。它给出的策略名在优化器里也不存在。

> [!NOTE] 怎么用它才对。入口里那四条硬规则、43 篇指南和检查清单仍然是这个 skill 的主要价值。三个工具里，设计器的输出可以当作一份讨论用的初稿，并且必须按硬规则核实价格。要评测你自己的检索器，需要先把真实的检索结果导出来，再用第 12 章指南里介绍的评测框架；想修这个评测器，最小的改动是让余弦在完整的词表上计算，并给分词加上中文的支持。

## 来源

1. [skills/rag-lifecycle/chunking_optimizer.py](skills/rag-lifecycle/chunking_optimizer.py)
2. [skills/rag-lifecycle/rag_pipeline_designer.py](skills/rag-lifecycle/rag_pipeline_designer.py)
3. [skills/rag-lifecycle/retrieval_evaluator.py](skills/rag-lifecycle/retrieval_evaluator.py)
4. [skills/rag-lifecycle/SKILL.md：设计期的工具工作流与验证循环](skills/rag-lifecycle/SKILL.md)
5. [skills/rag-lifecycle/guides/12-evaluation/rag-evaluation-frameworks.md](skills/rag-lifecycle/guides/12-evaluation/rag-evaluation-frameworks.md)
