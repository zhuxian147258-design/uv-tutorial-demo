"""RAG 工具：父子块切分 + 混合检索（BM25 + 向量）+ 召回率评估。

语料：rag/competition_corpus.md（星河杯程序设计挑战赛 2019—2024，约 4500 字，示例数据）

流程
----
1. 父块：RecursiveCharacterTextSplitter(chunk_size=300)      -> 面向“喂给大模型”的完整语义块
2. 子块：RecursiveCharacterTextSplitter(chunk_size=40)       -> 面向“建索引”的小片段，命中后回溯父块
3. 双索引：子块建 BM25（jieba 分词）+ 子块建向量库（bge-small-zh-v1.5, 512 维, ONNX）
4. 混合检索：两路各取 topN，用加权 RRF 融合，再映射回父块并去重
5. 召回率：12 条带标准答案的问题，分别测 vector-only / bm25-only / hybrid 的 Recall@k 与 MRR

用法
----
python rag/rag_hybrid.py            # 建库 + 评估 + 两个问答示例
"""

import os

# 必须在 import fastembed 之前设置：国内直连 huggingface.co 会超时
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HOME", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "userhome", ".hf"))
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import jieba
from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import InMemoryVectorStore
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

BASE = Path(__file__).resolve().parent
CORPUS = BASE / "competition_corpus.md"
EMBED_CACHE = str(BASE.parent / "userhome" / ".fastembed")
EMBED_MODEL = "BAAI/bge-small-zh-v1.5"

CHILD_SIZE, CHILD_OVERLAP = 40, 0
PARENT_SIZE, PARENT_OVERLAP = 300, 0


# --------------------------------------------------------------------------- #
# 1. 本地嵌入（fastembed / ONNX，不需要 torch）
# --------------------------------------------------------------------------- #
class BGEEmbeddings(Embeddings):
    """bge-small-zh-v1.5 的极简包装，只实现 LangChain 需要的两个方法。"""

    def __init__(self, model_name: str = EMBED_MODEL, cache_dir: str = EMBED_CACHE):
        from fastembed import TextEmbedding

        self.model = TextEmbedding(model_name=model_name, cache_dir=cache_dir)

    def embed_documents(self, texts):
        return [v.tolist() for v in self.model.embed(texts, batch_size=16)]

    def embed_query(self, text):
        return next(iter(self.model.query_embed(text))).tolist()


# --------------------------------------------------------------------------- #
# 2. 父子块切分
# --------------------------------------------------------------------------- #
def split_parent_child(docs):
    """返回 (parents, children)，children 的 metadata 里带 parent_id。"""
    parent_splitter = RecursiveCharacterTextSplitter(
        chunk_size=PARENT_SIZE,
        chunk_overlap=PARENT_OVERLAP,
        separators=["\n\n", "\n", "。", "；", "，", ""],
    )
    child_splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHILD_SIZE,
        chunk_overlap=CHILD_OVERLAP,
        separators=["\n", "。", "；", "，", ""],
    )

    parents, children = [], []
    for doc in docs:
        body = table_to_text(doc.page_content)   # 表格先转句子，再切块
        for pi, ptext in enumerate(parent_splitter.split_text(body)):
            pid = f"p{pi:03d}"
            parents.append(
                Document(page_content=ptext, metadata={"parent_id": pid, "kind": "parent", **doc.metadata})
            )
            for ctext in child_splitter.split_text(ptext):
                if len(ctext.strip()) < 8:      # 太短的碎片不进索引
                    continue
                children.append(
                    Document(page_content=ctext, metadata={"parent_id": pid, "kind": "child", **doc.metadata})
                )
    return parents, children


def table_to_text(md: str) -> str:
    """把 markdown 表格逐行转成自包含句子，避免一行表格被 300 字的父块从中间切断。

    | 届次 | 年份 | 冠军 |          ==>   届次第 5 届；年份 2023；冠军 软件学院 唐允。
    | 第 5 届 | 2023 | 唐允 |
    """
    out, header, in_table = [], None, False
    for raw in md.splitlines():
        s = raw.strip()
        is_row = s.startswith("|") and s.endswith("|") and len(s) > 2
        if not is_row:
            in_table, header = False, None
            out.append(raw)
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(set(c) <= set("-: ") for c in cells if c):
            continue                                  # 表格分隔行
        if not in_table:
            in_table, header = True, cells            # 第一行是表头
            continue
        if header and len(header) == len(cells):
            parts = [f"{h}{v}" for h, v in zip(header, cells) if v]
            out.append("；".join(parts) + "。")
        else:
            out.append("；".join(c for c in cells if c) + "。")
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# 3. 中文分词（BM25 用）
# --------------------------------------------------------------------------- #
def tokenize(text: str):
    words = [w.strip() for w in jieba.lcut_for_search(text.lower())]
    return [w for w in words if w and not w.isspace()]


# --------------------------------------------------------------------------- #
# 4. 混合检索器
# --------------------------------------------------------------------------- #
def rrf_fuse(ranked_lists, weights, k: int = 60):
    """加权 RRF：score(d) = Σ w_i / (k + rank_i(d))"""
    scores, best_parent = defaultdict(float), {}
    for docs, w in zip(ranked_lists, weights):
        for rank, d in enumerate(docs, start=1):
            key = d.page_content
            scores[key] += w / (k + rank)
            best_parent.setdefault(key, d)
    order = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    return [(best_parent[text], s) for text, s in order]


class ParentChildHybridRetriever:
    def __init__(self, parents, children, embeddings, child_k: int = 10, weights=(0.5, 0.5)):
        self.parents = {p.metadata["parent_id"]: p for p in parents}
        self.children = children
        self.child_k = child_k
        self.weights = weights

        t0 = time.time()
        self.vector_store = InMemoryVectorStore(embedding=embeddings)
        self.vector_store.add_documents(children)
        self.vector_time = time.time() - t0

        t0 = time.time()
        self.bm25 = BM25Retriever.from_documents(
            children, preprocess_func=tokenize, k=child_k
        )
        self.bm25_time = time.time() - t0

    # 单路召回
    def _vector_children(self, query, k):
        return self.vector_store.similarity_search(query, k=k)

    def _bm25_children(self, query, k):
        self.bm25.k = k
        return self.bm25.invoke(query)

    def search_children(self, query, k=None):
        k = k or self.child_k
        return self._vector_children(query, k), self._bm25_children(query, k)

    def retrieve(self, query, k=3, mode="hybrid"):
        """mode: hybrid | vector | bm25"""
        if mode == "vector":
            children = self._vector_children(query, self.child_k)
        elif mode == "bm25":
            children = self._bm25_children(query, self.child_k)
        else:
            v, b = self.search_children(query, self.child_k)
            children = [d for d, _ in rrf_fuse([v, b], self.weights, k=60)]

        # 子块 -> 父块（去重，保持得分顺序）
        seen, out = set(), []
        for c in children:
            pid = c.metadata["parent_id"]
            if pid in seen:
                continue
            seen.add(pid)
            out.append(self.parents[pid])
            if len(out) >= k:
                break
        return out


# --------------------------------------------------------------------------- #
# 5. 召回率评估
# --------------------------------------------------------------------------- #
TEST_SET = [
    ("第 4 届（2022 年）比赛是哪一天？", ["2022-10-22"]),
    ("2024 年有多少人参赛？", ["402"]),
    ("一等奖的奖金是多少？", ["1500"]),
    ("比赛在哪个机房举行？", ["A301"]),
    ("可以组队参赛吗？", ["个人赛"]),
    ("比赛时长是多少小时？", ["5 小时"]),
    ("Python 的时间限制有什么特殊规定？", ["3 倍"]),
    ("最佳女选手奖的奖金是多少？", ["800"]),
    ("2020 年的比赛为什么改为线上？", ["疫情"]),
    ("新生应该报名哪个组别？", ["新手组"]),
    ("报名需要交费吗？", ["不收取任何费用"]),
    ("赛事的指导老师是谁？", ["赵权衡"]),
    ("2020 年参赛人数和 2019 年相比有什么变化？", ["126", "208"]),
    ("校赛和星河杯有什么区别？", ["个人赛", "校赛"]),
    ("赛场允许携带纸质资料吗？", ["纸质资料"]),
]


def build_gold(parents, keywords):
    """标准答案 = 同时包含所有关键字的父块 id 集合。"""
    return {
        p.metadata["parent_id"]
        for p in parents
        if all(kw in p.page_content for kw in keywords)
    }


def evaluate(retriever, parents, ks=(1, 3, 5), modes=("vector", "bm25", "hybrid")):
    rows = []
    for mode in modes:
        r_hits = {k: 0 for k in ks}
        rr_sum = 0.0
        n = 0
        for question, kws in TEST_SET:
            gold = build_gold(parents, kws)
            if not gold:
                print(f"  [warn] 关键字未命中任何父块：{kws}")
                continue
            n += 1
            ranked = retriever.retrieve(question, k=max(ks) + 2, mode=mode)
            ids = [d.metadata["parent_id"] for d in ranked]
            for k in ks:
                got = set(ids[:k]) & gold
                if got:
                    r_hits[k] += 1
            first = next((i for i, pid in enumerate(ids, 1) if pid in gold), None)
            rr_sum += 1.0 / first if first else 0.0
        rows.append(
            {
                "mode": mode,
                **{f"Recall@{k}": r_hits[k] / n for k in ks},
                "MRR@10": rr_sum / n,
                "n": n,
            }
        )
    return rows


# --------------------------------------------------------------------------- #
# 6. RAG 问答
# --------------------------------------------------------------------------- #
SYSTEM = (
    "你是星河杯赛事的问答助手。只依据【资料】回答，资料里没有就直说“资料中未提及”，"
    "不要编造。回答尽量给出具体数字与日期。"
)


def answer(retriever, llm, question, k=3):
    docs = retriever.retrieve(question, k=k, mode="hybrid")
    ctx = "\n\n".join(f"[{d.metadata['parent_id']}] {d.page_content}" for d in docs)
    msg = llm.invoke(
        [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"【资料】\n{ctx}\n\n【问题】{question}"},
        ]
    )
    return msg, docs


# --------------------------------------------------------------------------- #
# 7. 作为 Agent 工具
# --------------------------------------------------------------------------- #
def make_tool(retriever, llm):
    from langchain_core.tools import tool

    @tool
    def search_competition_docs(query: str) -> str:
        """检索星河杯程序设计挑战赛的资料（历届日程、规则、奖项、场地、报名等）。"""
        msg, docs = answer(retriever, llm, query)
        refs = ", ".join(d.metadata["parent_id"] for d in docs)
        return f"{msg.content}\n\n（引用：{refs}）"

    return search_competition_docs


# --------------------------------------------------------------------------- #
def main():
    from langchain_openai import ChatOpenAI

    print("=" * 74)
    print("RAG：父子块切分 + 混合检索")
    print("=" * 74)

    text = CORPUS.read_text(encoding="utf-8")
    print(f"语料：{CORPUS.name}  字符数 {len(text)}  行数 {len(text.splitlines())}")

    docs = [Document(page_content=text, metadata={"source": CORPUS.name})]
    parents, children = split_parent_child(docs)
    print(f"父块 {len(parents)} 个（chunk_size={PARENT_SIZE}）  子块 {len(children)} 个（chunk_size={CHILD_SIZE}）")
    print(f"平均每父块 {len(children) / len(parents):.1f} 个子块；"
          f"父块平均长度 {sum(len(p.page_content) for p in parents) / len(parents):.0f} 字")

    print("\n加载嵌入模型 bge-small-zh-v1.5 …")
    t0 = time.time()
    emb = BGEEmbeddings()
    print(f"  模型就绪 {time.time() - t0:.1f}s")

    t0 = time.time()
    retriever = ParentChildHybridRetriever(parents, children, emb, child_k=10)
    print(f"  向量库 {retriever.vector_time:.1f}s   BM25 {retriever.bm25_time:.2f}s   总计 {time.time() - t0:.1f}s")

    print("\n" + "-" * 74)
    print(f"召回率评估（{len(TEST_SET)} 条问题，标准答案按关键字定位父块）")
    print("-" * 74)
    rows = evaluate(retriever, parents)
    header = f"{'检索方式':<10}{'Recall@1':>10}{'Recall@3':>10}{'Recall@5':>10}{'MRR@10':>10}"
    print(header)
    print("-" * 74)
    for r in rows:
        print(f"{r['mode']:<12}{r['Recall@1']:>9.1%}{r['Recall@3']:>10.1%}"
              f"{r['Recall@5']:>10.1%}{r['MRR@10']:>10.3f}")

    print("\n" + "-" * 74)
    print("逐题命中情况（hybrid）")
    print("-" * 74)
    ok = 0
    for question, kws in TEST_SET:
        gold = build_gold(parents, kws)
        got = retriever.retrieve(question, k=3, mode="hybrid")
        ids = [d.metadata["parent_id"] for d in got]
        hit = bool(set(ids) & gold)
        ok += hit
        print(f"{'✓' if hit else '✗'} {question:<32} gold={sorted(gold)} top3={ids}")
    print(f"\nhybrid 命中 {ok}/{len(TEST_SET)}")

    print("\n" + "-" * 74)
    print("问答示例（父子块：命中小块，喂整块给模型）")
    print("-" * 74)
    llm = ChatOpenAI(
        model="deepseek-flash",
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url="https://api.deepseek.com",
        temperature=0,
    )
    for q in ["2023 年比赛的冠军是谁？", "如果比赛当天生病不能到场，怎么办？"]:
        msg, used = answer(retriever, llm, q)
        print(f"\n问：{q}")
        print(f"召回父块：{[d.metadata['parent_id'] for d in used]}")
        print(f"答：{msg.content}")

    # 导出评估结果
    out = BASE / "eval_recall.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n评估结果已保存：{out}")

    print("\n" + "-" * 74)
    print("作为 Agent 工具（create_agent 自动调用）")
    print("-" * 74)
    from langchain.agents import create_agent

    tool = make_tool(retriever, llm)
    agent = create_agent(model=llm, tools=[tool], system_prompt="你是赛事助手，回答前必须检索资料。")
    r = agent.invoke(
        {"messages": [{"role": "user", "content": "第 5 届比赛在哪天举行、冠军是谁？"}]}
    )
    print("Agent 回答：", r["messages"][-1].content)


if __name__ == "__main__":
    main()
