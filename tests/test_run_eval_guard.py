"""回归测试：无 LLM_API_KEY 时 run_eval 必须友好报错退出，且不得截断既有结果文件。

历史 bug：evaluate() 先以 "w" 打开 results/eval_raw.jsonl（瞬间清零既有
31 条记录），之后才在 LLM 调用深处因 os.environ["LLM_API_KEY"] 抛 KeyError，
崩溃的同时把结果数据弄丢了。本测试锁住修复：入口先检查 key、结果原子写。
运行：python -m pytest -q tests
"""
import hashlib
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import run_eval  # noqa: E402


def _sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def test_missing_key_exits_without_touching_results(monkeypatch, tmp_path, capsys):
    # 仓库根目录没有 .env（只有 .env.example），删掉环境变量即真实无 key 场景；
    # 再把 llm.available 钉死为 False，保证测试与本机环境无关。
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr(run_eval.llm, "available", lambda: False)

    raw = tmp_path / "eval_raw.jsonl"
    raw.write_text('{"problem": "p001", "solution": "keep-me"}\n', encoding="utf-8")
    before = _sha256(raw)

    monkeypatch.setattr(run_eval, "RESULTS_DIR", str(tmp_path))
    with pytest.raises(SystemExit) as excinfo:
        run_eval.evaluate()

    assert excinfo.value.code == 2
    err = capsys.readouterr().err
    assert "LLM_API_KEY" in err
    assert ".env.example" in err
    # 既有结果逐字节不变，且没有留下临时文件（检查发生在打开任何文件之前）
    assert _sha256(raw) == before
    assert not (tmp_path / ".eval_raw.jsonl.tmp").exists()
