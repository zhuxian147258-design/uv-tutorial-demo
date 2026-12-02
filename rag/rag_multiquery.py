"""进阶 RAG（一）查询改写：Multi-Query

A 节：复刻教程 —— MultiQueryRetriever + 中文改写提示词 + include_original，对比单查询/多查询
B 节：接到我们的赛事 RAG 上 —— 15 条评估问题，base hybrid vs multi-query hybrid 的召回率对比

跑法：
  python rag/rag_multiquery.py
"""

import os

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HOME", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "userhome", ".hf"))
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import json
import logging
import sys
import time
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI

import rag_hybrid as rh

for name in ("langchain_classic.retrievers.multi_query", "langchain.retrievers.multi_query"):
    logging.getLogger(name).setLevel(logging.INFO)
logging.basicConfig(format="%(message)s", level=logging.WARNING)


# --------------------------------------------------------------------------- #
# A. 复刻教程：小语料 + FAISS + MultiQueryRetriever
# --------------------------------------------------------------------------- #
CORPUS = [
    "科大讯飞：位于合肥，属人工智能行业，核心产品为星火认知大模型。",
    "蔚来汽车：位于合肥，属新能源汽车行业，以换电网络著称。",
    "长鑫存储：位于合肥，属半导体行业，从事 DRAM 存储芯片设计与制造。",
    "京东方：位于合肥，属新型显示行业，生产微晶面板与 OLED 器件。",
    "中国科学技术大学：位于合肥，属高校，量子信息与人工智能研究实力强。",
    "合肥工业大学：位于合肥，属高校，汽车工程与管理学科见长。",
    "阳光电源：位于合肥，属新能源行业，主营光伏逆变器与储能系统。",
]

ZH_PROMPT = PromptTemplate(
    input_variables=["question"],
    template="""你是检索助手。针对下面的问题，生成 3 个不同角度的中文问法，用于向量检索。
每行一个，不要编号，不要解释，不要输出其他内容。

原始问题：{question}""",
)


def section_a(llm, embeddings):
    from langchain_classic.retrievers.multi_query import MultiQueryRetriever

    print("=" * 74)
    print("A. 教程复刻：MultiQueryRetriever + 中文改写提示词")
    print("=" * 74)

    docs = [Document(page_content=t) for t in CORPUS]
    vectorstore = FAISS.from_documents(docs, embeddings)
    base_retriever = vectorstore.as_retriever(search_kwargs={"k": 2})

    multi_retriever = MultiQueryRetriever.from_llm(
        retriever=base_retriever,
        llm=llm,
        prompt=ZH_PROMPT,
        include_original=True,      # 保留原问，防止改写跑偏
    )

    question = "合肥在新能源和芯片上都有哪些布局？"

    print("\n== 基础检索（单问法）==")
    for d in base_retriever.invoke(question):
        print("  -", d.page_content)

    print("\n== Multi-Query 检索（多问法合并）==")
    t0 = time.time()
    for d in multi_retriever.invoke(question):
        print("  -", d.page_content)
    print(f"\n  耗时 {time.time() - t0:.2f}s")

    # 单独看一下改写出来的问法
    print("\n== 改写出的问法 ==")
    for q in generate_queries(llm, question, n=3):
        print("  ·", q)

    return question


# --------------------------------------------------------------------------- #
# 改写 & 融合（B 节用）
# --------------------------------------------------------------------------- #
def generate_queries(llm, question: str, n: int = 3) -> list:
    prompt = (
        f"你是检索助手。针对下面的问题，生成 {n} 个不同角度的中文问法，用于向量检索。\n"
        "每行一个，不要编号，不要解释，不要输出其他内容。\n\n"
        f"原始问题：{question}"
    )
    text = llm.invoke(prompt).content
    lines = [ln.strip(" -·\t") for ln in text.splitlines() if ln.strip()]
    return [ln for ln in lines if len(ln) > 4][:n]


def retrieve_multiquery(retriever, llm, question, k=3, per_query_k=5, orig_weight=1.0, queries=None):
    """queries 可外部传入以复用改写结果（同一问题只调用一次 LLM）。"""
    if queries is None:
        queries = generate_queries(llm, question, n=3)
    ranked = []
    for q in [question] + queries:
        ranked.append(retriever.retrieve(q, k=per_query_k, mode="hybrid"))

    # 父块级加权 RRF：原问权重可调
    weights = [orig_weight] + [1.0] * len(queries)
    scores, docs = defaultdict(float), {}
    for docs_list, w in zip(ranked, weights):
        for rank, d in enumerate(docs_list, start=1):
            pid = d.metadata["parent_id"]
            scores[pid] += w / (60 + rank)
            docs[pid] = d
    ordered = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    return [docs[pid] for pid, _ in ordered[:k]], queries


# --------------------------------------------------------------------------- #
# B. 接到赛事 RAG：召回率对比
# --------------------------------------------------------------------------- #
def section_b(llm, embeddings):
    print("\n" + "=" * 74)
    print("B. 赛事 RAG：base hybrid vs Multi-Query hybrid（15 条评估问题）")
    print("=" * 74)

    text = rh.CORPUS.read_text(encoding="utf-8")
    parents, children = rh.split_parent_child([Document(page_content=text, metadata={"source": "corpus"})])
    retriever = rh.ParentChildHybridRetriever(parents, children, embeddings, child_k=10)
    print(f"父块 {len(parents)} / 子块 {len(children)}")

    ks = (1, 3, 5)
    MODES = ("base", "mq_equal", "mq_orig2")
    stats = {m: {k: 0 for k in ks} for m in MODES}
    mrr = {m: 0.0 for m in MODES}
    n = 0
    detail = []

    for question, kws in rh.TEST_SET:
        gold = rh.build_gold(parents, kws)
        if not gold:
            continue
        n += 1

        base = retriever.retrieve(question, k=5, mode="hybrid")
        queries = generate_queries(llm, question, n=3)
        mq_eq, _ = retrieve_multiquery(retriever, llm, question, k=5, orig_weight=1.0, queries=queries)
        mq_w, _ = retrieve_multiquery(retriever, llm, question, k=5, orig_weight=2.0, queries=queries)

        for mode, docs in (("base", base), ("mq_equal", mq_eq), ("mq_orig2", mq_w)):
            ids = [d.metadata["parent_id"] for d in docs]
            for k in ks:
                if set(ids[:k]) & gold:
                    stats[mode][k] += 1
            first = next((i for i, pid in enumerate(ids, 1) if pid in gold), None)
            mrr[mode] += 1.0 / first if first else 0.0

        detail.append(
            {
                "question": question,
                "gold": sorted(gold),
                "rewrites": queries,
                "base_top3": [d.metadata["parent_id"] for d in base[:3]],
                "mq_equal_top3": [d.metadata["parent_id"] for d in mq_eq[:3]],
                "mq_orig2_top3": [d.metadata["parent_id"] for d in mq_w[:3]],
            }
        )

    print(f"\n{'方式':<14}{'Recall@1':>10}{'Recall@3':>10}{'Recall@5':>10}{'MRR@10':>10}")
    print("-" * 74)
    for mode in MODES:
        print(f"{mode:<16}{stats[mode][1] / n:>9.1%}{stats[mode][3] / n:>10.1%}"
              f"{stats[mode][5] / n:>10.1%}{mrr[mode] / n:>10.3f}")

    changed = sum(1 for d in detail if d["mq_equal_top3"] != d["base_top3"])
    print(f"\n有 {changed}/{n} 条问题的 top3 因改写发生了变化")

    print("\n改写示例（前 3 条）：")
    for d in detail[:3]:
        print(f"\n  问：{d['question']}")
        for q in d["rewrites"]:
            print(f"    · {q}")
        print(f"    base={d['base_top3']}  mq={d['mq_equal_top3']}  gold={d['gold']}")

    out = BASE / "eval_multiquery.json"
    out.write_text(
        json.dumps(
            {
                "n": n,
                **{
                    m: {**{f"Recall@{k}": stats[m][k] / n for k in ks}, "MRR@10": mrr[m] / n}
                    for m in MODES
                },
                "detail": detail,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n结果已保存：{out}")
    return detail


def main():
    llm = ChatOpenAI(
        model="deepseek-flash",
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url="https://api.deepseek.com",
        temperature=0,
    )
    print("加载 bge-small-zh-v1.5 …")
    embeddings = rh.BGEEmbeddings()
    print("就绪\n")

    section_a(llm, embeddings)
    section_b(llm, embeddings)


if __name__ == "__main__":
    main()
