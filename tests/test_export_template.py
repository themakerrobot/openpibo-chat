"""export.force_no_think: Qwen3.5 0.8B·2B("true면 <think>")와 4B("false면 빈 칸, 아니면 <think>") 템플릿 모두 늘 빈 생각 칸으로."""
from export import force_no_think, thinks

TAIL = "{%- if add_generation_prompt %}\n    {{- '<|im_start|>assistant\\n' }}\n"
SMALL = TAIL + ("    {%- if enable_thinking is defined and enable_thinking is true %}\n        {{- '<think>\\n' }}\n"
                "    {%- else %}\n        {{- '<think>\\n\\n</think>\\n\\n' }}\n    {%- endif %}\n{%- endif %}")
BIG = TAIL + ("    {%- if enable_thinking is defined and enable_thinking is false %}\n        {{- '<think>\\n\\n</think>\\n\\n' }}\n"
              "    {%- else %}\n        {{- '<think>\\n' }}\n    {%- endif %}\n{%- endif %}")


def test_both_qwen35_templates_never_think():
    for t in (SMALL, BIG):
        out = force_no_think(t)
        assert not thinks(out) and "'<think>\\n' }}" not in out and "<think>\\n\\n</think>\\n\\n" in out
