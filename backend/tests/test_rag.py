from backend.app.services.evaluator import run_evaluation
from backend.app.services.rag import answer_question


def test_high_altitude_answer_has_citation():
    res = answer_question("高处作业坠落高度基准面几米需要办理高处作业票？", log=False)
    assert res["mode"] == "extractive"
    assert res["citations"], "expected clause citations"
    assert any(c["doc_id"] == "ENERGY-SAFE-001" and c["clause_no"] == "第二条" for c in res["citations"])
    assert "2 米" in res["citations"][0]["content"]


def test_version_filter_uses_effective_date_version():
    old = answer_question(
        "按2025年的规定，高处作业坠落高度基准面几米需要办理高处作业票？",
        as_of="2025-06-01",
        log=False,
    )
    new = answer_question("高处作业坠落高度基准面几米需要办理高处作业票？", log=False)
    assert any(c["version"] == "1.0" for c in old["citations"])
    assert any(c["version"] == "2.0" for c in new["citations"])


def test_out_of_domain_question_is_refused():
    res = answer_question("今天北京的天气怎么样？", log=False)
    assert res["mode"] == "refusal"
    assert res["citations"] == []
    assert res["suggestions"]


def test_golden_set_all_pass():
    res = run_evaluation(save=False)
    metrics = res["metrics"]
    assert metrics["retrieval_recall"] == 1.0
    assert metrics["citation_accuracy"] == 1.0
    assert metrics["refusal_accuracy"] == 1.0
    assert metrics["e2e_accuracy"] == 1.0
